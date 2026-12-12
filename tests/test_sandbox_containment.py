import os
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from adcs.api import auth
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

    # 1. Force low trust & strict thresholds so requests qualify for DECOY.
    # The first 2 DECOY-qualifying requests stay NORMAL (MODIFIED observation window);
    # the 3rd triggers DECOY and moves the user to SANDBOXED.
    from datetime import datetime
    system_database.update_settings({
        "risk_threshold_moderate": {"value": 0.20, "category": "risk"},
        "risk_threshold_high": {"value": 0.35, "category": "risk"},
    })
    trust_engine.trust_database.save_trust(username, 0.05, 0.95, datetime.now().astimezone().isoformat())

    for attempt in (1, 2):
        obs_resp = user_client.post(
            "/files/access",
            json={"filename": filename, "username": username, "device": "corp-laptop"},
            headers=user_headers,
        )
        assert obs_resp.status_code == 200, f"attempt {attempt}: {obs_resp.text}"
        assert user_client.get("/sandbox/status").json()["containment_state"] == "NORMAL"
        assert system_database.get_decoy_observation_count(username) == attempt

    resp3 = user_client.post(
        "/files/access",
        json={"filename": filename, "username": username, "device": "corp-laptop"},
        headers=user_headers,
    )
    assert resp3.status_code == 200

    # User should now be in SANDBOXED containment state on the 3rd request
    status_resp = user_client.get("/sandbox/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["containment_state"] == "SANDBOXED"

    # 2. Listing /files while SANDBOXED must show controlled trap lures, not real files
    files_resp = user_client.get("/files")
    assert files_resp.status_code == 200
    files_body = files_resp.json()
    assert files_body["controlled_environment"] is True
    lure_names = {f["filename"] for f in files_body["files"]}
    assert "aws_prod_root_credentials.txt" in lure_names
    assert filename not in lure_names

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


def test_admin_can_upload_new_protected_file(admin_context):
    import base64

    admin_client, _, _, admin_headers = admin_context
    filename = f"uploaded_budget_{uuid.uuid4().hex[:6]}.txt"
    raw_content = b"Budget: $420,000\nEmail: cfo@company.internal\n"
    payload = {
        "filename": filename,
        "content_base64": base64.b64encode(raw_content).decode("ascii"),
        "owner_department": "Finance",
        "sensitivity": 0.90,
        "file_type": "txt",
        "access_scope": "ALL",
    }

    resp = admin_client.post("/files/upload", json=payload, headers=admin_headers)
    assert resp.status_code == 200
    body = resp.json()
    assert body["filename"] == filename
    assert body["bytes"] == len(raw_content)

    saved_path = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    assert saved_path.exists()
    assert saved_path.read_bytes() == raw_content
    assert system_database.get_file_by_filename(filename) is not None


def test_unblock_reason_safety_score_affects_future_risk(admin_context):
    admin_client, _, _, admin_headers = admin_context

    # Create a user and block them
    user_client, user_id, username, password, _ = _create_logged_in_user()

    system_database.block_user(username, reason="Test containment block")

    # Reject short/invalid unblock reasons
    bad_short = admin_client.post(
        f"/users/{user_id}/unblock",
        json={"category": "PROVISIONAL_SUPERVISED_ACCESS", "reason": "short"},
        headers=admin_headers,
    )
    assert bad_short.status_code == 422

    bad_cat = admin_client.post(
        f"/users/{user_id}/unblock",
        json={"category": "UNKNOWN_REASON", "reason": "Valid length explanation here"},
        headers=admin_headers,
    )
    assert bad_cat.status_code == 422

    # Unblock with PROVISIONAL_SUPERVISED_ACCESS (safety_score=0.35 -> 1.26x risk multiplier)
    ok_resp = admin_client.post(
        f"/users/{user_id}/unblock",
        json={
            "category": "PROVISIONAL_SUPERVISED_ACCESS",
            "reason": "Ticket INC-402: temporary supervised access approved by CISO",
        },
        headers=admin_headers,
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["category"] == "PROVISIONAL_SUPERVISED_ACCESS"
    assert abs(body["safety_score"] - 0.35) < 1e-6
    assert abs(body["restored_trust"] - 0.50) < 1e-6

    user_row = system_database.get_user_by_id(user_id)
    assert user_row["unblock_category"] == "PROVISIONAL_SUPERVISED_ACCESS"
    assert abs(user_row["unblock_safety_score"] - 0.35) < 1e-6
    assert abs(system_database.get_unblock_safety_score(username) - 0.35) < 1e-6

    # Log in as the unblocked user and verify subsequent access succeeds with elevated caution
    login_resp = user_client.post("/auth/login", json={"username": username, "password": password})
    assert login_resp.status_code == 200

    # Create a protected file and verify subsequent access succeeds with elevated caution
    originals_dir = Path(os.environ["ADCS_ORIGINALS_PATH"])
    target_file = f"unblock_check_{uuid.uuid4().hex[:6]}.txt"
    (originals_dir / target_file).write_text("Project Alpha: internal notes\n", encoding="utf-8")
    system_database.add_file(
        filename=target_file,
        owner_department="Finance",
        sensitivity=0.80,
        file_type="txt",
        access_scope="ALL",
    )
    user_csrf = {"X-ADCS-CSRF": user_client.get("/auth/csrf").json()["csrf_token"]}
    access_resp = user_client.post(
        "/files/access",
        json={"username": username, "filename": target_file, "device": "corp-laptop"},
        headers=user_csrf,
    )
    assert access_resp.status_code == 200


def test_live_simulation_endpoint_runs_all_and_single_scenarios(admin_context):
    admin_client, _, _, admin_headers = admin_context
    user_client, _, _, _, user_headers = _create_logged_in_user()

    # Ordinary USER cannot run the admin/analyst simulator
    denied = user_client.post("/simulation/run", json={"scenario_id": "ALL"}, headers=user_headers)
    assert denied.status_code == 403

    # Run all 11 scenarios
    resp_all = admin_client.post("/simulation/run", json={"scenario_id": "ALL"}, headers=admin_headers)
    assert resp_all.status_code == 200
    body_all = resp_all.json()
    assert body_all["count"] == 11
    ids = [s["id"] for s in body_all["scenarios"]]
    assert "normal_original" in ids
    assert "sandbox_trap_autoblock" in ids
    assert "unblock_safety_multiplier" in ids
    assert "cross_dept_timer_trace" in ids
    assert "same_dept_behavioral_geo" in ids
    assert "decoy_observation_buffer" in ids
    assert "adaptive_access_and_unsandbox" in ids

    # Run a single selected scenario
    resp_one = admin_client.post(
        "/simulation/run",
        json={"scenario_id": "anomaly_decoy_sandbox"},
        headers=admin_headers,
    )
    assert resp_one.status_code == 200
    assert resp_one.json()["count"] == 1
    assert resp_one.json()["scenarios"][0]["metrics"]["decision"] in {"DECOY", "MODIFIED"}

    # Invalid scenario returns 422
    resp_bad = admin_client.post("/simulation/run", json={"scenario_id": "nonexistent"}, headers=admin_headers)
    assert resp_bad.status_code == 422


def test_timed_approval_cross_dept_high_risk_and_exact_file_fingerprint_trace(admin_context):
    import base64
    import sqlite3
    from datetime import datetime, timedelta, timezone

    admin_client, _, _, admin_headers = admin_context
    user_client, _, username, _, user_headers = _create_logged_in_user()  # Finance dept

    # Create a Security-department file (cross-department for Finance user)
    originals_dir = Path(os.environ["ADCS_ORIGINALS_PATH"])
    filename = f"security_audit_{uuid.uuid4().hex[:6]}.txt"
    original_text = "Security Memo\nSalary: $120,000\nSecret: prod_secret_991\n"
    (originals_dir / filename).write_text(original_text, encoding="utf-8")
    system_database.add_file(
        filename=filename,
        owner_department="Security",
        sensitivity=0.80,
        file_type="txt",
        access_scope="ALL",
    )

    # 1. User requests file access -> starts timer (PENDING_ADMIN), cannot download yet
    req_resp = user_client.post("/file-requests", json={"filename": filename}, headers=user_headers)
    assert req_resp.status_code == 200
    req_data = req_resp.json()
    assert req_data["status"] == "PENDING_ADMIN"
    assert req_data["cross_department"] is True
    req_uuid = req_data["request_uuid"]

    dl_pending = user_client.get(f"/file-requests/{req_uuid}/download")
    assert dl_pending.status_code == 409

    # Admin sees it in pending queue with high risk score (>= 0.85)
    pending_list = admin_client.get("/file-requests/pending").json()["requests"]
    match = next(r for r in pending_list if r["request_uuid"] == req_uuid)
    assert match["effective_risk"] >= 0.85

    # 2. Simulate admin unavailable (timer expired) for 1st and 2nd requests -> MODIFIED with invisible trace
    for attempt in (1, 2):
        if attempt == 2:
            req_resp = user_client.post("/file-requests", json={"filename": filename}, headers=user_headers)
            assert req_resp.status_code == 200
            req_uuid = req_resp.json()["request_uuid"]

        past_iso = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
        conn = sqlite3.connect(system_database.database_path)
        conn.execute("UPDATE file_access_requests SET expires_at = ? WHERE request_uuid = ?", (past_iso, req_uuid))
        conn.commit()
        conn.close()

        dl_resp = user_client.get(f"/file-requests/{req_uuid}/download")
        assert dl_resp.status_code == 200
        downloaded_bytes = dl_resp.content
        decoded_text = downloaded_bytes.decode("utf-8")
        # No visible ADCS- trace string inside the file
        assert "ADCS-" not in decoded_text
        # Original sensitive values were modified without visible watermarks
        assert "$120,000" not in decoded_text
        assert "prod_secret_991" not in decoded_text

        # Invisible trace ID can be extracted and matched by Analyst/Admin
        check_resp = admin_client.post(
            "/trace/check-file",
            json={"filename": filename, "content_base64": base64.b64encode(downloaded_bytes).decode("ascii")},
            headers=admin_headers,
        )
        assert check_resp.status_code == 200
        assert check_resp.json()["detected"] is True
        assert check_resp.json()["alerts"][0]["username"] == username

    # 3. 3rd cross-department timeout escalates to DECOY
    req3 = user_client.post("/file-requests", json={"filename": filename}, headers=user_headers).json()["request_uuid"]
    past_iso = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    conn = sqlite3.connect(system_database.database_path)
    conn.execute("UPDATE file_access_requests SET expires_at = ? WHERE request_uuid = ?", (past_iso, req3))
    conn.commit()
    conn.close()

    status3 = admin_client.get(f"/file-requests/{req3}").json()
    assert status3["status"] == "TIMED_OUT_RESOLVED"
    assert status3["response_mode"] == "DECOY"


def test_same_dept_timed_request_uses_behavioral_factors(admin_context):
    import sqlite3
    from datetime import datetime, timedelta, timezone

    admin_client, _, _, _ = admin_context
    user_client, _, username, _, user_headers = _create_logged_in_user()  # Finance dept, device="corp-laptop"

    # Same-department file (Finance)
    originals_dir = Path(os.environ["ADCS_ORIGINALS_PATH"])
    filename = f"finance_internal_{uuid.uuid4().hex[:6]}.txt"
    (originals_dir / filename).write_text("Finance Report\nSalary: $95,000\n", encoding="utf-8")
    system_database.add_file(
        filename=filename,
        owner_department="Finance",
        sensitivity=0.25,
        file_type="txt",
        access_scope="ALL",
    )

    # 1. Familiar device -> low behavioral risk -> resolves to ORIGINAL on timeout
    r1 = user_client.post(
        "/file-requests",
        json={"filename": filename, "device": "corp-laptop"},
        headers=user_headers,
    ).json()
    assert r1["cross_department"] is False
    past_iso = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    conn = sqlite3.connect(system_database.database_path)
    conn.execute("UPDATE file_access_requests SET expires_at = ? WHERE request_uuid = ?", (past_iso, r1["request_uuid"]))
    conn.commit()
    conn.close()

    res1 = admin_client.get(f"/file-requests/{r1['request_uuid']}").json()
    assert res1["status"] == "TIMED_OUT_RESOLVED"
    assert res1["response_mode"] == "ORIGINAL"

    # 2. New/unfamiliar machine + sensitive file -> elevated behavioral risk -> MODIFIED/DECOY
    sens_file = f"finance_sens_{uuid.uuid4().hex[:6]}.txt"
    (originals_dir / sens_file).write_text("Finance Executive\nSalary: $210,000\n", encoding="utf-8")
    system_database.add_file(
        filename=sens_file,
        owner_department="Finance",
        sensitivity=0.85,
        file_type="txt",
        access_scope="ALL",
    )
    r2 = user_client.post(
        "/file-requests",
        json={"filename": sens_file, "device": "unrecognized-machine-99"},
        headers=user_headers,
    ).json()
    conn = sqlite3.connect(system_database.database_path)
    conn.execute("UPDATE file_access_requests SET expires_at = ? WHERE request_uuid = ?", (past_iso, r2["request_uuid"]))
    conn.commit()
    conn.close()

    res2 = admin_client.get(f"/file-requests/{r2['request_uuid']}").json()
    assert res2["status"] == "TIMED_OUT_RESOLVED"
    assert res2["effective_risk"] > res1["effective_risk"]
    assert res2["response_mode"] in {"MODIFIED", "DECOY"}


def test_employee_direct_download_when_normal_and_request_required_when_suspicious():
    user_client, _, username, _, user_headers = _create_logged_in_user()

    originals_dir = Path(os.environ["ADCS_ORIGINALS_PATH"])
    originals_dir.mkdir(parents=True, exist_ok=True)
    own_file = f"finance_own_{uuid.uuid4().hex[:6]}.txt"
    (originals_dir / own_file).write_text("Finance Quarter Summary\nRevenue: $420,000\n", encoding="utf-8")
    system_database.add_file(
        filename=own_file,
        owner_department="Finance",
        sensitivity=0.25,
        file_type="txt",
        access_scope="DEPARTMENT",
    )

    # Normal employee: suspicious_mode=False and direct /files/access succeeds
    list_normal = user_client.get("/files", headers=user_headers)
    assert list_normal.status_code == 200
    assert list_normal.json()["suspicious_mode"] is False

    direct_ok = user_client.post("/files/access", json={"filename": own_file}, headers=user_headers)
    assert direct_ok.status_code == 200, direct_ok.text

    # Mark employee suspicious (e.g., sandboxed) -> suspicious_mode=True and direct /files/access is blocked
    system_database.set_user_sandboxed(username)
    list_susp = user_client.get("/files", headers=user_headers)
    assert list_susp.status_code == 200
    assert list_susp.json()["suspicious_mode"] is True

    direct_denied = user_client.post("/files/access", json={"filename": own_file}, headers=user_headers)
    assert direct_denied.status_code == 403

    # Must use the timed approval request workflow instead
    req_resp = user_client.post("/file-requests", json={"filename": own_file}, headers=user_headers)
    assert req_resp.status_code == 200, req_resp.text
    assert req_resp.json()["status"] == "PENDING_ADMIN"


def test_admin_can_unsandbox_sandboxed_user(admin_context):
    admin_client, _, _, admin_headers = admin_context
    user_client, user_id, username, _, user_headers = _create_logged_in_user()

    # Place user into SANDBOXED state
    system_database.set_user_sandboxed(username)
    assert user_client.get("/files", headers=user_headers).json()["suspicious_mode"] is True

    # Non-admin cannot unsandbox
    denied = user_client.post(
        f"/users/{user_id}/unsandbox",
        json={"category": "VERIFIED_FALSE_POSITIVE", "reason": "Trying to self-release from sandbox"},
        headers=user_headers,
    )
    assert denied.status_code == 403

    # Admin releases user from sandbox with verification report
    ok = admin_client.post(
        f"/users/{user_id}/unsandbox",
        json={
            "category": "VERIFIED_FALSE_POSITIVE",
            "reason": "Verified legitimate travel access with employee over MFA call",
        },
        headers=admin_headers,
    )
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["containment_state"] == "NORMAL"
    assert abs(body["safety_score"] - 0.90) < 1e-6

    # User is back to NORMAL and direct download is restored
    user_row = system_database.get_user_by_id(user_id)
    assert user_row["containment_state"] == "NORMAL"
    assert user_client.get("/files", headers=user_headers).json()["suspicious_mode"] is False


def test_admin_can_preview_download_and_delete_uploaded_file(admin_context):
    import base64
    admin_client, _, _, admin_headers = admin_context
    user_client, _, _, _, user_headers = _create_logged_in_user()

    filename = f"admin_view_del_{uuid.uuid4().hex[:6]}.txt"
    payload_bytes = b"Department: Legal & Compliance\nConfidential Clause: 42-B\n"
    up_resp = admin_client.post(
        "/files/upload",
        json={
            "filename": filename,
            "content_base64": base64.b64encode(payload_bytes).decode("ascii"),
            "owner_department": "Legal & Compliance",
            "sensitivity": 0.75,
            "file_type": "txt",
            "access_scope": "ROLE:ANALYST,ROLE:ADMIN",
        },
        headers=admin_headers,
    )
    assert up_resp.status_code == 200, up_resp.text
    file_row = system_database.get_file_by_filename(filename)
    assert file_row is not None
    file_id = file_row["id"]

    # Non-admin cannot preview or download via admin endpoints
    assert user_client.get(f"/files/{file_id}/preview", headers=user_headers).status_code == 403
    assert user_client.get(f"/files/{file_id}/download", headers=user_headers).status_code == 403

    # Admin previews uploaded file
    prev_resp = admin_client.get(f"/files/{file_id}/preview", headers=admin_headers)
    assert prev_resp.status_code == 200, prev_resp.text
    prev_body = prev_resp.json()
    assert prev_body["filename"] == filename
    assert prev_body["is_binary"] is False
    assert "Confidential Clause: 42-B" in prev_body["text_preview"]

    # Admin downloads original uploaded file
    dl_resp = admin_client.get(f"/files/{file_id}/download", headers=admin_headers)
    assert dl_resp.status_code == 200
    assert dl_resp.content == payload_bytes

    # Admin deletes file -> removes DB record and file on disk
    disk_path = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    assert disk_path.is_file()
    del_resp = admin_client.delete(f"/files/{file_id}", headers=admin_headers)
    assert del_resp.status_code == 200, del_resp.text
    assert system_database.get_file_by_id(file_id) is None
    assert not disk_path.exists()


def test_admin_can_list_and_preview_file_variants(admin_context):
    import base64
    admin_client, _, _, admin_headers = admin_context
    user_client, _, username, _, user_headers = _create_logged_in_user()

    filename = f"variants_check_{uuid.uuid4().hex[:6]}.txt"
    payload = b"Name: Jane Doe\nSalary: $125,000\n"
    up_resp = admin_client.post(
        "/files/upload",
        json={
            "filename": filename,
            "content_base64": base64.b64encode(payload).decode("ascii"),
            "owner_department": "Finance",
            "sensitivity": 0.90,
            "file_type": "txt",
            "access_scope": "ALL",
        },
        headers=admin_headers,
    )
    assert up_resp.status_code == 200
    file_id = system_database.get_file_by_filename(filename)["id"]

    # Trigger 2 MODIFIED observation responses + 1 DECOY response
    from datetime import datetime
    system_database.update_settings({
        "risk_threshold_moderate": {"value": 0.20, "category": "risk"},
        "risk_threshold_high": {"value": 0.35, "category": "risk"},
    })
    trust_engine.trust_database.save_trust(username, 0.05, 0.95, datetime.now().astimezone().isoformat())

    for _ in range(3):
        r = user_client.post("/files/access", json={"filename": filename}, headers=user_headers)
        assert r.status_code == 200

    # Admin /files includes modified_count and decoy_count
    files_list = admin_client.get("/files").json()["files"]
    item = next(f for f in files_list if f["id"] == file_id)
    assert item["modified_count"] >= 2
    assert item["decoy_count"] >= 1

    # Admin /files/{id}/variants lists them and /preview returns content
    var_resp = admin_client.get(f"/files/{file_id}/variants")
    assert var_resp.status_code == 200
    var_body = var_resp.json()
    assert var_body["modified_count"] >= 2
    assert var_body["decoy_count"] >= 1
    first_trace_id = var_body["variants"][0]["trace_id"]

    prev_resp = admin_client.get(f"/files/{file_id}/variants/{first_trace_id}/preview")
    assert prev_resp.status_code == 200
    assert prev_resp.json()["trace_id"] == first_trace_id
    assert prev_resp.json()["text_preview"] is not None


def test_admin_one_time_pre_approval_for_specific_file_and_user(admin_context):
    import base64
    admin_client, _, _, admin_headers = admin_context
    user_client, _, username, _, user_headers = _create_logged_in_user()

    # Cross-department sensitive file that normally requires approval
    filename = f"exec_preapprove_{uuid.uuid4().hex[:6]}.txt"
    payload = b"Board Minutes: Confidential M&A Strategy\n"
    up_resp = admin_client.post(
        "/files/upload",
        json={
            "filename": filename,
            "content_base64": base64.b64encode(payload).decode("ascii"),
            "owner_department": "Executive / Management",
            "sensitivity": 0.90,
            "file_type": "txt",
            "access_scope": "DEPARTMENT",
        },
        headers=admin_headers,
    )
    assert up_resp.status_code == 200

    # Normally user cannot download cross-dept / above-ceiling file directly
    assert user_client.post("/files/access", json={"filename": filename}, headers=user_headers).status_code == 404

    # Admin grants a 1-time pre-approval for this user & file
    pre_resp = admin_client.post(
        "/file-pre-approvals",
        json={"username": username, "filename": filename, "note": "Approved for Q4 review"},
        headers=admin_headers,
    )
    assert pre_resp.status_code == 200, pre_resp.text
    pre_uuid = pre_resp.json()["pre_approval_uuid"]
    assert pre_resp.json()["status"] == "ACTIVE"

    # User's /files list shows it in pre_approved_files
    user_files = user_client.get("/files", headers=user_headers).json()
    assert filename in user_files["pre_approved_files"]

    # First access succeeds with exact original content and consumes the 1-time pre-approval
    dl_ok = user_client.post("/files/access", json={"filename": filename}, headers=user_headers)
    assert dl_ok.status_code == 200, dl_ok.text
    assert dl_ok.content == payload

    # Pre-approval is now USED and second access reverts to normal denial/approval
    listed_pre = admin_client.get("/file-pre-approvals").json()["pre_approvals"]
    rec = next(p for p in listed_pre if p["pre_approval_uuid"] == pre_uuid)
    assert rec["status"] == "USED"
    assert filename not in user_client.get("/files", headers=user_headers).json()["pre_approved_files"]
    assert user_client.post("/files/access", json={"filename": filename}, headers=user_headers).status_code == 404
