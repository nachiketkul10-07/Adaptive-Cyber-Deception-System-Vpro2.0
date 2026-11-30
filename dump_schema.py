import argparse
import sqlite3
from pathlib import Path
from urllib.parse import quote


def dump_schema(database_path):
    path = Path(database_path).expanduser().resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Database does not exist: {path}")
    uri = f"file:{quote(path.as_posix(), safe='/:')}?mode=ro"
    connection = sqlite3.connect(uri, uri=True)
    try:
        tables = connection.execute(
            "SELECT name, sql FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    finally:
        connection.close()
    for name, sql in tables:
        print(f"Table: {name}")
        print(f"{sql}\n")

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Read a SQLite schema without modifying the database.")
    parser.add_argument("database", help="Explicit SQLite database path")
    args = parser.parse_args()
    dump_schema(args.database)
