"""Database abstraction layer supporting SQLite and PostgreSQL for ADCS.

Provides connection pooling, dialect-aware SQL execution, schema abstraction,
and safe transaction handling across SQLite (local/dev) and PostgreSQL (production).
"""

from __future__ import annotations

import contextlib
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any, Callable, Dict, Generator, List, Optional, Tuple, Union


class DatabaseDialect:
    SQLITE = "sqlite"
    POSTGRESQL = "postgresql"


class DBConfig:
    """Central configuration for database connectivity."""

    @staticmethod
    def get_database_url() -> str:
        """Returns the configured database URL or connection string.
        
        Examples:
            - sqlite:///path/to/adcs.db (or raw file path in ADCS_DB_PATH)
            - postgresql://user:pass@host:5432/adcs
        """
        # First check explicit DATABASE_URL
        url = os.environ.get("DATABASE_URL", "").strip()
        if url:
            return url
        
        # Fallback to ADCS_DB_PATH (SQLite legacy / standard mode)
        legacy_path = os.environ.get("ADCS_DB_PATH", "").strip()
        if legacy_path:
            return f"sqlite:///{legacy_path}"
        
        return ""

    @staticmethod
    def get_dialect(db_url: Optional[str] = None) -> str:
        url = db_url or DBConfig.get_database_url()
        if url.startswith("postgresql://") or url.startswith("postgres://"):
            return DatabaseDialect.POSTGRESQL
        return DatabaseDialect.SQLITE


class DBConnection:
    """Unified wrapper around database connections (SQLite and PostgreSQL)."""

    def __init__(self, raw_connection: Any, dialect: str):
        self.raw = raw_connection
        self.dialect = dialect

    def cursor(self) -> Any:
        return self.raw.cursor()

    def commit(self) -> None:
        self.raw.commit()

    def rollback(self) -> None:
        self.raw.rollback()

    def close(self) -> None:
        self.raw.close()

    def execute(self, sql: str, params: Union[Tuple, List, Dict] = ()) -> Any:
        """Executes a query, automatically adapting placeholders (? vs %s) if needed."""
        adapted_sql = self.adapt_sql(sql)
        cursor = self.cursor()
        cursor.execute(adapted_sql, params)
        return cursor

    def executemany(self, sql: str, seq_of_params: List[Union[Tuple, Dict]]) -> Any:
        adapted_sql = self.adapt_sql(sql)
        cursor = self.cursor()
        cursor.executemany(adapted_sql, seq_of_params)
        return cursor

    def adapt_sql(self, sql: str) -> str:
        """Translates basic SQLite syntax to PostgreSQL where applicable."""
        if self.dialect == DatabaseDialect.POSTGRESQL:
            # Replace '?' parameter markers with '%s' for psycopg2/pg8000
            # Replace AUTOINCREMENT with SERIAL/IDENTITY if found in DDL
            adapted = sql.replace("?", "%s")
            adapted = adapted.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
            adapted = adapted.replace("DATETIME DEFAULT CURRENT_TIMESTAMP", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
            return adapted
        return sql


class DatabaseEngine:
    """Thread-safe database manager and connection provider."""

    _instances: Dict[str, DatabaseEngine] = {}
    _lock = threading.Lock()

    def __init__(self, connection_url_or_path: str):
        self.raw_target = connection_url_or_path
        self.dialect = DBConfig.get_dialect(connection_url_or_path)
        self.is_sqlite = (self.dialect == DatabaseDialect.SQLITE)
        self._local = threading.local()

        if self.is_sqlite:
            # Parse path from url
            if self.raw_target.startswith("sqlite:///"):
                self.sqlite_path = Path(self.raw_target.replace("sqlite:///", "")).expanduser().resolve()
            elif self.raw_target.startswith("sqlite://"):
                self.sqlite_path = Path(self.raw_target.replace("sqlite://", "")).expanduser().resolve()
            else:
                self.sqlite_path = Path(self.raw_target).expanduser().resolve()
        else:
            self.sqlite_path = None

    @classmethod
    def get_engine(cls, connection_url_or_path: Optional[str] = None) -> DatabaseEngine:
        target = connection_url_or_path or DBConfig.get_database_url()
        if not target:
            raise RuntimeError("Database target not configured (DATABASE_URL or ADCS_DB_PATH required).")
        with cls._lock:
            if target not in cls._instances:
                cls._instances[target] = cls(target)
            return cls._instances[target]

    def connect(self) -> DBConnection:
        """Instantiates a new connection or returns a pooled driver connection."""
        if self.is_sqlite:
            if self.sqlite_path.name.casefold() == "adcs_backup.db":
                raise RuntimeError("Access denied: targeting preserved adcs_backup.db.")
            self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(
                str(self.sqlite_path),
                timeout=30.0,
                check_same_thread=False
            )
            # Enable foreign keys and WAL for concurrency
            conn.execute("PRAGMA foreign_keys = ON;")
            try:
                conn.execute("PRAGMA journal_mode = WAL;")
            except Exception:
                pass
            return DBConnection(conn, self.dialect)
        else:
            # PostgreSQL driver connection (supports psycopg2, psycopg, or asyncpg adapter)
            try:
                import psycopg2
                conn = psycopg2.connect(self.raw_target)
                return DBConnection(conn, self.dialect)
            except ImportError:
                try:
                    import psycopg
                    conn = psycopg.connect(self.raw_target)
                    return DBConnection(conn, self.dialect)
                except ImportError:
                    raise RuntimeError(
                        "PostgreSQL target requested but neither 'psycopg2' nor 'psycopg' is installed."
                    )

    @contextlib.contextmanager
    def transaction(self) -> Generator[DBConnection, None, None]:
        """Context manager providing an atomic transaction block with rollback on error."""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @contextlib.contextmanager
    def session(self) -> Generator[DBConnection, None, None]:
        """Context manager providing a safe database connection handle."""
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    def get_sqlalchemy_url(self, async_driver: bool = False) -> str:
        """Returns a SQLAlchemy-compatible URL for SQLite, PostgreSQL (psycopg2), or asyncpg."""
        if self.is_sqlite:
            driver = "sqlite+aiosqlite" if async_driver else "sqlite"
            return f"{driver}:///{self.sqlite_path}"
        base = self.raw_target
        if base.startswith("postgres://"):
            base = "postgresql://" + base[len("postgres://"):]
        if async_driver:
            return base.replace("postgresql://", "postgresql+asyncpg://", 1)
        return base

    def create_sqlalchemy_engine(self, async_driver: bool = False) -> Any:
        """Creates a SQLAlchemy sync or async engine when SQLAlchemy is installed."""
        url = self.get_sqlalchemy_url(async_driver=async_driver)
        if async_driver:
            from sqlalchemy.ext.asyncio import create_async_engine
            return create_async_engine(url, pool_pre_ping=True)
        from sqlalchemy import create_engine
        return create_engine(url, pool_pre_ping=True)
