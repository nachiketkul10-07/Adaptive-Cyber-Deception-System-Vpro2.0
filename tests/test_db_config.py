import os
from pathlib import Path
import subprocess
import sys

import pytest

from adcs.storage.db_config import configured_database_path


def _run_fresh_config_import(database_path=None):
    project_root = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.pop("ADCS_DB_PATH", None)
    if database_path is not None:
        environment["ADCS_DB_PATH"] = str(database_path)
    existing_pythonpath = environment.get("PYTHONPATH", "")
    environment["PYTHONPATH"] = os.pathsep.join(
        value for value in (str(project_root / "src"), existing_pythonpath) if value
    )
    return subprocess.run(
        [sys.executable, "-c", "import adcs.storage.db_config"],
        cwd=project_root,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_database_path_must_be_explicit(monkeypatch):
    monkeypatch.delenv("ADCS_DB_PATH", raising=False)

    with pytest.raises(RuntimeError, match="ADCS_DB_PATH must be set"):
        configured_database_path()


def test_database_path_rejects_preserved_backup(monkeypatch, tmp_path):
    monkeypatch.setenv("ADCS_DB_PATH", str(tmp_path / "adcs_backup.db"))

    with pytest.raises(RuntimeError, match="preserved adcs_backup.db"):
        configured_database_path()


def test_database_path_accepts_explicit_local_target_without_creating_it(monkeypatch, tmp_path):
    target = tmp_path / "isolated.db"
    monkeypatch.setenv("ADCS_DB_PATH", str(target))

    assert configured_database_path() == target.resolve()
    assert not target.exists()


def test_database_config_import_fails_without_path_or_on_backup(tmp_path):
    unset = _run_fresh_config_import()
    assert unset.returncode != 0
    assert "ADCS_DB_PATH must be set" in unset.stderr

    backup = tmp_path / "adcs_backup.db"
    protected = _run_fresh_config_import(backup)
    assert protected.returncode != 0
    assert "preserved adcs_backup.db" in protected.stderr
    assert not backup.exists()
