"""Safe, additive SQLite schema migration for ADCS.

An explicit SQLite path is required. A consistent backup is written beside the
database before any schema change. The existing adcs_backup.db is deliberately
never selected or overwritten.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from pathlib import Path
import sqlite3


def migrate(database_path: str | Path, *, backup: bool = True) -> Path | None:
    path = Path(database_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database does not exist: {path}")
    if path.name.casefold() == "adcs_backup.db":
        raise ValueError("Refusing to migrate the preserved adcs_backup.db file.")

    backup_path = None
    if backup:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = path.with_name(f"{path.stem}.pre-migration-{stamp}{path.suffix}")
        source = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        destination = sqlite3.connect(str(backup_path))
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()

    conn = sqlite3.connect(str(path))
    try:
        tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "users" not in tables:
            raise RuntimeError("Database has no users table; refusing to create or reset a project database.")

        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
        if "temporary_password_expires_at" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN temporary_password_expires_at TEXT")

        if "sessions" in tables:
            session_columns = {row[1] for row in conn.execute("PRAGMA table_info(sessions)")}
            if "pending_mfa_secret_encrypted" not in session_columns:
                conn.execute("ALTER TABLE sessions ADD COLUMN pending_mfa_secret_encrypted TEXT")
        conn.commit()

        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise RuntimeError(f"SQLite integrity check failed after migration: {integrity}")
        return backup_path
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", help="Explicit SQLite database path; no project database is selected by default")
    args = parser.parse_args()
    print(f"Migrating {Path(args.database).resolve()}")
    print(f"Backup: {migrate(args.database) or 'not created'}")
    print("Migration complete; existing rows were preserved.")
