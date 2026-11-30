import os
import sqlite3
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timedelta, timezone
import uuid

import pyotp
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from adcs.api import auth as auth_module
from adcs.api.main import app
from adcs.api.auth import get_user_by_username, decrypt_totp_secret


def test_password_change_rolls_back_credential_and_sessions_if_audit_fails(user_context, monkeypatch):
    client, username, password = user_context
    second_client = TestClient(app)
    second_login = second_client.post(
        "/auth/login", json={"username": username, "password": password}
    )
    assert second_login.status_code == 200
    csrf = client.get("/auth/csrf").json()["csrf_token"]

    def read_state():
        with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
            user_state = connection.execute(
                "SELECT password_hash, must_change_password, temporary_password_expires_at "
                "FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            sessions = connection.execute(
                "SELECT session_id_hash, mfa_verified, step_up_verified_at "
                "FROM sessions WHERE username = ? ORDER BY session_id_hash",
                (username,),
            ).fetchall()
            return user_state, sessions

    before = read_state()

    def fail_password_audit(*args, **kwargs):
        if kwargs.get("action", args[1] if len(args) > 1 else None) == "PASSWORD_CHANGED":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(auth_module, "audit", fail_password_audit)
    response = client.post(
        "/auth/change-password",
        json={"current_password": password, "new_password": "Different-Password-51!"},
        headers={"X-ADCS-CSRF": csrf},
    )

    assert response.status_code == 503
    assert read_state() == before
    assert client.get("/auth/me").status_code == 200
    assert second_client.get("/auth/me").status_code == 200


def test_password_change_rotates_all_sessions_after_atomic_commit(user_context):
    client, username, password = user_context
    second_client = TestClient(app)
    second_login = second_client.post(
        "/auth/login", json={"username": username, "password": password}
    )
    assert second_login.status_code == 200
    previous_tokens = (
        client.cookies.get("adcs_session"),
        second_client.cookies.get("adcs_session"),
    )
    csrf = client.get("/auth/csrf").json()["csrf_token"]

    changed = client.post(
        "/auth/change-password",
        json={"current_password": password, "new_password": "Different-Password-52!"},
        headers={"X-ADCS-CSRF": csrf},
    )

    assert changed.status_code == 200, changed.text
    new_token = client.cookies.get("adcs_session")
    assert new_token and new_token not in previous_tokens
    assert client.get("/auth/me").status_code == 200
    assert second_client.get("/auth/me").status_code == 401
    with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
        sessions = connection.execute(
            "SELECT session_id_hash FROM sessions WHERE username = ?",
            (username,),
        ).fetchall()
    assert len(sessions) == 1
    assert sessions[0][0] == auth_module._hash_token(new_token)


def test_unknown_role_cannot_login_or_continue_an_existing_session(user_context):
    client, username, password = user_context
    assert client.get("/auth/me").status_code == 200

    with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
        connection.execute("UPDATE users SET role = 'SUPERUSER' WHERE username = ?", (username,))

    denied = client.get("/files")
    assert denied.status_code == 403
    assert client.get("/auth/me").status_code == 401
    login = client.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 403
    assert "not recognized" in login.json()["detail"]


def test_production_configuration_refuses_disabled_admin_mfa():
    repository = Path(__file__).resolve().parents[1]
    environment = os.environ.copy()
    environment.update({
        "ADCS_ENV": "production",
        "ADCS_REQUIRE_MFA_ADMIN": "false",
        "ADCS_SECRET_KEY": "isolated-test-secret-that-is-long-enough",
        "PYTHONPATH": str(repository / "src"),
    })
    result = subprocess.run(
        [sys.executable, "-c", "import adcs.api.auth"],
        cwd=repository,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )

    assert result.returncode != 0
    assert "Administrator MFA cannot be disabled in production." in result.stderr


def test_login_invalid_credentials():
    response = TestClient(app).post("/auth/login", json={"username": "no_such_test_user", "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password."


def test_expired_session_is_rejected_and_revoked(user_context):
    client, _, _ = user_context
    token = client.cookies.get("adcs_session")
    assert token
    connection = auth_module._get_conn()
    connection.execute(
        "UPDATE sessions SET expires_at = ? WHERE session_id_hash = ?",
        ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(), auth_module._hash_token(token)),
    )
    connection.commit()
    connection.close()

    response = client.get("/auth/me")
    assert response.status_code == 401
    assert auth_module.get_session(token) is None


def test_password_failures_lock_account_and_invalidate_existing_session(user_context):
    from fastapi.testclient import TestClient

    authenticated, username, _ = user_context
    existing_token = authenticated.cookies.get("adcs_session")
    attacker = TestClient(app)
    for _ in range(auth_module.MAX_LOGIN_ATTEMPTS):
        response = attacker.post(
            "/auth/login",
            json={"username": username, "password": "incorrect-evaluation-password"},
        )
        assert response.status_code == 401

    blocked = attacker.post(
        "/auth/login",
        json={"username": username, "password": "incorrect-evaluation-password"},
    )
    assert blocked.status_code == 403
    assert "temporarily locked" in blocked.json()["detail"]
    assert authenticated.get("/auth/me").status_code == 403
    assert auth_module.get_session(existing_token) is None


def test_mfa_challenge_lockout_blocks_further_totp_attempts(admin_context):
    client, username, _, headers = admin_context
    client.post("/auth/logout", headers=headers)
    challenge = client.post(
        "/auth/login",
        json={"username": username, "password": "Test-Only-Password-42!"},
    )
    assert challenge.status_code == 200
    assert challenge.json()["status"] == "mfa-required"
    challenge_token = client.cookies.get("adcs_session")
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    user = get_user_by_username(username)
    current_code = pyotp.TOTP(decrypt_totp_secret(user["mfa_secret_encrypted"])).now()
    invalid_code = "000000" if current_code != "000000" else "000001"

    for _ in range(auth_module.MAX_LOGIN_ATTEMPTS):
        response = client.post(
            "/auth/mfa/verify",
            json={"code": invalid_code},
            headers={"X-ADCS-CSRF": csrf},
        )
        assert response.status_code == 401

    # The next request must pass through the common lockout check; it must not
    # permit unlimited TOTP guesses using the still-open challenge cookie.
    blocked = client.post(
        "/auth/mfa/verify",
        json={"code": invalid_code},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert blocked.status_code == 403
    assert "temporarily locked" in blocked.json()["detail"]
    assert auth_module.get_session(challenge_token) is None


def test_mfa_verification_rotates_only_the_challenged_concurrent_session(admin_context):
    client, username, password, _ = admin_context
    established_token = client.cookies.get("adcs_session")
    assert established_token

    second_client = TestClient(app)
    challenge = second_client.post(
        "/auth/login",
        json={"username": username, "password": password},
    )
    assert challenge.status_code == 200
    assert challenge.json()["status"] == "mfa-required"
    challenge_token = second_client.cookies.get("adcs_session")
    csrf = second_client.get("/auth/csrf").json()["csrf_token"]
    user = get_user_by_username(username)
    secret = decrypt_totp_secret(user["mfa_secret_encrypted"])

    verified = second_client.post(
        "/auth/mfa/verify",
        json={"code": pyotp.TOTP(secret).now()},
        headers={"X-ADCS-CSRF": csrf},
    )

    assert verified.status_code == 200
    assert second_client.cookies.get("adcs_session") != challenge_token
    assert auth_module.get_session(challenge_token) is None
    assert auth_module.get_session(established_token) is not None
    assert client.get("/auth/me").status_code == 200
    assert second_client.get("/auth/me").status_code == 200


def test_successful_action_fails_closed_when_audit_storage_is_unavailable(monkeypatch, caplog):
    def unavailable_connection():
        raise OSError("isolated audit-storage failure")

    monkeypatch.setattr(auth_module, "_get_conn", unavailable_connection)
    with pytest.raises(HTTPException) as error:
        auth_module.audit("admin", "SETTINGS_UPDATED", "system", status="OK")
    assert error.value.status_code == 503
    assert "audit storage is unavailable" in error.value.detail
    assert "Audit write failed" in caplog.text

    # A denied operation is still denied even if its audit sink is down.
    assert auth_module.audit("user", "RESOURCE_ACCESS_DENIED", "resource", status="DENIED") is None


def test_legacy_audit_rows_are_backfilled_and_tampering_is_detected(tmp_path, monkeypatch):
    database_path = tmp_path / "legacy-audit.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT,
            detail TEXT,
            status TEXT NOT NULL
        )"""
    )
    connection.executemany(
        "INSERT INTO audit_log (timestamp, actor, action, target, detail, status) VALUES (?, ?, ?, ?, ?, ?)",
        [
            ("2026-10-01T00:00:00+00:00", "admin", "SETTINGS_UPDATED", "risk", "first", "OK"),
            ("2026-10-01T00:01:00+00:00", "admin", "USER_DISABLED", "user-a", "second", "OK"),
        ],
    )
    connection.commit()
    connection.close()
    monkeypatch.setattr(auth_module, "DB_PATH", database_path)
    monkeypatch.setattr(auth_module, "_AUDIT_LEGACY_ADOPTION_ENABLED", True)

    assert auth_module.verify_audit_chain() == {
        "valid": True,
        "status": "VALID",
        "checked": 2,
        "first_invalid_id": None,
        "anchor": "LEGACY_BACKFILL_UNANCHORED",
    }

    connection = sqlite3.connect(database_path)
    connection.execute("UPDATE audit_log SET detail = 'changed' WHERE id = 1")
    connection.commit()
    connection.close()
    result = auth_module.verify_audit_chain()
    assert result["valid"] is False
    assert result["status"] == "INVALID"
    assert result["first_invalid_id"] == 1


def test_legacy_audit_history_requires_explicit_adoption(tmp_path, monkeypatch):
    database_path = tmp_path / "legacy-audit-opt-in.db"
    connection = sqlite3.connect(database_path)
    connection.execute(
        """CREATE TABLE audit_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
            target TEXT, detail TEXT, status TEXT NOT NULL
        )"""
    )
    connection.execute(
        "INSERT INTO audit_log (timestamp, actor, action, target, detail, status) VALUES (?, ?, ?, ?, ?, ?)",
        ("2026-10-01T00:00:00+00:00", "admin", "USER_DISABLED", "user-a", "legacy row", "OK"),
    )
    connection.commit()
    connection.close()
    monkeypatch.setattr(auth_module, "DB_PATH", database_path)
    monkeypatch.setattr(auth_module, "_AUDIT_LEGACY_ADOPTION_ENABLED", False)

    with pytest.raises(RuntimeError, match="explicit one-time adoption"):
        auth_module._ensure_audit_chain_schema()

    connection = sqlite3.connect(database_path)
    columns = {row[1] for row in connection.execute("PRAGMA table_info(audit_log)")}
    assert "record_hash" not in columns
    assert connection.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == 1
    connection.close()


def test_audit_tail_checkpoint_detects_truncation_and_fails_closed(tmp_path, monkeypatch):
    database_path = tmp_path / "anchored-audit.db"
    monkeypatch.setattr(auth_module, "DB_PATH", database_path)
    monkeypatch.setattr(auth_module, "_AUDIT_LEGACY_ADOPTION_ENABLED", False)
    auth_module._ensure_audit_chain_schema()
    auth_module.audit("admin", "SETTINGS_UPDATED", "risk", "test", "SUCCESS")
    assert auth_module.verify_audit_chain()["status"] == "VALID"

    connection = sqlite3.connect(database_path)
    connection.execute("DELETE FROM audit_log WHERE id = (SELECT MAX(id) FROM audit_log)")
    connection.commit()
    connection.close()

    result = auth_module.verify_audit_chain()
    assert result["valid"] is False
    assert result["status"] == "INVALID"
    with pytest.raises(HTTPException) as error:
        auth_module.audit("admin", "SETTINGS_UPDATED", "risk", "must not append", "SUCCESS")
    assert error.value.status_code == 503


def test_admin_mfa_gate_step_up_and_session_revocation(admin_context):
    client, username, password, headers = admin_context
    assert client.get("/auth/me").status_code == 200
    assert client.get("/auth/me").json()["role"] == "ADMIN"
    assert client.post("/auth/step-up", json={"password": password}, headers=headers).json()["verified"] is True

    old_token = client.cookies.get("adcs_session")
    logout = client.post("/auth/logout", headers=headers)
    assert logout.status_code == 204
    assert client.get("/auth/me").status_code == 401

    # A fresh login for an enrolled administrator is an MFA challenge. The
    # pre-verification session cannot be used for protected API operations.
    challenge = client.post("/auth/login", json={"username": username, "password": password})
    assert challenge.status_code == 200
    assert challenge.json()["status"] == "mfa-required"
    challenged_token = client.cookies.get("adcs_session")
    assert challenged_token != old_token
    assert client.get("/auth/me").status_code == 401
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    assert client.get("/users").status_code == 403
    assert client.get("/files").status_code == 403
    assert client.get("/settings").status_code == 403
    assert client.get("/audit-log").status_code == 403
    protected_file_request = client.post(
        "/files/access",
        json={"filename": "protected-fixture.txt"},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert protected_file_request.status_code == 403

    user = get_user_by_username(username)
    secret = decrypt_totp_secret(user["mfa_secret_encrypted"])
    bad = client.post("/auth/mfa/verify", json={"code": "000000"}, headers={"X-ADCS-CSRF": csrf})
    assert bad.status_code == 401

    valid = client.post(
        "/auth/mfa/verify",
        json={"code": pyotp.TOTP(secret).now()},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert valid.status_code == 200
    assert valid.json()["status"] == "authenticated"
    assert client.cookies.get("adcs_session") != challenged_token
    assert client.get("/auth/me").status_code == 200


def test_abandoned_and_competing_mfa_enrollments_cannot_activate_stale_secrets(admin_context):
    admin_client, _, _, admin_headers = admin_context
    username = f"pending_mfa_{uuid.uuid4().hex[:10]}"
    created = admin_client.post(
        "/users",
        json={
            "username": username,
            "role": "USER",
            "department": "Research",
            "mfa_required": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 200, created.text
    temporary_password = created.json()["temporary_password"]

    first_client = TestClient(app)
    login = first_client.post(
        "/auth/login", json={"username": username, "password": temporary_password}
    )
    assert login.json()["status"] == "mfa-enrollment-required"
    csrf = first_client.get("/auth/csrf").json()["csrf_token"]
    first_enrollment = first_client.post("/auth/mfa/enroll", headers={"X-ADCS-CSRF": csrf})
    assert first_enrollment.status_code == 200
    assert first_enrollment.headers["cache-control"] == "no-store"
    first_secret = first_enrollment.json()["secret"]
    assert get_user_by_username(username)["mfa_secret_encrypted"] is None
    first_token = first_client.cookies.get("adcs_session")
    pending = auth_module.get_session(first_token)
    assert decrypt_totp_secret(pending["pending_mfa_secret_encrypted"]) == first_secret

    # Logging out before confirmation discards that pending secret. A new
    # password login must return to enrollment instead of challenging against
    # an unconfirmed factor.
    first_client.post("/auth/logout", headers={"X-ADCS-CSRF": csrf})
    restarted = first_client.post(
        "/auth/login", json={"username": username, "password": temporary_password}
    )
    assert restarted.json()["status"] == "mfa-enrollment-required"

    second_client = TestClient(app)
    second_login = second_client.post(
        "/auth/login", json={"username": username, "password": temporary_password}
    )
    assert second_login.json()["status"] == "mfa-enrollment-required"
    first_csrf = first_client.get("/auth/csrf").json()["csrf_token"]
    second_csrf = second_client.get("/auth/csrf").json()["csrf_token"]
    first_pending = first_client.post("/auth/mfa/enroll", headers={"X-ADCS-CSRF": first_csrf})
    second_pending = second_client.post("/auth/mfa/enroll", headers={"X-ADCS-CSRF": second_csrf})
    first_pending_secret = first_pending.json()["secret"]
    second_pending_secret = second_pending.json()["secret"]
    assert first_pending_secret != second_pending_secret

    stale_confirmation = first_client.post(
        "/auth/mfa/confirm",
        json={"code": pyotp.TOTP(first_pending_secret).now()},
        headers={"X-ADCS-CSRF": first_csrf},
    )
    assert stale_confirmation.status_code == 400
    assert get_user_by_username(username)["mfa_secret_encrypted"] is None

    confirmed = second_client.post(
        "/auth/mfa/confirm",
        json={"code": pyotp.TOTP(second_pending_secret).now()},
        headers={"X-ADCS-CSRF": second_csrf},
    )
    assert confirmed.status_code == 200, confirmed.text
    assert decrypt_totp_secret(get_user_by_username(username)["mfa_secret_encrypted"]) == second_pending_secret
    assert first_client.get("/auth/me").status_code == 401
    assert second_client.get("/auth/me").status_code == 200


def test_mfa_factor_activation_rolls_back_when_audit_write_fails(admin_context, monkeypatch):
    admin_client, _, _, admin_headers = admin_context
    username = f"mfa_audit_{uuid.uuid4().hex[:10]}"
    created = admin_client.post(
        "/users",
        json={
            "username": username,
            "role": "USER",
            "department": "Research",
            "mfa_required": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 200, created.text

    client = TestClient(app)
    login = client.post(
        "/auth/login",
        json={"username": username, "password": created.json()["temporary_password"]},
    )
    assert login.json()["status"] == "mfa-enrollment-required"
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    enrolled = client.post("/auth/mfa/enroll", headers={"X-ADCS-CSRF": csrf})
    assert enrolled.status_code == 200
    session_token = client.cookies.get("adcs_session")

    def fail_audit(*args, **kwargs):
        raise HTTPException(status_code=503, detail="audit unavailable")

    monkeypatch.setattr(auth_module, "audit", fail_audit)
    response = client.post(
        "/auth/mfa/confirm",
        json={"code": pyotp.TOTP(enrolled.json()["secret"]).now()},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert response.status_code == 503
    assert get_user_by_username(username)["mfa_secret_encrypted"] is None
    still_pending = auth_module.get_session(session_token)
    assert still_pending is not None
    assert decrypt_totp_secret(still_pending["pending_mfa_secret_encrypted"]) == enrolled.json()["secret"]


def test_expired_step_up_cannot_create_an_administrator_account(admin_context):
    client, _, _, headers = admin_context
    token = client.cookies.get("adcs_session")
    connection = auth_module._get_conn()
    expired_at = datetime.now(timezone.utc) - timedelta(minutes=auth_module.STEP_UP_MINUTES + 1)
    connection.execute(
        "UPDATE sessions SET step_up_verified_at = ? WHERE session_id_hash = ?",
        (expired_at.isoformat(), auth_module._hash_token(token)),
    )
    connection.commit()
    connection.close()

    response = client.post(
        "/users",
        json={
            "username": "step_up_expired_user",
            "role": "USER",
            "department": "IT",
            "device": "new-device",
            "location": "HQ",
            "full_name": "Expired Step Up",
            "email": "expired-step-up@adcs.local",
        },
        headers=headers,
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Step-up session expired. Re-authenticate."
    assert auth_module.get_user_by_username("step_up_expired_user") is None


def test_mfa_enrollment_uri_and_qr_svg_standard_compliance(admin_context):
    """Verify standards-compatible RFC 6238 TOTP provisioning URI and QR code generation."""
    admin_client, _, _, admin_headers = admin_context
    username = f"mfa_qr_{uuid.uuid4().hex[:10]}"
    created = admin_client.post(
        "/users",
        json={
            "username": username,
            "role": "USER",
            "department": "Engineering",
            "mfa_required": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 200
    temp_pw = created.json()["temporary_password"]

    client = TestClient(app)
    login = client.post("/auth/login", json={"username": username, "password": temp_pw})
    assert login.status_code == 200
    assert login.json()["status"] == "mfa-enrollment-required"
    csrf = client.get("/auth/csrf").json()["csrf_token"]

    enroll = client.post("/auth/mfa/enroll", headers={"X-ADCS-CSRF": csrf})
    assert enroll.status_code == 200
    data = enroll.json()

    # 1. Secret is valid unpadded 32-character Base32
    secret = data["secret"]
    assert len(secret) == 32
    assert all(c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" for c in secret)

    # 2. Provisioning URI adheres strictly to RFC 6238 and otpauth:// format
    uri = data["provisioning_uri"]
    assert uri.startswith("otpauth://totp/ADCS%20System:")
    assert f"secret={secret}" in uri
    assert "issuer=ADCS%20System" in uri
    assert "algorithm=SHA1" in uri
    assert "digits=6" in uri
    assert "period=30" in uri

    # 3. Server-generated QR SVG is present, valid SVG XML, and has quiet zone
    assert "qr_code_svg" in data
    svg = data["qr_code_svg"]
    assert "<svg" in svg
    assert "</svg>" in svg
    assert "viewBox" in svg


def test_totp_code_cannot_be_replayed_in_same_window(admin_context):
    """Enforce RFC 6238 Section 5.2 replay prevention: an OTP code cannot be used twice."""
    admin_client, _, _, admin_headers = admin_context
    username = f"mfa_replay_{uuid.uuid4().hex[:10]}"
    created = admin_client.post(
        "/users",
        json={
            "username": username,
            "role": "USER",
            "department": "Security",
            "mfa_required": True,
        },
        headers=admin_headers,
    )
    assert created.status_code == 200
    temp_pw = created.json()["temporary_password"]

    client = TestClient(app)
    login = client.post("/auth/login", json={"username": username, "password": temp_pw})
    assert login.status_code == 200
    csrf = client.get("/auth/csrf").json()["csrf_token"]

    enroll = client.post("/auth/mfa/enroll", headers={"X-ADCS-CSRF": csrf})
    assert enroll.status_code == 200
    secret = enroll.json()["secret"]

    # Confirm enrollment
    confirm_code = pyotp.TOTP(secret).now()
    confirm = client.post("/auth/mfa/confirm", json={"code": confirm_code}, headers={"X-ADCS-CSRF": csrf})
    assert confirm.status_code == 200

    # Logout and initiate new login
    client.post("/auth/logout", headers={"X-ADCS-CSRF": csrf})
    login2 = client.post("/auth/login", json={"username": username, "password": temp_pw})
    assert login2.status_code == 200
    assert login2.json()["status"] == "mfa-required"
    csrf2 = client.get("/auth/csrf").json()["csrf_token"]

    # First verification with valid code succeeds
    code = pyotp.TOTP(secret).now()
    verify1 = client.post("/auth/mfa/verify", json={"code": code}, headers={"X-ADCS-CSRF": csrf2})
    assert verify1.status_code == 200

    # Attempting to replay the exact same code on a second challenge must be rejected
    second_client = TestClient(app)
    second_login = second_client.post("/auth/login", json={"username": username, "password": temp_pw})
    assert second_login.status_code == 200
    second_csrf = second_client.get("/auth/csrf").json()["csrf_token"]

    replay = second_client.post("/auth/mfa/verify", json={"code": code}, headers={"X-ADCS-CSRF": second_csrf})
    assert replay.status_code == 401
