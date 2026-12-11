import os
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path

import pytest
from starlette.requests import Request

from adcs.api import main as api_main
from adcs.api.auth import create_user_with_credentials, get_user_by_username
from adcs.api.main import FileAccessRequest
from adcs.models.access_event import AccessEvent
from adcs.storage.behavior_database import BehaviorDatabase
from adcs.trust.trust_database import TrustDatabase
from adcs.trust.trust_engine import TrustEngine


def test_access_handler_persists_risk_and_uses_updated_trust_next_request(monkeypatch):
    username = "route_trust_fixture"
    filename = f"{username}.txt"
    create_user_with_credentials(
        username, "USER", "IT", "registered-device", "test-location",
        "Route-Test-Password-42!",
    )
    originals = Path(os.environ["ADCS_ORIGINALS_PATH"])
    source = originals / filename
    source.write_text("Harmless in-process route fixture.\n", encoding="utf-8")
    api_main.system_database.add_file(
        filename, "IT", 0.2, "TXT", access_scope=f"USER:{username}"
    )
    user = get_user_by_username(username)
    controlled_features = {
        "time_deviation": 0.0,
        "device_consistency": 0.0,
        "access_frequency": 0.0,
        "post_deception_retry": 0.0,
        "file_sensitivity": 0.2,
        "location_consistency": 0.5,
        "anomaly_score": 0.5,
        "feature_availability": {
            "time_deviation": True,
            "device_consistency": True,
            "access_frequency": True,
            "post_deception_retry": False,
            "file_sensitivity": True,
            "location_consistency": False,
            "anomaly_score": False,
        },
        "history_count": 0,
        "first_access_to_resource": False,
    }
    monkeypatch.setattr(
        api_main.feature_engine,
        "calculate_features",
        lambda *args, **kwargs: controlled_features,
    )
    request_scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/files/access",
        "raw_path": b"/files/access",
        "query_string": b"",
        "headers": [],
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 12345),
    }

    initial_trust = api_main.trust_engine.get_trust(username)
    first_response = api_main.access_file(
        FileAccessRequest(filename=filename, username="forged-user", device="forged-device"),
        Request(request_scope),
        current_user=user,
    )
    assert Path(first_response.path).resolve() == source.resolve()
    first_event = max(
        (
            item for item in api_main.behavior_database.get_all_events()
            if item["username"] == username and item["filename"] == filename
        ),
        key=lambda item: item["id"],
    )
    assert first_event["trust_value"] == initial_trust
    assert first_event["username"] == username
    assert first_event["device"] == "registered-device"
    expected_next_trust = round(
        0.8 * initial_trust + 0.2 * (1.0 - first_event["risk_score"]), 3
    )
    assert api_main.trust_engine.get_trust(username) == expected_next_trust

    second_response = api_main.access_file(
        FileAccessRequest(filename=filename, username="forged-user", device="forged-device"),
        Request(request_scope),
        current_user=user,
    )
    assert Path(second_response.path).resolve() == source.resolve()
    second_event = max(
        (
            item for item in api_main.behavior_database.get_all_events()
            if item["username"] == username and item["filename"] == filename
        ),
        key=lambda item: item["id"],
    )
    assert second_event["trust_value"] == expected_next_trust


def test_access_handler_persists_response_linked_retry_signal(monkeypatch):
    username = f"route_retry_{uuid.uuid4().hex[:10]}"
    filename = f"{username}.txt"
    create_user_with_credentials(
        username, "ANALYST", "IT", "registered-device", "test-location",
        "Route-Test-Password-42!",
    )
    originals = Path(os.environ["ADCS_ORIGINALS_PATH"])
    source = originals / filename
    original_content = "Harmless retry sequence fixture.\n"
    source.write_text(original_content, encoding="utf-8")
    api_main.system_database.add_file(
        filename, "IT", 0.2, "TXT", access_scope=f"USER:{username}"
    )
    user = get_user_by_username(username)
    request_scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": "/files/access",
        "raw_path": b"/files/access",
        "query_string": b"",
        "headers": [],
        "server": ("testserver", 80),
        "client": ("127.0.0.1", 12345),
    }
    modes = iter(("DECOY", "ORIGINAL"))
    monkeypatch.setattr(
        api_main.policy_engine,
        "evaluate",
        lambda *_args, **_kwargs: {
            "response_mode": next(modes),
            "policy": "TEST_RETRY_SEQUENCE",
            "reason": "controlled retry regression",
        },
    )
    observed_features = []
    calculate_features = api_main.feature_engine.calculate_features

    def capture_features(*args, **kwargs):
        result = calculate_features(*args, **kwargs)
        observed_features.append(result)
        return result

    monkeypatch.setattr(api_main.feature_engine, "calculate_features", capture_features)
    response_paths = []
    try:
        first_response = api_main.access_file(
            FileAccessRequest(filename=filename, username="forged", device="forged"),
            Request(request_scope), current_user=user,
        )
        response_paths.append(Path(first_response.path))
        assert first_response.headers["X-ADCS-Response-Mode"] == "MODIFIED"
        assert response_paths[0].read_text(encoding="utf-8") != original_content
        assert observed_features[0]["post_deception_retry"] == 0.0
        assert observed_features[0]["feature_availability"]["post_deception_retry"] is False

        second_response = api_main.access_file(
            FileAccessRequest(filename=filename, username="forged", device="forged"),
            Request(request_scope), current_user=user,
        )
        assert second_response.headers["X-ADCS-Response-Mode"] == "ORIGINAL"
        assert Path(second_response.path).read_text(encoding="utf-8") == original_content
        assert observed_features[1]["post_deception_retry"] == pytest.approx(1 / 3)
        assert observed_features[1]["feature_availability"]["post_deception_retry"] is True

        events = [
            event for event in api_main.behavior_database.get_all_events()
            if event["username"] == username and event["filename"] == filename
        ]
        events.sort(key=lambda event: event["id"])
        assert [event["response_mode"] for event in events] == ["MODIFIED", "ORIGINAL"]
        assert events[0]["request_id"] and events[0]["trace_id"]
        assert events[1]["request_id"] and events[1]["trace_id"] is None
        assert events[1]["feature_snapshot"]["scores"]["post_deception_retry"] == pytest.approx(1 / 3)
    finally:
        for generated_path in response_paths:
            generated_path.unlink(missing_ok=True)


def test_event_and_risk_trust_rollback_in_one_transaction(tmp_path):
    db_path = tmp_path / "event-trust-atomic.db"
    behavior_db = BehaviorDatabase(db_path=db_path)
    trust_db = TrustDatabase(database_path=db_path)
    trust_engine = TrustEngine(trust_db)
    event = AccessEvent(
        username="atomic-user",
        device="registered-device",
        filename="atomic.txt",
        timestamp=datetime(2026, 10, 20, 12, 0),
        risk_score=0.8,
        risk_level="HIGH",
        trust_value=0.5,
        request_id="req-atomic",
    )

    def update_then_fail(connection, _event_id):
        trust_engine.update_trust_from_risk(
            "atomic-user", 0.8, connection=connection
        )
        raise sqlite3.OperationalError("simulated trust persistence failure")

    with pytest.raises(sqlite3.OperationalError, match="simulated trust persistence failure"):
        behavior_db.save_event(event, transaction_hook=update_then_fail)

    assert behavior_db.get_all_events() == []
    assert trust_db.get_all_trust() == []

