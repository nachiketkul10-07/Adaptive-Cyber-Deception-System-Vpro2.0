from fastapi.testclient import TestClient
from fastapi import HTTPException
from datetime import datetime, timedelta
from adcs.api.main import app
from adcs.api import main as api_main
from adcs.models.access_event import AccessEvent
from pathlib import Path
import sqlite3
import os
import pytest


def test_admin_read_endpoints_require_authenticated_admin(admin_context):
    client, _, _, _ = admin_context
    for path, key in [
        ("/access-events", "events"),
        ("/stats", "users"),
        ("/traces", "traces"),
        ("/settings", "settings"),
        ("/audit-log", "audit_log"),
    ]:
        response = client.get(path)
        assert response.status_code == 200, (path, response.text)
        assert key in response.json()
        if path == "/audit-log":
            assert response.json()["integrity"]["status"] == "VALID"
            assert response.json()["integrity"]["anchor"] == "NATIVE"


def test_api_success_and_denial_responses_disable_caching_and_set_security_headers(user_context):
    client, _, _ = user_context
    responses = [client.get("/health"), client.get("/files")]
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    responses.append(
        client.post(
            "/files/access",
            json={"filename": "not-registered.txt"},
            headers={"X-ADCS-CSRF": csrf},
        )
    )

    assert responses[0].status_code == 200
    assert responses[1].status_code == 200
    assert responses[2].status_code == 404
    for response in responses:
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"


@pytest.mark.parametrize(
    ("target", "column", "value"),
    [
        ("user", "resource_scope", ""),
        ("user", "resource_scope", None),
        ("resource", "access_scope", ""),
        ("resource", "access_scope", None),
        ("resource", "status", ""),
        ("resource", "status", None),
    ],
)
def test_missing_or_empty_persisted_scope_or_status_fails_closed_on_access(user_context, target, column, value):
    client, username, _ = user_context
    filename = f"empty-policy-{username}.txt"
    source_path = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    source_path.write_text("Restricted synthetic content.\n", encoding="utf-8")
    resource_id = api_main.system_database.add_file(
        filename, "IT", 0.2, "TXT", access_scope=f"USER:{username}"
    )

    with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
        if target == "user":
            connection.execute("UPDATE users SET resource_scope = ? WHERE username = ?", (value, username))
        elif column == "access_scope":
            connection.execute("UPDATE protected_files SET access_scope = ? WHERE id = ?", (value, resource_id))
        else:
            connection.execute("UPDATE protected_files SET status = ? WHERE id = ?", (value, resource_id))

    assert filename not in {item["filename"] for item in client.get("/files").json()["files"]}
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/files/access",
        json={"filename": filename},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert response.status_code == 404
    assert not any(
        event["filename"] == filename
        for event in api_main.behavior_database.get_user_events(username)
    )


@pytest.mark.parametrize("invalid_metadata", ["empty_department", "empty_role"])
def test_department_and_role_scopes_require_non_empty_identity_metadata(user_context, invalid_metadata):
    client, username, _ = user_context
    filename = f"identity-scope-{username}.txt"
    source_path = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    source_path.write_text("Restricted synthetic content.\n", encoding="utf-8")
    resource_id = api_main.system_database.add_file(filename, "IT", 0.2, "TXT", access_scope="ALL")
    csrf = client.get("/auth/csrf").json()["csrf_token"]

    with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
        if invalid_metadata == "empty_department":
            connection.execute("UPDATE users SET department = '', resource_scope = 'DEPARTMENT' WHERE username = ?", (username,))
            connection.execute("UPDATE protected_files SET owner_department = '' WHERE id = ?", (resource_id,))
        else:
            connection.execute("UPDATE users SET role = '', resource_scope = 'ROLE:' WHERE username = ?", (username,))

    listing = client.get("/files")
    if invalid_metadata == "empty_role":
        # Unknown roles are rejected before reaching resource-scope evaluation.
        assert listing.status_code == 403
    else:
        assert listing.status_code == 200
        assert filename not in {item["filename"] for item in listing.json()["files"]}
    response = client.post(
        "/files/access",
        json={"filename": filename},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert response.status_code in ({401, 403} if invalid_metadata == "empty_role" else {404})
    assert not any(
        event["filename"] == filename
        for event in api_main.behavior_database.get_user_events(username)
    )


def test_admin_cannot_persist_empty_access_scopes_or_invalid_resource_status(admin_context, user_context):
    admin, _, _, headers = admin_context
    _, username, _ = user_context
    for invalid_scope in ("  ", None):
        user_create = admin.post(
            "/users",
            json={"username": f"empty-scope-{username}", "role": "USER", "department": "IT", "resource_scope": invalid_scope},
            headers=headers,
        )
        assert user_create.status_code == 422

    user = next(row for row in admin.get("/users").json()["users"] if row["username"] == username)
    for invalid_role in ("", None, "ROOT"):
        role_update = admin.patch(
            f"/users/{user['id']}", json={"role": invalid_role}, headers=headers
        )
        assert role_update.status_code == 422
    for invalid_scope in ("  ", None):
        user_update = admin.patch(
            f"/users/{user['id']}", json={"resource_scope": invalid_scope}, headers=headers
        )
        assert user_update.status_code == 422

    filename = f"scope-validation-{username}.txt"
    (Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename).write_text("Safe sample.\n", encoding="utf-8")
    for invalid_scope in ("  ", None):
        file_create = admin.post(
            "/files",
            json={
                "filename": filename,
                "owner_department": "IT",
                "sensitivity": 0.2,
                "file_type": "TXT",
                "access_scope": invalid_scope,
            },
            headers=headers,
        )
        assert file_create.status_code == 422

    resource_id = api_main.system_database.add_file(filename, "IT", 0.2, "TXT")
    for invalid_scope in ("", None):
        file_update = admin.patch(
            f"/files/{resource_id}",
            json={"access_scope": invalid_scope},
            headers=headers,
        )
        assert file_update.status_code == 422
    for invalid_status in ("", None, "UNKNOWN"):
        status_update = admin.patch(
            f"/files/{resource_id}",
            json={"status": invalid_status},
            headers=headers,
        )
        assert status_update.status_code == 422


def test_admin_uploads_and_registers_protected_file(admin_context):
    client, _, _, headers = admin_context
    response = client.post(
        "/files/upload",
        data={
            "owner_department": "Finance",
            "sensitivity": "0.7",
            "access_scope": "ALL",
        },
        files={"file": ("uploaded-report.txt", b"Synthetic report.\n", "text/plain")},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["filename"] == "uploaded-report.txt"
    assert response.json()["resource_id"].startswith("ADCS-F-")
    assert (Path(os.environ["ADCS_ORIGINALS_PATH"]) / "uploaded-report.txt").read_bytes() == b"Synthetic report.\n"
    registered = api_main.system_database.get_file_by_filename("uploaded-report.txt")
    assert registered["owner_department"] == "Finance"
    assert registered["file_type"] == "TXT"
    assert registered["sensitivity"] == 0.7


def test_user_can_request_file_uploaded_by_admin(admin_context, user_context):
    admin, _, _, admin_headers = admin_context
    user, _, _ = user_context
    uploaded = admin.post(
        "/files/upload",
        data={"owner_department": "IT", "sensitivity": "0.2", "access_scope": "ALL"},
        files={"file": ("shared-demo.txt", b"Safe shared sample.\n", "text/plain")},
        headers=admin_headers,
    )
    assert uploaded.status_code == 200, uploaded.text
    assert "shared-demo.txt" in {item["filename"] for item in user.get("/files").json()["files"]}

    csrf = user.get("/auth/csrf").json()["csrf_token"]
    response = user.post(
        "/files/access",
        json={"filename": "shared-demo.txt"},
        headers={"X-ADCS-CSRF": csrf},
    )

    assert response.status_code == 200, response.text
    assert response.content


@pytest.mark.parametrize(
    ("filename", "expected_status"),
    [
        ("../outside.txt", 422),
        ("unsupported.exe", 422),
    ],
)
def test_upload_rejects_unsafe_filename_and_unsupported_type(admin_context, filename, expected_status):
    client, _, _, headers = admin_context
    response = client.post(
        "/files/upload",
        data={"owner_department": "IT", "sensitivity": "0.2", "access_scope": "ALL"},
        files={"file": (filename, b"synthetic content", "text/plain")},
        headers=headers,
    )

    assert response.status_code == expected_status
    assert api_main.system_database.get_file_by_filename(Path(filename).name) is None


def test_upload_enforces_size_limit_and_preserves_existing_file(admin_context, monkeypatch):
    client, _, _, headers = admin_context
    monkeypatch.setattr(api_main, "MAX_FILE_UPLOAD_BYTES", 4)
    oversized = client.post(
        "/files/upload",
        data={"owner_department": "IT", "sensitivity": "0.2", "access_scope": "ALL"},
        files={"file": ("oversized.txt", b"12345", "text/plain")},
        headers=headers,
    )
    assert oversized.status_code == 413
    assert not (Path(os.environ["ADCS_ORIGINALS_PATH"]) / "oversized.txt").exists()

    existing_path = Path(os.environ["ADCS_ORIGINALS_PATH"]) / "existing-upload.txt"
    existing_path.write_bytes(b"keep this file")
    duplicate = client.post(
        "/files/upload",
        data={"owner_department": "IT", "sensitivity": "0.2", "access_scope": "ALL"},
        files={"file": ("existing-upload.txt", b"data", "text/plain")},
        headers=headers,
    )
    assert duplicate.status_code == 409
    assert existing_path.read_bytes() == b"keep this file"


def test_upload_removes_file_if_resource_registration_fails(admin_context, monkeypatch):
    client, _, _, headers = admin_context

    def reject_registration(*args, **kwargs):
        raise sqlite3.IntegrityError("injected registration failure")

    monkeypatch.setattr(api_main.system_database, "add_file", reject_registration)
    response = client.post(
        "/files/upload",
        data={"owner_department": "IT", "sensitivity": "0.2", "access_scope": "ALL"},
        files={"file": ("unregistered.txt", b"synthetic content", "text/plain")},
        headers=headers,
    )

    assert response.status_code == 409
    assert not (Path(os.environ["ADCS_ORIGINALS_PATH"]) / "unregistered.txt").exists()


def test_file_upload_requires_admin_step_up(user_context):
    client, _, _ = user_context
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/files/upload",
        data={"owner_department": "IT", "sensitivity": "0.2", "access_scope": "ALL"},
        files={"file": ("unauthorized.txt", b"synthetic content", "text/plain")},
        headers={"X-ADCS-CSRF": csrf},
    )

    assert response.status_code == 403
    assert not (Path(os.environ["ADCS_ORIGINALS_PATH"]) / "unauthorized.txt").exists()


def test_user_management_lifecycle_uses_generated_temporary_credential(admin_context):
    client, _, _, headers = admin_context
    create = client.post(
        "/users",
        json={
            "username": "new_created_user",
            "role": "USER",
            "department": "Engineering",
            "full_name": "New User",
            "email": "newuser@adcs.local",
            "must_change_password": True,
        },
        headers=headers,
    )
    assert create.status_code == 200, create.text
    result = create.json()
    assert result["user_id"].startswith("ADCS-U-")
    assert result["temporary_password"]

    user = next(u for u in client.get("/users").json()["users"] if u["username"] == "new_created_user")
    user_id = user["id"]
    user_client = TestClient(app)
    provisioned_login = user_client.post("/auth/login", json={"username": "new_created_user", "password": result["temporary_password"]})
    assert provisioned_login.status_code == 200
    assert user_client.get("/auth/me").json()["mustChangePassword"] is True
    assert user_client.get("/files").status_code == 403


    csrf = user_client.get("/auth/csrf").json()["csrf_token"]
    changed_password = "User-Changed-Password-51!"
    changed = user_client.post(
        "/auth/change-password",
        json={"current_password": result["temporary_password"], "new_password": changed_password},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert changed.status_code == 200, changed.text
    assert user_client.get("/auth/me").json()["mustChangePassword"] is False
    disabled = client.post(f"/users/{user_id}/disable", headers=headers)
    assert disabled.status_code == 200
    assert user_client.get("/auth/me").status_code == 401
    blocked = client.post("/auth/login", json={"username": "new_created_user", "password": result["temporary_password"]})
    assert blocked.status_code == 403

    enabled = client.post(f"/users/{user_id}/enable", headers=headers)
    assert enabled.status_code == 200
    pre_reset_client = TestClient(app)
    assert pre_reset_client.post(
        "/auth/login",
        json={"username": "new_created_user", "password": changed_password},
    ).status_code == 200
    reset = client.post(f"/users/{user_id}/reset-password", headers=headers)
    assert reset.status_code == 200
    assert pre_reset_client.get("/auth/me").status_code == 401
    assert reset.json()["temporary_password"]
    assert user_client.post("/auth/login", json={"username": "new_created_user", "password": changed_password}).status_code == 401
    reset_login = user_client.post(
        "/auth/login",
        json={"username": "new_created_user", "password": reset.json()["temporary_password"]},
    )
    assert reset_login.status_code == 200
    assert user_client.get("/auth/me").json()["mustChangePassword"] is True
    assert user_client.get("/files").status_code == 403
    mfa = client.post(f"/users/{user_id}/reset-mfa", headers=headers)
    assert mfa.status_code == 200
    assert user_client.get("/auth/me").status_code == 401
    reenrollment_login = user_client.post(
        "/auth/login",
        json={"username": "new_created_user", "password": reset.json()["temporary_password"]},
    )
    assert reenrollment_login.status_code == 200
    assert reenrollment_login.json()["status"] == "mfa-enrollment-required"
    assert user_client.get("/files").status_code == 403


def test_admin_user_edit_persists_scope_and_identity_and_revokes_old_session(admin_context):
    client, _, _, headers = admin_context
    created = client.post(
        "/users",
        json={
            "username": "editable_user",
            "role": "USER",
            "department": "Research",
            "full_name": "Before Edit",
            "email": "before@example.test",
            "sensitivity_ceiling": 1.0,
            "resource_scope": "ALL",
        },
        headers=headers,
    )
    assert created.status_code == 200, created.text
    user = next(row for row in client.get("/users").json()["users"] if row["username"] == "editable_user")
    user_client = TestClient(app)
    initial_login = user_client.post(
        "/auth/login",
        json={"username": "editable_user", "password": created.json()["temporary_password"]},
    )
    assert initial_login.status_code == 200
    csrf = user_client.get("/auth/csrf").json()["csrf_token"]
    permanent_password = "Changed-Password-91!"
    changed = user_client.post(
        "/auth/change-password",
        json={"current_password": created.json()["temporary_password"], "new_password": permanent_password},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert changed.status_code == 200
    assert user_client.get("/auth/me").status_code == 200

    updated = client.patch(
        f"/users/{user['id']}",
        json={
            "full_name": "After Edit",
            "email": "after@example.test",
            "role": "ANALYST",
            "department": "Security",
            "device": "managed-workstation",
            "location": "HQ-East",
            "sensitivity_ceiling": 0.35,
            "resource_scope": "DEPARTMENT",
            "must_change_password": True,
        },
        headers=headers,
    )
    assert updated.status_code == 200, updated.text
    assert user_client.get("/auth/me").status_code == 401

    persisted = next(row for row in client.get("/users").json()["users"] if row["id"] == user["id"])
    assert persisted["user_id"] == user["user_id"]
    assert persisted["username"] == "editable_user"
    assert persisted["full_name"] == "After Edit"
    assert persisted["email"] == "after@example.test"
    assert persisted["role"] == "ANALYST"
    assert persisted["department"] == "Security"
    assert persisted["device"] == "managed-workstation"
    assert persisted["location"] == "HQ-East"
    assert persisted["sensitivity_ceiling"] == 0.35
    assert persisted["resource_scope"] == "DEPARTMENT"
    assert persisted["must_change_password"] is True

    audit_entries = client.get("/audit-log").json()["audit_log"]
    assert any(row["action"] == "USER_UPDATED" and row["target"] == "editable_user" for row in audit_entries)

    relogin = user_client.post("/auth/login", json={"username": "editable_user", "password": permanent_password})
    assert relogin.status_code == 200
    assert user_client.get("/auth/me").json()["role"] == "ANALYST"


def test_user_creation_rolls_back_if_audit_write_fails(admin_context, monkeypatch):
    client, admin_username, _, headers = admin_context

    def fail_user_audit(*args, **kwargs):
        if kwargs.get("action") == "USER_CREATED":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_user_audit)
    response = client.post(
        "/users",
        json={"username": "rollback_user", "role": "USER", "department": "Engineering"},
        headers=headers,
    )

    assert response.status_code == 503
    assert not any(user["username"] == "rollback_user" for user in api_main.system_database.get_users())
    assert not any(
        row["actor"] == admin_username and row["action"] == "USER_CREATED"
        for row in api_main.system_database.get_audit_logs()["audit_log"]
    )


def test_user_disable_rolls_back_if_audit_write_fails(admin_context, user_context, monkeypatch):
    client, admin_username, _, headers = admin_context
    user_client, username, _ = user_context
    user = next(item for item in api_main.system_database.get_users() if item["username"] == username)

    def fail_disable_audit(*args, **kwargs):
        if kwargs.get("action") == "USER_DISABLED":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_disable_audit)
    response = client.post(f"/users/{user['id']}/disable", headers=headers)

    assert response.status_code == 503
    reloaded = api_main.system_database.get_user_by_id(user["id"])
    assert reloaded["account_status"] == "ACTIVE"
    assert user_client.get("/auth/me").status_code == 200
    assert not any(
        row["actor"] == admin_username and row["action"] == "USER_DISABLED"
        for row in api_main.system_database.get_audit_logs()["audit_log"]
    )


def test_password_reset_rolls_back_all_security_fields_if_audit_write_fails(
    admin_context, user_context, monkeypatch
):
    admin, admin_username, _, headers = admin_context
    user_client, username, _ = user_context
    target = next(user for user in api_main.system_database.get_users() if user["username"] == username)

    def read_security_state():
        with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
            return connection.execute(
                "SELECT password_hash, temporary_password_expires_at, must_change_password "
                "FROM users WHERE id = ?",
                (target["id"],),
            ).fetchone()

    before = read_security_state()
    assert user_client.get("/auth/me").status_code == 200

    def fail_password_audit(*args, **kwargs):
        if kwargs.get("action") == "PASSWORD_RESET":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_password_audit)
    response = admin.post(f"/users/{target['id']}/reset-password", headers=headers)

    assert response.status_code == 503
    assert read_security_state() == before
    assert user_client.get("/auth/me").status_code == 200
    assert not any(
        row["actor"] == admin_username and row["action"] == "PASSWORD_RESET"
        and row["target"] == username
        for row in api_main.system_database.get_audit_logs()["audit_log"]
    )


def test_mfa_reset_rolls_back_factor_and_session_revocation_if_audit_fails(
    admin_context, user_context, monkeypatch
):
    admin, _, _, headers = admin_context
    user_client, username, _ = user_context
    target = next(user for user in api_main.system_database.get_users() if user["username"] == username)

    def read_security_state():
        with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
            user_state = connection.execute(
                "SELECT mfa_secret_encrypted, mfa_enabled FROM users WHERE id = ?",
                (target["id"],),
            ).fetchone()
            sessions = connection.execute(
                "SELECT session_id_hash FROM sessions WHERE username = ? ORDER BY session_id_hash",
                (username,),
            ).fetchall()
            return user_state, sessions

    before = read_security_state()

    def fail_mfa_audit(*args, **kwargs):
        if kwargs.get("action") == "MFA_RESET":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_mfa_audit)
    response = admin.post(f"/users/{target['id']}/reset-mfa", headers=headers)

    assert response.status_code == 503
    assert read_security_state() == before
    assert user_client.get("/auth/me").status_code == 200


def test_missing_account_status_is_displayed_as_disabled_and_authentication_denies_it(admin_context, user_context):
    admin, _, _, _ = admin_context
    user_client, username, _ = user_context
    user = next(item for item in api_main.system_database.get_users() if item["username"] == username)

    with sqlite3.connect(os.environ["ADCS_DB_PATH"]) as connection:
        connection.execute("UPDATE users SET account_status = NULL WHERE username = ?", (username,))

    assert user_client.get("/auth/me").status_code == 403
    listed = next(item for item in admin.get("/users").json()["users"] if item["username"] == username)
    detail = admin.get(f"/users/{user['id']}").json()["user"]
    assert listed["account_status"] == "DISABLED"
    assert detail["account_status"] == "DISABLED"


def test_file_policy_update_rolls_back_if_audit_write_fails(admin_context, analyst_file_context, monkeypatch):
    client, admin_username, _, headers = admin_context
    _, _, filename, _, _ = analyst_file_context
    resource = api_main.system_database.get_file_by_filename(filename)
    original_sensitivity = resource["sensitivity"]

    def fail_file_audit(*args, **kwargs):
        if kwargs.get("action") == "FILE_UPDATED":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_file_audit)
    response = client.patch(
        f"/files/{resource['id']}",
        json={"sensitivity": 0.99},
        headers=headers,
    )

    assert response.status_code == 503
    assert api_main.system_database.get_file_by_id(resource["id"])["sensitivity"] == original_sensitivity
    assert not any(
        row["actor"] == admin_username and row["action"] == "FILE_UPDATED"
        for row in api_main.system_database.get_audit_logs()["audit_log"]
    )


def test_role_change_revokes_old_sessions_and_applies_on_next_login(admin_context, user_context):
    admin, _, _, admin_headers = admin_context
    user, username, password = user_context
    second_session = TestClient(app)
    second_login = second_session.post("/auth/login", json={"username": username, "password": password})
    assert second_login.status_code == 200
    assert second_login.json()["status"] == "authenticated"

    record = next(item for item in api_main.system_database.get_users() if item["username"] == username)
    changed = admin.patch(
        f"/users/{record['id']}",
        json={"role": "ANALYST"},
        headers=admin_headers,
    )
    assert changed.status_code == 200, changed.text
    assert user.get("/auth/me").status_code == 401
    assert second_session.get("/auth/me").status_code == 401

    fresh = TestClient(app)
    login = fresh.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "ANALYST"
    assert fresh.get("/stats").status_code == 200
    assert fresh.get("/settings").status_code == 403


def test_settings_persist_and_only_supported_thresholds_are_accepted(admin_context):
    client, _, _, headers = admin_context
    patch = client.patch(
        "/settings",
        json={"settings": {
            "risk_threshold_moderate": {"value": 0.35, "category": "risk"},
            "risk_threshold_high": {"value": 0.75, "category": "risk"},
            "suspicious_anomaly_threshold": {"value": 0.93, "category": "behavior"},
            "high_anomaly_threshold": {"value": 0.98, "category": "behavior"},
        }},
        headers=headers,
    )
    assert patch.status_code == 200, patch.text
    persisted = client.get("/settings").json()["settings"]
    assert set(persisted) == {
        "risk_threshold_moderate", "risk_threshold_high",
        "suspicious_anomaly_threshold", "high_anomaly_threshold",
    }
    assert float(persisted["risk_threshold_moderate"]["value"]) == 0.35
    assert float(persisted["risk_threshold_high"]["value"]) == 0.75
    assert float(persisted["suspicious_anomaly_threshold"]["value"]) == 0.93
    assert float(persisted["high_anomaly_threshold"]["value"]) == 0.98
    policy_audit = next(
        row for row in api_main.system_database.get_audit_logs()["audit_log"]
        if row["actor"] == admin_context[1] and row["action"] == "SETTINGS_UPDATED"
    )
    assert "suspicious_anomaly_threshold=0.930000" in policy_audit["detail"]
    assert "high_anomaly_threshold=0.980000" in policy_audit["detail"]

    invalid = client.patch(
        "/settings",
        json={"settings": {
            "suspicious_anomaly_threshold": {"value": 0.99, "category": "behavior"},
            "high_anomaly_threshold": {"value": 0.98, "category": "behavior"},
        }},
        headers=headers,
    )
    assert invalid.status_code == 422

    unsupported = client.patch(
        "/settings",
        json={"settings": {"made_up_switch": {"value": True}}},
        headers=headers,
    )
    assert unsupported.status_code == 400


def test_settings_change_rolls_back_if_audit_write_fails(admin_context, monkeypatch):
    client, _, _, headers = admin_context
    before = client.get("/settings").json()["settings"]

    def fail_settings_audit(*args, **kwargs):
        action = kwargs.get("action")
        if action is None and len(args) > 1:
            action = args[1]
        if action == "SETTINGS_UPDATED":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_settings_audit)
    response = client.patch(
        "/settings",
        json={"settings": {
            "risk_threshold_moderate": {"value": 0.30, "category": "risk"},
            "risk_threshold_high": {"value": 0.65, "category": "risk"},
        }},
        headers=headers,
    )

    assert response.status_code == 503
    assert client.get("/settings").json()["settings"] == before
    assert not any(
        row["actor"] == admin_context[1] and row["action"] == "SETTINGS_UPDATED"
        for row in api_main.system_database.get_audit_logs()["audit_log"]
    )


def test_persisted_threshold_change_affects_subsequent_real_file_decision(admin_context, user_context):
    admin, _, _, admin_headers = admin_context
    user, username, _ = user_context
    baseline_settings = admin.patch(
        "/settings",
        json={"settings": {
            "risk_threshold_moderate": {"value": 0.55, "category": "risk"},
            "risk_threshold_high": {"value": 0.75, "category": "risk"},
        }},
        headers=admin_headers,
    )
    assert baseline_settings.status_code == 200
    filename = f"threshold-{username}.txt"
    source = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    source.write_text("Account: 12345678\n", encoding="utf-8")
    api_main.system_database.add_file(filename, "IT", 0.79, "TXT", access_scope=f"USER:{username}")

    now = datetime.now()
    for minutes in (5, 10, 15):
        api_main.behavior_database.save_event(
            AccessEvent(
                username=username,
                device="previous-device",
                filename=filename,
                timestamp=now - timedelta(minutes=minutes),
                risk_score=0.0,
                risk_level="LOW",
            )
        )

    csrf = user.get("/auth/csrf").json()["csrf_token"]
    user_headers = {"X-ADCS-CSRF": csrf}
    before = user.post("/files/access", json={"filename": filename}, headers=user_headers)
    assert before.status_code == 200, before.text
    before_event = max(
        (event for event in admin.get("/access-events").json()["events"] if event["filename"] == filename and event["username"] == username),
        key=lambda event: event["timestamp"],
    )
    assert before_event["response_mode"] == "ORIGINAL"

    changed = admin.patch(
        "/settings",
        json={"settings": {
            "risk_threshold_moderate": {"value": 0.35, "category": "risk"},
            "risk_threshold_high": {"value": 0.75, "category": "risk"},
        }},
        headers=admin_headers,
    )
    assert changed.status_code == 200, changed.text

    after = user.post("/files/access", json={"filename": filename}, headers=user_headers)
    assert after.status_code == 200, after.text
    after_event = max(
        (event for event in admin.get("/access-events").json()["events"] if event["filename"] == filename and event["username"] == username),
        key=lambda event: event["timestamp"],
    )
    assert 0.35 <= after_event["effective_risk"] < 0.55
    assert after_event["response_mode"] in {"MODIFIED", "DECOY"}


def test_persisted_anomaly_cutoff_changes_real_api_decision_and_is_snapshotted(admin_context, user_context, monkeypatch):
    admin, _, _, admin_headers = admin_context
    user, username, _ = user_context
    filename = f"anomaly-threshold-{username}.txt"
    source = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    source.write_text("Harmless prototype record.\n", encoding="utf-8")
    api_main.system_database.add_file(filename, "IT", 0.95, "TXT", access_scope=f"USER:{username}")

    features = {
        "time_deviation": 0.0,
        "device_consistency": 0.0,
        "access_frequency": 0.0,
        "post_deception_retry": 0.0,
        "file_sensitivity": 0.95,
        "location_consistency": 0.0,
        "anomaly_score": 0.6,
        "feature_availability": {
            "time_deviation": True,
            "device_consistency": True,
            "location_consistency": False,
            "anomaly_score": True,
            "post_deception_retry": True,
        },
        "model_provenance": {"status": "TRAINED", "model_version": "test-baseline"},
        "timezone_name": "UTC",
        "local_hour": 12.0,
        "history_count": 1,
        "first_access_to_resource": False,
    }
    monkeypatch.setattr(api_main.feature_engine, "calculate_features", lambda *args, **kwargs: features)
    csrf = user.get("/auth/csrf").json()["csrf_token"]
    user_headers = {"X-ADCS-CSRF": csrf}

    before = user.post("/files/access", json={"filename": filename}, headers=user_headers)
    assert before.status_code == 200, before.text
    # Correlate against the persisted event using the authenticated admin view.
    first_event = max(
        (event for event in admin.get("/access-events").json()["events"] if event["filename"] == filename and event["username"] == username),
        key=lambda event: event["timestamp"],
    )
    assert first_event["response_mode"] == "ORIGINAL"
    assert first_event["feature_snapshot"]["policy_thresholds"]["suspicious_anomaly_threshold"] == 0.95

    changed = admin.patch(
        "/settings",
        json={"settings": {
            "suspicious_anomaly_threshold": {"value": 0.5, "category": "behavior"},
            "high_anomaly_threshold": {"value": 0.8, "category": "behavior"},
        }},
        headers=admin_headers,
    )
    assert changed.status_code == 200, changed.text

    after = user.post("/files/access", json={"filename": filename}, headers=user_headers)
    assert after.status_code == 200, after.text
    latest_event = max(
        (event for event in admin.get("/access-events").json()["events"] if event["filename"] == filename and event["username"] == username),
        key=lambda event: event["timestamp"],
    )
    assert latest_event["response_mode"] == "MODIFIED"
    assert latest_event["policy_name"] == "SENSITIVE_SUSPICIOUS_CONTEXT"
    assert latest_event["feature_snapshot"]["policy_thresholds"]["suspicious_anomaly_threshold"] == 0.5


def test_corrupt_persisted_policy_fails_closed_before_event_or_content(analyst_file_context, monkeypatch):
    client, username, filename, source_content, headers = analyst_file_context
    events_before = api_main.behavior_database.get_user_events(username)
    trust_before = api_main.trust_engine.get_trust(username)
    monkeypatch.setattr(
        api_main.system_database,
        "get_settings",
        lambda: {
            "risk_threshold_moderate": {"value": "0.40"},
            "risk_threshold_high": {"value": "0.70"},
            "suspicious_anomaly_threshold": {"value": "corrupt"},
            "high_anomaly_threshold": {"value": "0.99"},
        },
    )

    response = client.post("/files/access", json={"filename": filename}, headers=headers)

    assert response.status_code == 503
    assert response.content != source_content
    assert api_main.behavior_database.get_user_events(username) == events_before
    assert api_main.trust_engine.get_trust(username) == trust_before


def test_medium_risk_randomized_policy_controls_real_api_response(analyst_file_context, monkeypatch):
    client, username, filename, _, headers = analyst_file_context
    features = {
        "time_deviation": 0.0,
        "device_consistency": 0.0,
        "access_frequency": 0.0,
        "post_deception_retry": 0.0,
        "file_sensitivity": 0.2,
        "location_consistency": 0.0,
        "anomaly_score": 0.2,
        "feature_availability": {
            "time_deviation": True,
            "device_consistency": True,
            "location_consistency": False,
            "anomaly_score": True,
            "post_deception_retry": True,
        },
        "model_provenance": {"status": "TRAINED", "model_version": "random-policy-test"},
        "timezone_name": "UTC",
        "local_hour": 12.0,
        "history_count": 1,
        "first_access_to_resource": False,
    }
    monkeypatch.setattr(api_main.feature_engine, "calculate_features", lambda *args, **kwargs: features)
    monkeypatch.setattr(api_main.risk_engine, "calculate_risk", lambda _: 0.55)
    monkeypatch.setattr(api_main.trust_engine, "apply_trust", lambda risk, trust: risk)
    monkeypatch.setattr(api_main.system_database, "set_user_sandboxed", lambda *_args, **_kwargs: None)
    api_main.policy_engine.random_draw = lambda: 0.05

    decoy = client.post("/files/access", json={"filename": filename}, headers=headers)

    assert decoy.status_code == 200, decoy.text
    assert decoy.headers["x-adcs-response-mode"] == "DECOY"
    assert decoy.headers["x-adcs-policy"] == "PROBABILISTIC_MEDIUM_RISK_DECOY"
    api_main.policy_engine.random_draw = lambda: 0.5

    modified = client.post("/files/access", json={"filename": filename}, headers=headers)

    assert modified.status_code == 200, modified.text
    assert modified.headers["x-adcs-response-mode"] == "MODIFIED"
    assert modified.headers["x-adcs-policy"] == "PROBABILISTIC_MEDIUM_RISK_MODIFIED"
    events = api_main.behavior_database.get_user_events(username)
    assert [event.response_mode for event in events[-2:]] == ["DECOY", "MODIFIED"]

