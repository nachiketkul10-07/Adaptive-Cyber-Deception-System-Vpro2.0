import sqlite3
from datetime import datetime
import os
import subprocess
import sys
from pathlib import Path

import pytest

from adcs.models.access_event import AccessEvent
from adcs.storage.behavior_database import BehaviorDatabase
from adcs.storage.system_database import SystemDatabase
from scripts.db.migrate_db import migrate


def test_additive_migration_preserves_rows_and_is_repeatable(tmp_path):
    database = tmp_path / "isolated-copy.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT NOT NULL)")
        connection.execute("INSERT INTO users (id, username) VALUES (1, 'preserved-user')")
        connection.execute("""CREATE TABLE sessions (
            id INTEGER PRIMARY KEY, session_id_hash TEXT UNIQUE NOT NULL,
            username TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
            mfa_verified BOOLEAN DEFAULT 0, step_up_verified_at TEXT
        )""")
        connection.execute(
            "INSERT INTO sessions (session_id_hash, username, created_at, expires_at, mfa_verified) "
            "VALUES ('hash-1', 'preserved-user', '2026-01-01', '2027-01-01', 0)"
        )

    backup = migrate(database)
    assert backup is not None and backup.is_file()
    with sqlite3.connect(database) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(users)")}
        assert "temporary_password_expires_at" in columns
        assert connection.execute("SELECT id, username FROM users").fetchall() == [(1, "preserved-user")]
        session_columns = {row[1] for row in connection.execute("PRAGMA table_info(sessions)")}
        assert "pending_mfa_secret_encrypted" in session_columns
        assert connection.execute(
            "SELECT session_id_hash, username, pending_mfa_secret_encrypted FROM sessions"
        ).fetchall() == [("hash-1", "preserved-user", None)]
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    with sqlite3.connect(backup) as connection:
        assert connection.execute("SELECT id, username FROM users").fetchall() == [(1, "preserved-user")]
        assert "temporary_password_expires_at" not in {
            row[1] for row in connection.execute("PRAGMA table_info(users)")
        }
        assert "pending_mfa_secret_encrypted" not in {
            row[1] for row in connection.execute("PRAGMA table_info(sessions)")
        }

    assert migrate(database, backup=False) is None


def test_migration_refuses_preserved_backup_filename(tmp_path):
    database = tmp_path / "adcs_backup.db"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT NOT NULL)")
        connection.execute("INSERT INTO users (id, username) VALUES (1, 'untouched')")
    before = database.read_bytes()

    with pytest.raises(ValueError, match="preserved adcs_backup.db"):
        migrate(database)

    assert database.read_bytes() == before


def test_runtime_refuses_old_session_schema_without_mutating_it(tmp_path):
    database = tmp_path / "old-session-schema.db"
    with sqlite3.connect(database) as connection:
        connection.execute("""CREATE TABLE sessions (
            id INTEGER PRIMARY KEY, session_id_hash TEXT UNIQUE NOT NULL,
            username TEXT NOT NULL, created_at TEXT NOT NULL, expires_at TEXT NOT NULL,
            mfa_verified BOOLEAN DEFAULT 0, step_up_verified_at TEXT
        )""")
        connection.execute(
            "INSERT INTO sessions (session_id_hash, username, created_at, expires_at) "
            "VALUES ('existing-hash', 'preserved-user', '2026-01-01', '2027-01-01')"
        )
    before = database.read_bytes()

    with pytest.raises(RuntimeError, match="schema migration required for secure MFA enrollment"):
        SystemDatabase(database)

    assert database.read_bytes() == before
    with sqlite3.connect(database) as connection:
        assert "pending_mfa_secret_encrypted" not in {
            row[1] for row in connection.execute("PRAGMA table_info(sessions)")
        }
        assert connection.execute(
            "SELECT session_id_hash, username FROM sessions"
        ).fetchall() == [("existing-hash", "preserved-user")]


def test_audit_adoption_cli_only_adopts_a_new_database_copy(tmp_path):
    source = tmp_path / "legacy.db"
    output = tmp_path / "adopted-copy.db"
    with sqlite3.connect(source) as connection:
        connection.execute("""CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT,
            detail TEXT, status TEXT NOT NULL
        )""")
        connection.execute(
            "INSERT INTO audit_log (timestamp, actor, action, target, detail, status) "
            "VALUES ('2026-01-01T00:00:00Z', 'tester', 'seed', 'item', 'synthetic', 'OK')"
        )
    source_before = source.read_bytes()
    repository = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.update({
        "ADCS_DB_PATH": str(output),
        "ADCS_SECRET_KEY": "isolated-test-secret-key-32-bytes-minimum",
        "ADCS_AUDIT_ALLOW_UNANCHORED_MIGRATION": "false",
        "PYTHONPATH": os.pathsep.join(filter(None, [str(repository / "src"), environment.get("PYTHONPATH", "")])),
    })

    completed = subprocess.run(
        [sys.executable, "-m", "adcs.cli", "adopt-audit-chain-copy", "--source", str(source), "--output", str(output)],
        cwd=repository,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert completed.returncode == 0, completed.stderr
    assert source.read_bytes() == source_before
    assert output.is_file()
    assert '"valid": true' in completed.stdout
    assert '"anchor": "LEGACY_BACKFILL_UNANCHORED"' in completed.stdout
    with sqlite3.connect(output) as connection:
        assert connection.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == 1
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_behavior_event_migration_preserves_legacy_rows_and_round_trips_snapshot(tmp_path):
    database = tmp_path / "legacy-behavior.db"
    with sqlite3.connect(database) as connection:
        connection.execute("""
            CREATE TABLE access_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                device TEXT NOT NULL,
                filename TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                risk_score REAL NOT NULL,
                risk_level TEXT NOT NULL,
                trust_value REAL NOT NULL DEFAULT 0.5,
                effective_risk REAL NOT NULL DEFAULT 0.0,
                baseline_decision TEXT NOT NULL DEFAULT 'UNKNOWN',
                policy_name TEXT NOT NULL DEFAULT 'UNKNOWN',
                policy_reason TEXT NOT NULL DEFAULT '',
                response_mode TEXT NOT NULL DEFAULT 'UNKNOWN',
                trace_id TEXT
            )
        """)
        connection.execute(
            "INSERT INTO access_events (username, device, filename, timestamp, risk_score, risk_level) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            ("legacy-user", "legacy-device", "legacy.txt", datetime.now().isoformat(), 0.2, "LOW"),
        )

    behavior = BehaviorDatabase(database)
    behavior.upgrade_table()
    legacy, = [event for event in behavior.get_all_events() if event["username"] == "legacy-user"]
    assert legacy["feature_snapshot"] == {}

    expected_snapshot = {
        "scores": {"location_consistency": 0.5, "anomaly_score": 0.5},
        "availability": {"location_consistency": False, "anomaly_score": False},
        "history_count": 0,
        "first_access_to_resource": True,
    }
    behavior.save_event(AccessEvent(
        username="current-user",
        device="current-device",
        filename="current.txt",
        timestamp=datetime.now(),
        risk_score=0.3,
        risk_level="LOW",
        request_id="req-test",
        feature_snapshot=expected_snapshot,
    ))
    current, = [event for event in behavior.get_all_events() if event["username"] == "current-user"]
    assert current["feature_snapshot"] == expected_snapshot
    user_event, = behavior.get_user_events("current-user")
    assert user_event.feature_snapshot == expected_snapshot

    with sqlite3.connect(database) as connection:
        assert connection.execute("SELECT COUNT(*) FROM access_events").fetchone()[0] == 2
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
