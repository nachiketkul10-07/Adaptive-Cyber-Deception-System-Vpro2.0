import os
import pytest
from pathlib import Path

from adcs.storage.database_engine import DatabaseEngine, DatabaseDialect, DBConfig, DBConnection


def test_database_engine_sqlite_initialization(tmp_path):
    test_db = tmp_path / "test_engine.db"
    engine = DatabaseEngine.get_engine(str(test_db))
    
    assert engine.dialect == DatabaseDialect.SQLITE
    assert engine.is_sqlite is True
    assert engine.sqlite_path == test_db.resolve()

    with engine.session() as conn:
        assert isinstance(conn, DBConnection)
        conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT);")
        conn.commit()

    with engine.transaction() as conn:
        conn.execute("INSERT INTO items (name) VALUES (?);", ("test_item",))

    with engine.session() as conn:
        cursor = conn.execute("SELECT name FROM items;")
        rows = cursor.fetchall()
        assert len(rows) == 1
        assert rows[0][0] == "test_item"


def test_database_engine_transaction_rollback_on_error(tmp_path):
    test_db = tmp_path / "test_rollback.db"
    engine = DatabaseEngine.get_engine(str(test_db))

    with engine.session() as conn:
        conn.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT);")
        conn.commit()

    with pytest.raises(ValueError):
        with engine.transaction() as conn:
            conn.execute("INSERT INTO users (id, username) VALUES (?, ?);", (1, "alice"))
            raise ValueError("Simulated unexpected failure")

    with engine.session() as conn:
        cursor = conn.execute("SELECT COUNT(*) FROM users;")
        count = cursor.fetchone()[0]
        assert count == 0


def test_database_engine_preserves_backup_protection(tmp_path):
    backup_db = tmp_path / "adcs_backup.db"
    engine = DatabaseEngine.get_engine(str(backup_db))
    with pytest.raises(RuntimeError, match="adcs_backup.db"):
        engine.connect()


def test_database_engine_sql_adaptation():
    conn = DBConnection(None, DatabaseDialect.POSTGRESQL)
    sql_sqlite = "CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP);"
    adapted = conn.adapt_sql(sql_sqlite)
    assert "SERIAL PRIMARY KEY" in adapted
    assert "TIMESTAMP DEFAULT CURRENT_TIMESTAMP" in adapted

    query = "SELECT * FROM users WHERE id = ? AND name = ?"
    adapted_query = conn.adapt_sql(query)
    assert adapted_query == "SELECT * FROM users WHERE id = %s AND name = %s"


def test_database_engine_sqlalchemy_urls():
    pg_engine = DatabaseEngine("postgres://adcs:secret@db.internal:5432/adcs")
    assert pg_engine.get_sqlalchemy_url(async_driver=False) == "postgresql://adcs:secret@db.internal:5432/adcs"
    assert pg_engine.get_sqlalchemy_url(async_driver=True) == "postgresql+asyncpg://adcs:secret@db.internal:5432/adcs"
