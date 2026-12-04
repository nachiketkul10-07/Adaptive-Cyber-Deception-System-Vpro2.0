import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from adcs.api import auth, main as api_main
from adcs.api.main import app, system_database, trust_engine
from adcs.deception.sandbox_manager import SandboxManager


def _create_logged_in_user():
    username = f"sandbox_user_{uuid.uuid4().hex[:8]}"
    password = "Test-Only-Password-42!"
    auth.create_user_with_credentials(
        username=username,
        role="USER",
        department="Finance",
        device="corp-laptop",
        location="Corporate HQ",
        password_plain=password,
    )
    user_id = auth.get_user_by_username(username)["id"]
    client = TestClient(app)
    login = client.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    assert login.json()["status"] == "authenticated"
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    return client, user_id, username, password, {"X-ADCS-CSRF": csrf}


def test_sandbox_manager_generates_realistic_trap_payloads(tmp_path):
    mgr = SandboxManager(tmp_path)
    assert mgr.is_trap_lure("aws_prod_root_credentials.txt") is True
    assert mgr.is_trap_lure("normal_file.txt") is False

    path, trace_id = mgr.generate_trap_payload("aws_prod_root_credentials.txt", "attacker_1")
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert trace_id in content
    assert "AWS_ACCESS_KEY_ID=" in content


def test_sandbox_trap_auto_block_and_admin_unblock_lifecycle(admin_context):
    admin_client, admin_username, _, admin_headers = admin_context

    # Ensure a protected original file exists in the isolated test workspace
    originals_dir = Path(os.environ["ADCS_ORIGINALS_PATH"])
    filename = f"salary_ledger_{uuid.uuid4().hex[:6]}.txt"
    (originals_dir / filename).write_text("Employee: Jane Doe\nSalary: $120,000\n", encoding="utf-8")
    system_database.add_file(
        filename=filename,
        owner_department="Finance",
        sensitivity=0.95,
        file_type="txt",
        access_scope="ALL",
    )

    user_client, user_id, username, password, user_headers = _create_logged_in_user()

    # 1. Force low trust & strict thresholds so the next high-sensitivity request triggers DECOY + Sandbox entry
    from datetime import datetime
    system_database.update_settings({
        "risk_threshold_moderate": {"value": 0.20, "category": "risk"},
        "risk_threshold_high": {"value": 0.35, "category": "risk"},
    })
    trust_engine.trust_database.save_trust(username, 0.05, 0.95, datetime.now().astimezone().isoformat())

    resp1 = user_client.post(
        "/files/access",
        json={"filename": filename, "username": username, "device": "corp-laptop"},
        headers=user_headers,
    )
    assert resp1.status_code == 200
    assert b"120,000" not in resp1.content

    # User should now be in SANDBOXED containment state
    status_resp = user_client.get("/sandbox/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["containment_state"] == "SANDBOXED"

    # 2. Sandboxed users keep the same authorized file list; trap lures are not listed.
    files_resp = user_client.get("/files")
    assert files_resp.status_code == 200
    files_body = files_resp.json()
    visible_names = {f["filename"] for f in files_body["files"]}
    assert filename in visible_names
    assert "aws_prod_root_credentials.txt" not in visible_names

    # 3. Accessing a trap lure inside the controlled environment must immediately BLOCK the user
    trap_resp = user_client.post(
        "/files/access",
        json={"filename": "aws_prod_root_credentials.txt", "username": username, "device": "corp-laptop"},
        headers=user_headers,
    )
    assert trap_resp.status_code == 403
    assert "blocked" in trap_resp.json()["detail"].lower()

    # Session must be revoked and login must fail with 403 BLOCKED
    assert user_client.get("/sandbox/status").status_code == 401
    relogin = user_client.post("/auth/login", json={"username": username, "password": password})
    assert relogin.status_code == 403
    assert "blocked" in relogin.json()["detail"].lower()

    # Verify Admin/Analyst can inspect the monitored sandbox activity
    activity_resp = admin_client.get(f"/sandbox/activity?username={username}")
    assert activity_resp.status_code == 200
    events = activity_resp.json()["activity"]
    assert any(e["event_type"] == "SANDBOX_SUSPICIOUS_ACTIVITY" and e["suspicious"] for e in events)

    # 4. Admin unblocks the user for valid access
    unblock_resp = admin_client.post(
        f"/users/{user_id}/unblock",
        json={"reason": "Verified legitimate finance analyst access"},
        headers=admin_headers,
    )
    assert unblock_resp.status_code == 200
    assert unblock_resp.json()["username"] == username

    # User record is back to ACTIVE / NORMAL
    user_record = system_database.get_user_by_id(user_id)
    assert user_record["account_status"] == "ACTIVE"
    assert user_record["containment_state"] == "NORMAL"
    assert user_record["unblocked_by"] == admin_username

    # 5. User can log in again and access files normally
    login_again = user_client.post("/auth/login", json={"username": username, "password": password})
    assert login_again.status_code == 200
    assert login_again.json()["status"] == "authenticated"
    assert user_client.get("/sandbox/status").json()["containment_state"] == "NORMAL"


def test_admin_can_restore_active_sandboxed_user(admin_context):
    admin_client, _, _, admin_headers = admin_context
    user_client, user_id, username, _, _ = _create_logged_in_user()
    system_database.set_user_sandboxed(username)

    response = admin_client.post(
        f"/users/{user_id}/unblock",
        json={"reason": "Verified legitimate access"},
        headers=admin_headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["message"] == "User restored from sandbox successfully"
    restored = system_database.get_user_by_id(user_id)
    assert restored["account_status"] == "ACTIVE"
    assert restored["containment_state"] == "NORMAL"
    assert user_client.get("/sandbox/status").status_code == 401


def test_sandbox_serves_synthetic_content_until_high_risk_then_blocks(tmp_path, monkeypatch):
    originals_dir = Path(os.environ["ADCS_ORIGINALS_PATH"])
    filename = f"synthetic_record_{uuid.uuid4().hex[:6]}.txt"
    source_marker = "SOURCE-ONLY-DO-NOT-DISCLOSE"
    (originals_dir / filename).write_text(source_marker, encoding="utf-8")
    system_database.add_file(
        filename=filename,
        owner_department="Operations",
        sensitivity=0.2,
        file_type="txt",
        access_scope="ALL",
    )
    user_client, _, username, _, user_headers = _create_logged_in_user()

    calls = 0

    def policy_response(*_args, **_kwargs):
        nonlocal calls
        calls += 1
        return {
            "response_mode": "DECOY" if calls == 1 else "ORIGINAL",
            "policy": "TEST_INITIAL_DECOY" if calls == 1 else "TEST_NORMAL",
            "reason": "Exercise synthetic sandbox responses.",
        }

    monkeypatch.setattr(api_main.policy_engine, "evaluate", policy_response)
    monkeypatch.setattr(api_main.risk_engine, "calculate_risk", lambda _features: 0.1)

    initial = user_client.post(
        "/files/access",
        json={"filename": filename},
        headers=user_headers,
    )
    assert initial.status_code == 200
    assert source_marker.encode() not in initial.content
    assert user_client.get("/sandbox/status").json()["containment_state"] == "SANDBOXED"

    listed = user_client.get("/files")
    assert listed.status_code == 200
    assert filename in {item["filename"] for item in listed.json()["files"]}

    contained = user_client.post(
        "/files/access",
        json={"filename": filename},
        headers=user_headers,
    )
    assert contained.status_code == 200
    assert contained.content == initial.content
    assert source_marker.encode() not in contained.content
    assert user_client.get("/sandbox/status").json()["containment_state"] == "SANDBOXED"

    monkeypatch.setattr(api_main.risk_engine, "calculate_risk", lambda _features: 1.0)
    high_risk = user_client.post(
        "/files/access",
        json={"filename": filename},
        headers=user_headers,
    )
    assert high_risk.status_code == 403
    assert user_client.get("/sandbox/status").status_code == 401
