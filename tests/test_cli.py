import hashlib
import sqlite3

import pytest

from adcs import cli


def test_create_admin_requires_explicit_database_before_secret_or_auth_import(monkeypatch):
    monkeypatch.delenv("ADCS_DB_PATH", raising=False)
    monkeypatch.setattr(cli, "_load_env", lambda: None)
    monkeypatch.setattr(
        cli,
        "_require_secret_key",
        lambda: pytest.fail("database guard must run before secret processing"),
    )

    with pytest.raises(SystemExit) as error:
        cli.cmd_create_admin()

    assert error.value.code == 2


def test_create_admin_refuses_backup_database(monkeypatch, tmp_path):
    monkeypatch.setenv("ADCS_DB_PATH", str(tmp_path / "adcs_backup.db"))
    monkeypatch.setattr(cli, "_load_env", lambda: None)
    monkeypatch.setattr(
        cli,
        "_require_secret_key",
        lambda: pytest.fail("backup guard must run before secret processing"),
    )

    with pytest.raises(SystemExit) as error:
        cli.cmd_create_admin()

    assert error.value.code == 2


def test_explicit_non_backup_database_path_is_accepted(monkeypatch, tmp_path):
    configured_path = tmp_path / "adcs-demo.db"
    monkeypatch.setenv("ADCS_DB_PATH", str(configured_path))

    assert cli._require_explicit_database_path() == configured_path.resolve()
    assert not configured_path.exists()


def test_backup_and_restore_commands_create_verified_copies_without_mutating_source(tmp_path):
    source = tmp_path / "source.db"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY, value TEXT NOT NULL)")
        connection.execute("INSERT INTO sample(value) VALUES ('preserved')")
    source_before = hashlib.sha256(source.read_bytes()).hexdigest()

    backup = cli._copy_database_to_new_path(source, tmp_path / "backup-copy.db")
    restored = cli._copy_database_to_new_path(backup, tmp_path / "restored-copy.db")

    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_before
    with sqlite3.connect(restored) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("SELECT value FROM sample").fetchone()[0] == "preserved"


def test_database_copy_refuses_existing_and_protected_backup_destinations(tmp_path):
    source = tmp_path / "source.db"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")

    existing = tmp_path / "existing.db"
    existing.write_bytes(b"leave me unchanged")
    with pytest.raises(FileExistsError):
        cli._copy_database_to_new_path(source, existing)
    assert existing.read_bytes() == b"leave me unchanged"

    protected_name = tmp_path / "adcs_backup.db"
    with pytest.raises(ValueError, match="preserved adcs_backup"):
        cli._copy_database_to_new_path(source, protected_name)
    assert not protected_name.exists()


def test_database_copy_rejects_same_source_and_destination(tmp_path):
    source = tmp_path / "source.db"
    with sqlite3.connect(source) as connection:
        connection.execute("CREATE TABLE sample (value TEXT)")

    with pytest.raises(ValueError, match="differ from the source"):
        cli._copy_database_to_new_path(source, source)
