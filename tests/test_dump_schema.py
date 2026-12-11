import hashlib
import sqlite3

import pytest

from scripts.db.dump_schema import dump_schema


def test_schema_dump_requires_existing_explicit_database(tmp_path):
    with pytest.raises(FileNotFoundError):
        dump_schema(tmp_path / "missing.db")
    assert not (tmp_path / "missing.db").exists()


def test_schema_dump_reads_without_modifying_database(tmp_path, capsys):
    database = tmp_path / "schema.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, value TEXT)")
    before = hashlib.sha256(database.read_bytes()).hexdigest()

    dump_schema(database)

    assert "CREATE TABLE sample" in capsys.readouterr().out
    assert hashlib.sha256(database.read_bytes()).hexdigest() == before
