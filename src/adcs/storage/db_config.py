"""Shared database-path configuration for all ADCS persistence modules."""

import os
from pathlib import Path


def configured_database_path() -> Path:
    configured_path = os.environ.get("ADCS_DB_PATH", "").strip()
    if not configured_path:
        raise RuntimeError(
            "ADCS_DB_PATH must be set to an explicit SQLite file before importing ADCS persistence."
        )

    database_path = Path(configured_path).expanduser().resolve()
    if database_path.name.casefold() == "adcs_backup.db":
        raise RuntimeError("ADCS_DB_PATH cannot target the preserved adcs_backup.db file.")
    return database_path


DATABASE_PATH = configured_database_path()
