from fastapi import HTTPException
from fastapi.testclient import TestClient
from concurrent.futures import ThreadPoolExecutor
import pytest
import os
import sqlite3
import threading
import base64
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from adcs.api import main as api_main
from adcs.api.main import app
from adcs.api.auth import create_user_with_credentials
from adcs.context.location_provider import NetworkLocationProvider
from adcs.context.timezone_provider import LocationTimezoneProvider
from adcs.models.access_event import AccessEvent
from adcs.ml.anomaly_detector import AnomalyDetector


@pytest.mark.parametrize("invalid_trust", [None, -0.01, 1.01, float("nan"), float("inf")])
def test_invalid_trust_context_fails_closed_before_request_evaluation(invalid_trust, monkeypatch):
    monkeypatch.setattr(api_main.trust_engine, "get_trust", lambda username: invalid_trust)

    with pytest.raises(HTTPException) as error:
        api_main._load_trust_context("isolated-user")

    assert error.value.status_code == 503
    assert error.value.detail == "Trust context is temporarily unavailable."


def test_unavailable_trust_store_fails_closed(monkeypatch):
    def unavailable(_username):
        raise sqlite3.OperationalError("isolated trust store unavailable")

    monkeypatch.setattr(api_main.trust_engine, "get_trust", unavailable)
    with pytest.raises(HTTPException) as error:
        api_main._load_trust_context("isolated-user")

    assert error.value.status_code == 503
    assert error.value.detail == "Trust context is temporarily unavailable."


@pytest.mark.parametrize(
    "settings",
    [
        {
            "risk_threshold_moderate": {"value": 0.4},
            "risk_threshold_high": {"value": 0.7},
            "suspicious_anomaly_threshold": {"value": "invalid"},
            "high_anomaly_threshold": {"value": 0.99},
        },
        {
            "risk_threshold_moderate": {"value": 0.7},
            "risk_threshold_high": {"value": 0.4},
        },
        {
            "suspicious_anomaly_threshold": {"value": 0.99},
            "high_anomaly_threshold": {"value": 0.95},
        },
    ],
)
def test_invalid_persisted_thresholds_fail_closed(settings, monkeypatch):
    monkeypatch.setattr(api_main.system_database, "get_settings", lambda: settings)

    with pytest.raises(HTTPException) as error:
        api_main._load_decision_thresholds()

    assert error.value.status_code == 503


def test_unavailable_policy_store_fails_closed(monkeypatch):
    def unavailable():
        raise sqlite3.OperationalError("isolated policy store unavailable")

    monkeypatch.setattr(api_main.system_database, "get_settings", unavailable)
    with pytest.raises(HTTPException) as error:
        api_main._load_decision_thresholds()

    assert error.value.status_code == 503
    assert error.value.detail == "Policy configuration is unavailable or invalid."


def test_authenticated_request_is_authorized_decided_and_persisted(analyst_file_context, monkeypatch):
    client, username, filename, original, headers = analyst_file_context

    def reject_redundant_resource_list():
        raise AssertionError("risk evaluation must use the already-authorized resource snapshot")

    monkeypatch.setattr(api_main.system_database, "get_files", reject_redundant_resource_list)
    response = client.post(
        "/files/access",
        json={"filename": filename, "username": "spoofed-identity", "device": "spoofed-device"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    assert response.headers["X-ADCS-Response-Mode"] in {"ORIGINAL", "MODIFIED", "DECOY"}
    assert "X-ADCS-Risk-Score" in response.headers

    events = client.get("/access-events").json()["events"]
    matched = [event for event in events if event["filename"] == filename]
    assert len(matched) == 1
    event = matched[0]
    assert event["username"] == username
    assert event["device"] == "analyst-device"
    assert event["request_id"].startswith("req-")
    assert event["response_mode"] == response.headers["X-ADCS-Response-Mode"]
    assert event["risk_score"] is not None
    assert event["effective_risk"] is not None
    audit_rows = api_main.system_database.get_audit_logs()["audit_log"]
    assert any(
        row["actor"] == username
        and row["action"] == "ADCS_RESPONSE_DECISION"
        and row["target"] == filename
        and f"request_id={event['request_id']}" in row["detail"]
        and f"event_id={event['id']}" in row["detail"]
        for row in audit_rows
    )
    snapshot = event["feature_snapshot"]
    assert snapshot["scores"]["location_consistency"] == 0.5
    assert snapshot["scores"]["file_sensitivity"] == 0.2
    assert snapshot["scores"]["post_deception_retry"] == 0.0
    assert snapshot["availability"]["post_deception_retry"] is False
    assert snapshot["availability"]["location_consistency"] is False
    assert snapshot["scores"]["anomaly_score"] == 0.5
    assert snapshot["availability"]["anomaly_score"] is False
    assert snapshot["model"]["status"] == "INSUFFICIENT_BASELINE"
    assert snapshot["model"]["model_version"] is None

    if event["response_mode"] == "ORIGINAL":
        assert response.content == original
    else:
        assert event["trace_id"]
        assert response.headers.get("X-ADCS-Trace-ID") == event["trace_id"]


def test_retry_after_deception_is_scored_and_persisted_on_following_request(analyst_file_context, monkeypatch):
    client, username, filename, original, headers = analyst_file_context
    modes = iter(("DECOY", "ORIGINAL"))
    observed_features = []
    calculate_features = api_main.feature_engine.calculate_features

    def controlled_policy(*_args, **_kwargs):
        mode = next(modes)
        return {"response_mode": mode, "policy": "TEST_SEQUENCE", "reason": "controlled test"}

    def capture_features(*args, **kwargs):
        features = calculate_features(*args, **kwargs)
        observed_features.append(features)
        return features

    monkeypatch.setattr(api_main.policy_engine, "evaluate", controlled_policy)
    monkeypatch.setattr(api_main.feature_engine, "calculate_features", capture_features)

    first = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert first.status_code == 200, first.text
    assert first.headers["X-ADCS-Response-Mode"] == "MODIFIED"
    assert observed_features[0]["post_deception_retry"] == 0.0
    assert observed_features[0]["feature_availability"]["post_deception_retry"] is False

    second = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert second.status_code == 200, second.text
    assert second.headers["X-ADCS-Response-Mode"] == "ORIGINAL"
    assert second.content == original
    assert observed_features[1]["post_deception_retry"] == pytest.approx(1 / 3)
    assert observed_features[1]["feature_availability"]["post_deception_retry"] is True

    events = client.get("/access-events").json()["events"]
    matching = [event for event in events if event["filename"] == filename]
    matching.sort(key=lambda event: event["id"])
    assert [event["response_mode"] for event in matching] == ["MODIFIED", "ORIGINAL"]
    assert matching[1]["feature_snapshot"]["scores"]["post_deception_retry"] == pytest.approx(1 / 3)


@pytest.mark.parametrize(
    ("error", "expected_status", "expected_detail"),
    [
        (FileNotFoundError("C:\\private\\originals\\missing.txt"), 404, "Requested file is unavailable"),
        (PermissionError("C:\\private\\originals\\restricted.txt"), 403, "Requested file is not accessible"),
    ],
)
def test_file_access_errors_do_not_disclose_host_paths(
    analyst_file_context, monkeypatch, error, expected_status, expected_detail
):
    client, _, filename, _, headers = analyst_file_context

    def fail_intercept(*_args, **_kwargs):
        raise error

    monkeypatch.setattr(api_main.interceptor, "intercept", fail_intercept)

    response = client.post("/files/access", json={"filename": filename}, headers=headers)

    assert response.status_code == expected_status
    assert response.json() == {"detail": expected_detail}
    assert "C:\\private" not in response.text


def test_resource_metadata_failure_stops_access_without_creating_event(
    analyst_file_context, monkeypatch
):
    client, username, filename, _, headers = analyst_file_context

    def fail_resource_metadata(_filename):
        raise OSError("C:\\private\\adcs.db is temporarily unavailable")

    monkeypatch.setattr(api_main.system_database, "get_file_by_filename", fail_resource_metadata)

    response = client.post("/files/access", json={"filename": filename}, headers=headers)

    assert response.status_code == 503
    assert response.json() == {"detail": "Protected resource metadata is temporarily unavailable."}
    assert "C:\\private" not in response.text
    events = client.get("/access-events").json()["events"]
    assert not any(event["username"] == username and event["filename"] == filename for event in events)
    assert api_main.trust_engine.get_trust(username) == 0.5


def test_adaptive_file_decision_fails_closed_if_audit_write_fails(analyst_file_context, monkeypatch):
    client, username, filename, _, headers = analyst_file_context
    initial_trust = api_main.trust_engine.get_trust(username)
    generated_paths = []
    generator = api_main.deception_engine.generate_modified_file

    def capture_generated_path(source_path):
        generated_path, trace_id = generator(source_path)
        generated_paths.append(generated_path)
        return generated_path, trace_id

    monkeypatch.setattr(
        api_main.policy_engine,
        "evaluate",
        lambda *args, **kwargs: {
            "response_mode": "MODIFIED",
            "policy": "AUDIT_FAILURE_TEST",
            "reason": "Force traced output before injected audit failure.",
        },
    )
    monkeypatch.setattr(api_main.deception_engine, "generate_modified_file", capture_generated_path)

    def fail_decision_audit(*args, **kwargs):
        action = kwargs.get("action")
        if action is None and len(args) > 1:
            action = args[1]
        if action == "ADCS_RESPONSE_DECISION":
            from fastapi import HTTPException
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_decision_audit)

    response = client.post("/files/access", json={"filename": filename}, headers=headers)

    assert response.status_code == 503
    assert response.headers.get("content-disposition") is None
    assert not any(
        event["username"] == username and event["filename"] == filename
        for event in api_main.behavior_database.get_all_events()
    )
    assert not any(trace["username"] == username for trace in api_main.trace_database.get_all_traces())
    assert api_main.trust_engine.get_trust(username) == initial_trust
    assert generated_paths and all(not path.exists() for path in generated_paths)


def test_persisted_request_risk_updates_trust_used_by_next_request(user_context):
    client, username, _ = user_context
    filename = f"trust-history-{username}.txt"
    Path(os.environ["ADCS_ORIGINALS_PATH"], filename).write_text(
        "Harmless trust-history fixture.\n", encoding="utf-8"
    )
    api_main.system_database.add_file(
        filename, "IT", 0.2, "TXT", access_scope=f"USER:{username}"
    )
    headers = {"X-ADCS-CSRF": client.get("/auth/csrf").json()["csrf_token"]}
    initial_trust = api_main.trust_engine.get_trust(username)

    first = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert first.status_code == 200, first.text
    first_event = max(
        (event for event in api_main.behavior_database.get_all_events()
         if event["username"] == username and event["filename"] == filename),
        key=lambda event: event["id"],
    )
    expected_next_trust = round(
        0.8 * initial_trust + 0.2 * (1.0 - first_event["risk_score"]), 3
    )
    assert first_event["trust_value"] == initial_trust
    assert api_main.trust_engine.get_trust(username) == expected_next_trust

    second = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert second.status_code == 200, second.text
    second_event = max(
        (event for event in api_main.behavior_database.get_all_events()
         if event["username"] == username and event["filename"] == filename),
        key=lambda event: event["id"],
    )
    assert second_event["trust_value"] == expected_next_trust


def test_authenticated_requests_persist_trust_selected_monitoring_intensity(analyst_file_context, monkeypatch):
    client, _, filename, _, headers = analyst_file_context
    trust_values = iter((0.2, 0.9))
    monkeypatch.setattr(api_main.trust_engine, "get_trust", lambda username: next(trust_values))

    first = client.post("/files/access", json={"filename": filename}, headers=headers)
    second = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text

    events = sorted(
        (event for event in client.get("/access-events").json()["events"] if event["filename"] == filename),
        key=lambda event: event["id"],
    )
    assert events[0]["trust_value"] == 0.2
    assert events[0]["feature_snapshot"]["monitoring"] == {
        "intensity": "HIGH",
        "model_refresh_after_new_events": 1,
    }
    assert events[1]["trust_value"] == 0.9
    assert events[1]["feature_snapshot"]["monitoring"] == {
        "intensity": "LIGHT",
        "model_refresh_after_new_events": 10,
    }


def test_injected_application_clock_aligns_persisted_event_with_frequency_window(user_context, monkeypatch):
    client, username, _ = user_context
    filename = f"clock-window-{username}.txt"
    Path(os.environ["ADCS_ORIGINALS_PATH"], filename).write_text("clock fixture\n", encoding="utf-8")
    api_main.system_database.add_file(filename, "IT", 0.2, "TXT", access_scope=f"USER:{username}")
    fixed_now = datetime(2026, 10, 20, 10, 30)
    monkeypatch.setattr(api_main, "application_clock", lambda: fixed_now)
    headers = {"X-ADCS-CSRF": client.get("/auth/csrf").json()["csrf_token"]}

    first = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert first.status_code == 200, first.text
    first_event = next(
        event for event in api_main.behavior_database.get_all_events()
        if event["username"] == username and event["filename"] == filename
    )
    assert datetime.fromisoformat(first_event["timestamp"]) == fixed_now

    second = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert second.status_code == 200, second.text
    newest = max(
        (
            event for event in api_main.behavior_database.get_all_events()
            if event["username"] == username and event["filename"] == filename
        ),
        key=lambda event: event["id"],
    )
    assert newest["feature_snapshot"]["scores"]["access_frequency"] == 0.2
    assert newest["feature_snapshot"]["history_count"] == 1


def test_trusted_network_location_deviation_modifies_sensitive_response(monkeypatch):
    username = f"location_user_{os.getpid()}"
    password = "Location-Test-Password-38!"
    filename = f"location-sensitive-{username}.txt"
    create_user_with_credentials(
        username, "USER", "IT", "managed-device", "Corporate-HQ", password
    )
    originals = Path(os.environ["ADCS_ORIGINALS_PATH"])
    (originals / filename).write_text("Restricted account data.\n", encoding="utf-8")
    api_main.system_database.add_file(
        filename, "IT", 0.95, "TXT", access_scope=f"USER:{username}"
    )
    now = datetime.now()
    api_main.behavior_database.save_event(
        AccessEvent(
            username=username,
            device="managed-device",
            filename=filename,
            timestamp=now - timedelta(days=1),
            risk_score=0.0,
            risk_level="LOW",
        )
    )
    monkeypatch.setattr(
        api_main,
        "location_provider",
        NetworkLocationProvider(
            {"Remote-VPN": ["198.51.100.0/24"]},
            trusted_proxies=["10.20.0.0/16"],
        ),
    )
    monkeypatch.setattr(
        api_main,
        "timezone_provider",
        LocationTimezoneProvider({"Remote-VPN": "America/Los_Angeles", "Corporate-HQ": "Asia/Kolkata"}),
    )

    client = TestClient(app, client=("10.20.1.2", 54321))
    login = client.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    headers = {
        "X-ADCS-CSRF": client.get("/auth/csrf").json()["csrf_token"],
        "X-Forwarded-For": "203.0.113.8, 198.51.100.12",
    }
    response = client.post(
        "/files/access",
        json={"filename": filename, "location": "Corporate-HQ"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    event = next(
        item for item in api_main.behavior_database.get_all_events()
        if item["username"] == username and item["filename"] == filename
        and item["request_id"]
    )
    assert event["feature_snapshot"]["scores"]["location_consistency"] == 1.0
    assert event["feature_snapshot"]["availability"]["location_consistency"] is True
    assert event["feature_snapshot"]["context"]["timezone_name"] == "America/Los_Angeles"
    assert event["feature_snapshot"]["context"]["timezone_source"] == "network_location"
    assert 0 <= event["feature_snapshot"]["context"]["local_hour"] < 24
    assert event["policy_name"] == "SENSITIVE_SUSPICIOUS_CONTEXT"
    assert event["response_mode"] == "MODIFIED"
    assert response.headers.get("X-ADCS-Response-Mode") is None

    # If a direct peer has no trusted network label, the account's registered
    # location supplies the configured zone.
    monkeypatch.setattr(api_main, "location_provider", NetworkLocationProvider({}))
    fallback = client.post(
        "/files/access",
        json={"filename": filename},
        headers={"X-ADCS-CSRF": client.get("/auth/csrf").json()["csrf_token"]},
    )
    assert fallback.status_code == 200, fallback.text
    latest_event = max(
        (item for item in api_main.behavior_database.get_all_events()
         if item["username"] == username and item["filename"] == filename
         and item["request_id"]),
        key=lambda item: item["id"],
    )
    assert latest_event["feature_snapshot"]["context"]["timezone_name"] == "Asia/Kolkata"
    assert latest_event["feature_snapshot"]["context"]["timezone_source"] == "account_location"


def test_resource_acl_denies_before_deception(analyst_file_context):
    _, owner, filename, _, _ = analyst_file_context
    unauthorized = f"unauthorized_{owner}"
    create_user_with_credentials(unauthorized, "USER", "Finance", "other-device", "other", "User-Only-Password-1!")
    client = TestClient(app)
    login = client.post("/auth/login", json={"username": unauthorized, "password": "User-Only-Password-1!"})
    assert login.status_code == 200
    csrf = client.get("/auth/csrf").json()["csrf_token"]

    response = client.post(
        "/files/access",
        json={"filename": filename, "username": owner},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert response.status_code == 404
    own_events = client.get("/access-events").json()["events"]
    assert all(event["filename"] != filename for event in own_events)


@pytest.mark.parametrize(
    ("resource_scope", "access_scope", "owner_department", "sensitivity", "status", "allowed"),
    [
        ("ALL", "ALL", "IT", 0.2, "ENABLED", True),
        ("ALL", "DEPARTMENT", "IT", 0.2, "ENABLED", True),
        ("ALL", "ROLE:USER", "Finance", 0.2, "ENABLED", True),
        ("ALL", "DEPARTMENT", "Finance", 0.2, "ENABLED", False),
        ("ALL", "USER:somebody-else", "IT", 0.2, "ENABLED", False),
        ("USER:somebody-else", "ALL", "IT", 0.2, "ENABLED", False),
        ("DEPARTMENT", "ALL", "Finance", 0.2, "ENABLED", False),
        ("ALL", "ALL", "IT", 0.8, "ENABLED", False),
        ("ALL", "ALL", "IT", 0.2, "DISABLED", False),
    ],
)
def test_resource_authorization_matrix_precedes_access_and_listing(
    user_context,
    resource_scope,
    access_scope,
    owner_department,
    sensitivity,
    status,
    allowed,
):
    client, username, _ = user_context
    filename = f"acl-matrix-{username}.txt"
    originals = Path(os.environ["ADCS_ORIGINALS_PATH"])
    (originals / filename).write_text("Authorized test fixture.\n", encoding="utf-8")

    user = next(item for item in api_main.system_database.get_users() if item["username"] == username)
    api_main.system_database.update_user(user["id"], {
        "resource_scope": resource_scope,
        "sensitivity_ceiling": 0.5,
    })
    file_id = api_main.system_database.add_file(
        filename,
        owner_department,
        sensitivity,
        "TXT",
        access_scope=access_scope,
        status=status,
    )

    csrf = client.get("/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/files/access",
        json={"filename": filename},
        headers={"X-ADCS-CSRF": csrf},
    )
    listed = client.get("/files").json()["files"]
    events = api_main.behavior_database.get_all_events()
    matching_events = [
        event for event in events
        if event["username"] == username and event["filename"] == filename
    ]

    try:
        if allowed:
            if access_scope != "ALL" and owner_department != (user.get("department") or ""):
                assert response.status_code == 403
            else:
                assert response.status_code == 200, response.text
                assert len(matching_events) == 1
            assert any(item["filename"] == filename for item in listed)
        else:
            assert response.status_code == 404
            assert all(item["filename"] != filename for item in listed)
            assert matching_events == []
    finally:
        api_main.system_database.delete_file(file_id)


def test_user_file_listing_is_scope_filtered_and_traversal_is_denied(user_context):
    client, username, _ = user_context
    own_name = f"own-{username}.txt"
    other_name = f"other-{username}.txt"
    originals = Path(os.environ["ADCS_ORIGINALS_PATH"])
    (originals / own_name).write_text("own sample", encoding="utf-8")
    (originals / other_name).write_text("other sample", encoding="utf-8")
    api_main.system_database.add_file(own_name, "IT", 0.2, "TXT", access_scope=f"USER:{username}")
    api_main.system_database.add_file(other_name, "IT", 0.2, "TXT", access_scope="USER:somebody-else")

    listed = client.get("/files")
    assert listed.status_code == 200
    listed_names = {item["filename"] for item in listed.json()["files"]}
    assert own_name in listed_names
    assert other_name not in listed_names

    csrf = client.get("/auth/csrf").json()["csrf_token"]
    traversal = client.post(
        "/files/access",
        json={"filename": "..\\..\\adcs.db"},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert traversal.status_code == 404
    assert "adcs.db" not in traversal.text
    assert all(item["filename"] != "..\\..\\adcs.db" for item in client.get("/access-events").json()["events"])


def test_request_risk_is_separate_from_analyst_feedback_and_feedback_is_event_bound(analyst_file_context):
    client, username, filename, _, headers = analyst_file_context

    response = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert response.status_code == 200

    events = client.get("/access-events").json()["events"]
    event = next(item for item in events if item["filename"] == filename)
    assert api_main.feedback_database.get_all_feedback() == []
    expected_trust = round(0.8 * event["trust_value"] + 0.2 * (1.0 - event["risk_score"]), 3)
    assert api_main.trust_engine.get_trust(username) == expected_trust

    rejected = client.post(
        "/feedback",
        json={
            "username": "another-user",
            "feedback_type": "MANUAL_NORMAL",
            "event_id": event["id"],
        },
        headers=headers,
    )
    assert rejected.status_code == 404

    feedback = client.post(
        "/feedback",
        json={
            "username": username,
            "feedback_type": "MANUAL_NORMAL",
            "event_id": event["id"],
            "details": "Analyst reviewed the event as benign.",
        },
        headers=headers,
    )
    assert feedback.status_code == 200, feedback.text
    assert feedback.json()["feedback"]["new_trust"] > expected_trust

    duplicate = client.post(
        "/feedback",
        json={
            "username": username,
            "feedback_type": "MANUAL_NORMAL",
            "event_id": event["id"],
        },
        headers=headers,
    )
    assert duplicate.status_code == 400


def test_analyst_feedback_and_trust_roll_back_if_audit_write_fails(analyst_file_context, monkeypatch):
    client, username, filename, _, headers = analyst_file_context
    access = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert access.status_code == 200
    event = next(
        item for item in client.get("/access-events").json()["events"]
        if item["filename"] == filename and item["username"] == username
    )
    trust_before = api_main.trust_engine.get_trust(username)
    feedback_before = len(api_main.feedback_database.get_all_feedback())

    def fail_feedback_audit(*args, **kwargs):
        if kwargs.get("action") == "ANALYST_FEEDBACK_SUBMITTED":
            raise HTTPException(status_code=503, detail="Audit storage unavailable")

    monkeypatch.setattr(api_main, "audit", fail_feedback_audit)
    response = client.post(
        "/feedback",
        json={"username": username, "event_id": event["id"], "feedback_type": "MANUAL_NORMAL"},
        headers=headers,
    )

    assert response.status_code == 503
    assert len(api_main.feedback_database.get_all_feedback()) == feedback_before
    assert api_main.trust_engine.get_trust(username) == trust_before
    assert not any(
        row["actor"] == username and row["action"] == "ANALYST_FEEDBACK_SUBMITTED"
        for row in api_main.system_database.get_audit_logs()["audit_log"]
    )


def test_analyst_feedback_changes_bound_event_baseline_eligibility(analyst_file_context):
    client, username, _, _, headers = analyst_file_context
    snapshot = {
        "scores": {"access_frequency": 0.0, "file_sensitivity": 0.2},
        "availability": {"access_frequency": True, "file_sensitivity": True},
    }
    normal_id = api_main.behavior_database.save_event(
        AccessEvent(
            username=username,
            device="analyst-device",
            filename="reviewed-deception.txt",
            timestamp=datetime(2026, 10, 20, 9),
            risk_score=0.9,
            risk_level="HIGH",
            response_mode="DECOY",
            feature_snapshot=snapshot,
        )
    )
    suspicious_id = api_main.behavior_database.save_event(
        AccessEvent(
            username=username,
            device="analyst-device",
            filename="reviewed-original.txt",
            timestamp=datetime(2026, 10, 20, 10),
            risk_score=0.1,
            risk_level="LOW",
            response_mode="ORIGINAL",
            feature_snapshot=snapshot,
        )
    )

    for event_id, feedback_type in (
        (normal_id, "MANUAL_NORMAL"),
        (suspicious_id, "MANUAL_SUSPICIOUS"),
    ):
        response = client.post(
            "/feedback",
            json={"username": username, "event_id": event_id, "feedback_type": feedback_type},
            headers=headers,
        )
        assert response.status_code == 200, response.text

    feedback_by_event = api_main.feedback_database.get_user_feedback_types(username)
    events = api_main.behavior_database.get_user_events(username)
    indexed = {event.event_id: event for event in events}
    for event_id, event in indexed.items():
        event.feedback_types = feedback_by_event.get(event_id, ())

    assert AnomalyDetector._eligible_feature_row(indexed[normal_id]) is not None
    assert AnomalyDetector._eligible_feature_row(indexed[suspicious_id]) is None
    # Analysts can submit feedback but only administrators can read the audit endpoint.
    audit_rows = api_main.system_database.get_audit_logs()["audit_log"]
    assert any(
        row["actor"] == username
        and f"event {normal_id}" in row["detail"]
        for row in audit_rows
    )


def test_real_pipeline_produces_original_modified_and_repeated_access_decoy(user_context):
    client, username, _ = user_context
    filename = f"sensitive-{username}.txt"
    original = (
        b"Synthetic ADCS demo record. Not a real person or credential.\n"
        b"Employee: Alex Example\n"
        b"Employee ID: ADCS-DEMO-001\n"
        b"Department: Security Lab\n"
        b"Salary: 50000\n"
    )
    source = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    source.write_bytes(original)
    api_main.system_database.add_file(
        filename, "IT", 0.9, "TXT", access_scope="ALL"
    )
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    headers = {"X-ADCS-CSRF": csrf}

    first = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert first.status_code == 200, first.text
    assert not ({
        "X-ADCS-Risk-Score",
        "X-ADCS-Effective-Risk",
        "X-ADCS-Trust",
        "X-ADCS-Risk-Level",
        "X-ADCS-Baseline-Decision",
        "X-ADCS-Policy",
        "X-ADCS-Response-Mode",
        "X-ADCS-Trace-ID",
    } & set(first.headers.keys()))
    assert first.content != original
    assert b"Salary: 50000" not in first.content
    assert b"Salary:" in first.content
    visible = next(
        event for event in client.get("/access-events").json()["events"]
        if event["filename"] == filename
    )
    assert set(visible) == {"id", "request_id", "filename", "timestamp", "status", "outcome"}
    assert visible["status"] == "COMPLETED"
    assert visible["request_id"]
    assert not ({"username", "risk_score", "risk_level", "trust_value", "effective_risk", "response_mode", "trace_id"} & set(visible))

    first_event = next(
        event for event in api_main.behavior_database.get_all_events()
        if event["username"] == username and event["filename"] == filename
    )
    assert first_event["policy_name"] == "SENSITIVE_FIRST_ACCESS"
    assert first_event["response_mode"] == "MODIFIED"
    assert first_event["trace_id"]

    # The next three reads remain ordinary because the recorded behavior is
    # familiar and the frequency signal has not crossed its threshold.
    for _ in range(3):
        assert source.read_bytes() == original
        normal = client.post("/files/access", json={"filename": filename}, headers=headers)
        assert normal.status_code == 200, normal.text
        assert normal.content == original
        event = max(
            (
                item for item in api_main.behavior_database.get_all_events()
                if item["username"] == username and item["filename"] == filename
            ),
            key=lambda item: item["timestamp"],
        )
        assert event["response_mode"] == "ORIGINAL"

    # Repeated high-frequency sensitive access triggers 2 observation MODIFIED responses, then DECOY on the 3rd
    for _ in range(2):
        obs = client.post("/files/access", json={"filename": filename}, headers=headers)
        assert obs.status_code == 200, obs.text
        assert obs.content != original

    repeated = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert repeated.status_code == 200, repeated.text
    assert repeated.content != original
    assert b"Salary: 50000" not in repeated.content
    events = [
        event for event in api_main.behavior_database.get_all_events()
        if event["username"] == username and event["filename"] == filename
    ]
    newest = max(events, key=lambda event: event["timestamp"])
    assert newest["response_mode"] == "DECOY"
    assert newest["policy_name"] in {"SENSITIVE_REPEATED_ACCESS", "RAPID_RESOURCE_REPEATED_ACCESS"}
    assert newest["trace_id"]


@pytest.mark.parametrize("mode", ["MODIFIED", "DECOY"])
def test_generated_response_is_unique_traced_persisted_and_cleaned(analyst_file_context, monkeypatch, mode):
    client, username, filename, original, headers = analyst_file_context
    generated_paths = []
    generator = api_main.deception_engine.generate_modified_file if mode == "MODIFIED" else api_main.deception_engine.generate_decoy

    def capture_output(source_path):
        path, trace_id = generator(source_path)
        generated_paths.append(path)
        return path, trace_id

    monkeypatch.setattr(
        api_main.policy_engine,
        "evaluate",
        lambda *args, **kwargs: {"response_mode": mode, "policy": "TEST_FIXTURE", "reason": "Deterministic integration-test policy."},
    )
    monkeypatch.setattr(
        api_main.deception_engine,
        "generate_modified_file" if mode == "MODIFIED" else "generate_decoy",
        capture_output,
    )

    if mode == "DECOY":
        api_main.system_database.increment_decoy_observation_count(username)
        api_main.system_database.increment_decoy_observation_count(username)

    response = client.post("/files/access", json={"filename": filename}, headers=headers)
    assert response.status_code == 200
    assert response.headers["X-ADCS-Response-Mode"] == mode
    assert mode.lower() not in response.headers.get("content-disposition", "").lower()
    assert response.content != original
    trace_id = response.headers["X-ADCS-Trace-ID"]
    assert trace_id.startswith("ADCS-")

    event = next(e for e in client.get("/access-events").json()["events"] if e["filename"] == filename)
    assert event["username"] == username
    assert event["trace_id"] == trace_id
    assert event["request_id"].startswith("req-")
    trace = next(t for t in client.get("/traces").json()["traces"] if t["trace_id"] == trace_id)
    assert trace["username"] == username
    assert trace["request_id"] == event["request_id"]
    assert generated_paths and all(not path.exists() for path in generated_paths)

    if mode == "DECOY":
        trust_before_detection = api_main.trust_engine.get_trust(username)
        tampered_detection = client.post(
            "/trace/check-file",
            json={
                "filename": filename,
                "content_base64": base64.b64encode(response.content + b" altered").decode("ascii"),
            },
            headers=headers,
        )
        assert tampered_detection.status_code == 200
        assert tampered_detection.json()["detected"] is False

        with monkeypatch.context() as failure_patch:
            def fail_trace_audit(*args, **kwargs):
                if kwargs.get("action") == "TRACE_DETECTED":
                    raise HTTPException(status_code=503, detail="Audit storage unavailable")

            failure_patch.setattr(api_main, "audit", fail_trace_audit)
            failed_detection = client.post(
                "/trace/check-file",
                json={
                    "filename": filename,
                    "content_base64": base64.b64encode(response.content).decode("ascii"),
                },
                headers=headers,
            )
            assert failed_detection.status_code == 503
        assert api_main.alert_database.get_alert_by_trace_id(trace_id) is None
        assert api_main.trace_database.find_trace(trace_id)["status"] == "ACTIVE"
        assert not any(
            item["trace_id"] == trace_id for item in api_main.feedback_database.get_all_feedback()
        )
        assert api_main.trust_engine.get_trust(username) == trust_before_detection

        detection = client.post(
            "/trace/check-file",
            json={
                "filename": filename,
                "content_base64": base64.b64encode(response.content).decode("ascii"),
            },
            headers=headers,
        )
        assert detection.status_code == 200, detection.text
        assert detection.json()["detected"] is True
        assert detection.json()["matched_by"] == "exact_file_sha256"
        trace_feedback = [
            item for item in api_main.feedback_database.get_all_feedback()
            if item["trace_id"] == trace_id
        ]
        assert len(trace_feedback) == 1
        trust_after_detection = api_main.trust_engine.get_trust(username)
        assert trust_after_detection < 0.5

        duplicate_detection = client.post(
            "/trace/check-file",
            json={
                "filename": filename,
                "content_base64": base64.b64encode(response.content).decode("ascii"),
            },
            headers=headers,
        )
        assert duplicate_detection.status_code == 200
        assert duplicate_detection.json()["alerts"][0]["duplicate"] is True
        trace_feedback = [
            item for item in api_main.feedback_database.get_all_feedback()
            if item["trace_id"] == trace_id
        ]
        assert len(trace_feedback) == 1
        assert api_main.trust_engine.get_trust(username) == trust_after_detection

        alert = next(item for item in client.get("/alerts").json()["alerts"] if item["trace_id"] == trace_id)
        assert alert["status"] == "OPEN"
        with monkeypatch.context() as failure_patch:
            def fail_alert_audit(*args, **kwargs):
                if kwargs.get("action") == "ALERT_STATUS_UPDATED":
                    raise HTTPException(status_code=503, detail="Audit storage unavailable")

            failure_patch.setattr(api_main, "audit", fail_alert_audit)
            failed_update = client.patch(
                f"/alerts/{alert['id']}", json={"status": "INVESTIGATING"}, headers=headers
            )
            assert failed_update.status_code == 503
        assert api_main.alert_database.get_alert_by_id(alert["id"])["status"] == "OPEN"
        rolled_back_status_audit = [
            row for row in api_main.system_database.get_audit_logs()["audit_log"]
            if row["action"] == "ALERT_STATUS_UPDATED" and row["target"] == str(alert["id"])
        ]
        assert rolled_back_status_audit == []
        investigating = client.patch(f"/alerts/{alert['id']}", json={"status": "INVESTIGATING"}, headers=headers)
        assert investigating.status_code == 200
        assert investigating.json()["status"] == "INVESTIGATING"
        resolved = client.patch(f"/alerts/{alert['id']}", json={"status": "RESOLVED"}, headers=headers)
        assert resolved.status_code == 200
        assert resolved.json()["status"] == "RESOLVED"
        audit_rows = api_main.system_database.get_audit_logs()["audit_log"]
        transitions = [
            row["detail"] for row in reversed(audit_rows)
            if row["action"] == "ALERT_STATUS_UPDATED" and row["target"] == str(alert["id"])
        ]
        assert transitions == [
            "Alert status transition OPEN -> INVESTIGATING",
            "Alert status transition INVESTIGATING -> RESOLVED",
        ]
        history_response = client.get(f"/alerts/{alert['id']}/history")
        assert history_response.status_code == 200
        history = history_response.json()
        assert history["integrity_verified"] is True
        assert [entry["detail"] for entry in history["history"]] == transitions
        assert all(entry["actor"] == username for entry in history["history"])
        assert history["count"] == 2

        with monkeypatch.context() as invalid_integrity_patch:
            invalid_integrity_patch.setattr(
                api_main,
                "verify_audit_chain",
                lambda: {"valid": False, "status": "INVALID"},
            )
            unavailable_history = client.get(f"/alerts/{alert['id']}/history")
            assert unavailable_history.status_code == 503


def test_concurrent_authenticated_file_requests_share_stable_decoy_and_cleanup(analyst_file_context, monkeypatch):
    client, username, filename, original, headers = analyst_file_context
    generated_paths = []
    path_lock = threading.Lock()
    generator = api_main.deception_engine.generate_decoy

    def capture_output(source_path):
        path, trace_id = generator(source_path)
        with path_lock:
            generated_paths.append(path)
        return path, trace_id

    monkeypatch.setattr(
        api_main.policy_engine,
        "evaluate",
        lambda *_args, **_kwargs: {
            "response_mode": "DECOY",
            "policy": "CONCURRENT_TEST",
            "reason": "Force independent generated artifacts for this test.",
        },
    )
    monkeypatch.setattr(api_main.deception_engine, "generate_decoy", capture_output)
    # Bypass auto-sandbox side effect inside this concurrency cache test so all 4 threads evaluate DECOY caching
    monkeypatch.setattr(api_main.system_database, "set_user_sandboxed", lambda *_args, **_kwargs: None)
    api_main.system_database.increment_decoy_observation_count(username)
    api_main.system_database.increment_decoy_observation_count(username)

    def request_file(_index):
        return client.post("/files/access", json={"filename": filename}, headers=headers)

    with ThreadPoolExecutor(max_workers=4) as executor:
        responses = list(executor.map(request_file, range(4)))

    assert all(response.status_code == 200 for response in responses)
    trace_ids = [response.headers["X-ADCS-Trace-ID"] for response in responses]
    assert len(set(trace_ids)) == 1
    assert all(trace_id.encode() not in response.content for trace_id, response in zip(trace_ids, responses))
    assert all(trace_id not in response.headers.get("content-disposition", "") for trace_id, response in zip(trace_ids, responses))
    assert len({response.content for response in responses}) == 1
    assert all(response.content != original for response in responses)
    assert 1 <= len(generated_paths) <= 4
    assert len(set(generated_paths)) == len(generated_paths)
    assert all(not path.exists() for path in generated_paths)

    request_events = [
        event for event in api_main.behavior_database.get_all_events()
        if event["username"] == username and event["filename"] == filename and event["trace_id"] in trace_ids
    ]
    assert len(request_events) == 4
    assert len({event["request_id"] for event in request_events}) == 4
    assert {event["trace_id"] for event in request_events} == set(trace_ids)


def test_decoy_is_stable_per_user_and_source_file(monkeypatch):
    filename = f"shared-resource-{os.getpid()}.txt"
    source_path = Path(os.environ["ADCS_ORIGINALS_PATH"]) / filename
    source_path.write_text("Name: Alex Example\nSalary: 92000\n", encoding="utf-8")
    api_main.system_database.add_file(
        filename,
        "IT",
        0.9,
        "TXT",
        access_scope="ALL",
    )
    modes = iter(("DECOY", "DECOY", "DECOY"))
    monkeypatch.setattr(
        api_main.policy_engine,
        "evaluate",
        lambda *_args, **_kwargs: {
            "response_mode": next(modes),
            "policy": "STABLE_DECOY_TEST",
            "reason": "Exercise per-user decoy reuse.",
        },
    )
    monkeypatch.setattr(api_main.system_database, "set_user_sandboxed", lambda *_args, **_kwargs: None)

    clients = []
    usernames = [f"stable_decoy_{uuid.uuid4().hex[:10]}" for _ in range(2)]
    for username in usernames:
        create_user_with_credentials(
            username,
            "USER",
            "IT",
            "test-device",
            "test-location",
            "Stable-Decoy-Test-Password-27!",
        )
        api_main.system_database.increment_decoy_observation_count(username)
        api_main.system_database.increment_decoy_observation_count(username)
        client = TestClient(app)
        login = client.post(
            "/auth/login",
            json={
                "username": username,
                "password": "Stable-Decoy-Test-Password-27!",
            },
        )
        assert login.status_code == 200
        clients.append((client, {"X-ADCS-CSRF": client.get("/auth/csrf").json()["csrf_token"]}))

    first = clients[0][0].post(
        "/files/access",
        json={"filename": filename},
        headers=clients[0][1],
    )
    other_user = clients[1][0].post(
        "/files/access",
        json={"filename": filename},
        headers=clients[1][1],
    )
    repeated = clients[0][0].post(
        "/files/access",
        json={"filename": filename},
        headers=clients[0][1],
    )

    assert first.status_code == other_user.status_code == repeated.status_code == 200, (
        first.text,
        other_user.text,
        repeated.text,
    )
    assert first.content == repeated.content
    assert first.content != other_user.content
    events = [
        event for event in api_main.behavior_database.get_all_events()
        if event["filename"] == filename and event["username"] in usernames
    ]
    first_user_events = [event for event in events if event["username"] == usernames[0]]
    second_user_events = [event for event in events if event["username"] == usernames[1]]
    assert len(first_user_events) == 2
    assert len({event["trace_id"] for event in first_user_events}) == 1
    assert len({event["request_id"] for event in first_user_events}) == 2
    assert len(second_user_events) == 1
    assert first_user_events[0]["trace_id"] != second_user_events[0]["trace_id"]
