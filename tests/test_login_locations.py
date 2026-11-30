"""Consent-based location telemetry and admin review alert regressions."""

import datetime
import hashlib
import json
import sqlite3
import uuid

from adcs.api.auth import (
    DB_PATH,
    _get_fernet,
    _promote_login_location,
    _raise_location_review_alert,
    verify_audit_chain,
)


def _insert_location(username, latitude, longitude, captured_at, *, accuracy=100, verified=True):
    session_hash = hashlib.sha256(uuid.uuid4().bytes).hexdigest()
    encrypted = _get_fernet().encrypt(
        json.dumps({"latitude": latitude, "longitude": longitude}).encode()
    ).decode()
    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute(
            """INSERT INTO login_location_events
               (username, session_id_hash, location_encrypted, accuracy_meters,
                client_timestamp, captured_at, mfa_verified, source)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'BROWSER_REPORTED_UNVERIFIED')""",
            (username, session_hash, encrypted, accuracy, captured_at.isoformat(),
             captured_at.isoformat(), int(verified)),
        )
        return cursor.lastrowid, session_hash


def test_rapid_mfa_verified_location_jump_creates_deduplicated_review_alert():
    from adcs.api.main import alert_database

    username = f"location_jump_{uuid.uuid4().hex[:8]}"
    now = datetime.datetime.now(datetime.timezone.utc)
    prior_id, _ = _insert_location(username, 10.0, 77.0, now - datetime.timedelta(hours=2))
    current_id, _ = _insert_location(username, 30.0, 77.0, now)

    _raise_location_review_alert(username, current_id)
    _raise_location_review_alert(username, current_id)

    alert = alert_database.get_alert_by_trace_id(f"login-location-{current_id}")
    assert alert is not None
    assert alert["alert_type"] == "SUSPICIOUS_LOGIN_LOCATION"
    assert alert["username"] == username
    assert alert["severity"] == "HIGH"
    assert alert["status"] == "OPEN"
    assert alert["trace_id"] == f"login-location-{current_id}"
    assert current_id > prior_id
    assert verify_audit_chain()["valid"] is True
    with sqlite3.connect(DB_PATH) as connection:
        audit_row = connection.execute(
            "SELECT action FROM audit_log WHERE target = ? ORDER BY id DESC LIMIT 1",
            (username,),
        ).fetchone()
    assert audit_row == ("SUSPICIOUS_LOGIN_LOCATION_ALERT_CREATED",)


def test_location_jump_alert_ignores_slow_imprecise_and_mfa_pending_events():
    from adcs.api.main import alert_database

    username = f"location_control_{uuid.uuid4().hex[:8]}"
    now = datetime.datetime.now(datetime.timezone.utc)
    prior_id, _ = _insert_location(username, 10.0, 77.0, now - datetime.timedelta(hours=4))
    slow_id, _ = _insert_location(username, 30.0, 77.0, now)
    _raise_location_review_alert(username, slow_id)
    assert alert_database.get_alert_by_trace_id(f"login-location-{slow_id}") is None

    imprecise_user = f"location_imprecise_{uuid.uuid4().hex[:8]}"
    _insert_location(imprecise_user, 10.0, 77.0, now - datetime.timedelta(hours=1))
    imprecise_id, _ = _insert_location(
        imprecise_user, 30.0, 77.0, now, accuracy=10_001
    )
    _raise_location_review_alert(username, imprecise_id)
    assert alert_database.get_alert_by_trace_id(f"login-location-{imprecise_id}") is None

    pending_user = f"location_pending_{uuid.uuid4().hex[:8]}"
    pending_prior_id, _ = _insert_location(
        pending_user, 10.0, 77.0, now - datetime.timedelta(hours=2)
    )
    pending_id, _ = _insert_location(
        pending_user, 30.0, 77.0, now, verified=False
    )
    _raise_location_review_alert(pending_user, pending_id)
    assert alert_database.get_alert_by_trace_id(f"login-location-{pending_id}") is None

    # MFA completion promotes the pending row and only then evaluates it.
    # The helper accepts raw session tokens; use test-only tokens here.
    old_token = "pending-location-token"
    old_hash = hashlib.sha256(old_token.encode()).hexdigest()
    new_token = "verified-location-token"
    connection = sqlite3.connect(DB_PATH)
    connection.execute(
        "UPDATE login_location_events SET session_id_hash = ? WHERE id = ?",
        (old_hash, pending_id),
    )
    connection.commit()
    connection.close()
    _promote_login_location(old_token, new_token, pending_user)
    assert alert_database.get_alert_by_trace_id(f"login-location-{pending_id}") is not None
    assert prior_id > 0 and pending_prior_id > 0


def test_admin_can_read_latest_consented_location_but_user_cannot(admin_context, user_context):
    admin, admin_username, _, _ = admin_context
    user_client, user_username, _ = user_context
    now = datetime.datetime.now(datetime.timezone.utc)
    event_id, _ = _insert_location(admin_username, 43.6532, -79.3832, now)

    response = admin.get("/users/login-locations")
    assert response.status_code == 200
    location = next(row for row in response.json()["locations"] if row["username"] == admin_username)
    assert location["event_id"] == event_id
    assert location["latitude"] == 43.6532
    assert location["longitude"] == -79.3832
    assert location["source"] == "BROWSER_REPORTED_UNVERIFIED"
    assert location["suspicious"] is False

    assert user_client.get("/users/login-locations").status_code == 403
    assert user_client.get("/users").status_code == 403
    assert user_username != admin_username
