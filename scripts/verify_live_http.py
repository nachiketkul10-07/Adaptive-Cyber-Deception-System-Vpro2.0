"""Disposable loopback integration check; never points at project databases."""

import http.cookiejar
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

import pyotp


ROOT = Path(__file__).resolve().parents[1]
SCRATCH = ROOT / ".adcs-local" / ("live-http-" + uuid.uuid4().hex[:10])
ORIGINALS = SCRATCH / "originals"
DB_PATH = SCRATCH / "isolated.sqlite"
SECRET = "isolated-live-http-test-secret-key-2026"
USERNAME = "livecheck-" + uuid.uuid4().hex[:8]
SENSITIVE_USERNAME = "sensitivecheck-" + uuid.uuid4().hex[:8]
ADMIN_USERNAME = "admincheck-" + uuid.uuid4().hex[:8]
ANALYST_USERNAME = "analystcheck-" + uuid.uuid4().hex[:8]
PASSWORD = "Test-Only-Password-42!"
ADMIN_PASSWORD = "Test-Only-Admin-Password-42!"
FILENAME = "http-proof.txt"
SOURCE = b"Isolated ADCS HTTP pipeline proof.\n"
SENSITIVE_FILENAME = "sensitive-proof.txt"
SENSITIVE_SOURCE = (
    b"Synthetic restricted record.\n"
    b"Employee: Alex Example\n"
    b"Salary: 50000\n"
)
DENIED_FILENAME = "out-of-scope.txt"


def main():
    SCRATCH.mkdir(parents=True)
    ORIGINALS.mkdir()
    (ORIGINALS / FILENAME).write_bytes(SOURCE)
    (ORIGINALS / SENSITIVE_FILENAME).write_bytes(SENSITIVE_SOURCE)
    (ORIGINALS / DENIED_FILENAME).write_bytes(b"Out-of-scope sample.\n")
    env = os.environ.copy()
    env.update({
        "ADCS_DB_PATH": str(DB_PATH),
        "ADCS_ORIGINALS_PATH": str(ORIGINALS),
        "ADCS_SECRET_KEY": SECRET,
        "ADCS_ENV": "test",
        "ADCS_COOKIE_SECURE": "false",
        "ADCS_REQUIRE_MFA_ADMIN": "true",
        "ADCS_ALLOWED_ORIGINS": "http://127.0.0.1",
    })
    os.environ.update({key: env[key] for key in (
        "ADCS_DB_PATH", "ADCS_ORIGINALS_PATH", "ADCS_SECRET_KEY", "ADCS_ENV",
        "ADCS_COOKIE_SECURE", "ADCS_REQUIRE_MFA_ADMIN", "ADCS_ALLOWED_ORIGINS",
    )})
    sys.path.insert(0, str(ROOT / "src"))
    server = None
    try:
        from adcs.api.main import system_database
        from adcs.api.auth import create_user_with_credentials

        system_database.add_file(FILENAME, "IT", 0.1, "TXT", "ALL", "ENABLED")
        system_database.add_file(SENSITIVE_FILENAME, "IT", 0.9, "TXT", "ALL", "ENABLED")
        system_database.add_file(DENIED_FILENAME, "IT", 0.1, "TXT", "USER:someone-else", "ENABLED")
        create_user_with_credentials(
            USERNAME, "USER", "IT", "registered-device", "Corporate HQ", PASSWORD,
        )
        create_user_with_credentials(
            SENSITIVE_USERNAME, "USER", "IT", "sensitive-device", "Corporate HQ", PASSWORD,
        )
        create_user_with_credentials(
            ADMIN_USERNAME, "ADMIN", "IT", "admin-device", "Corporate HQ", ADMIN_PASSWORD,
        )
        create_user_with_credentials(
            ANALYST_USERNAME, "ANALYST", "IT", "analyst-device", "Corporate HQ", PASSWORD,
        )
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
        probe.close()
        server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "adcs.api.main:app", "--host", "127.0.0.1",
             "--port", str(port), "--log-level", "warning"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        base = f"http://127.0.0.1:{port}"
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        )

        def request(path, method="GET", body=None, headers=None, client=None):
            data = None if body is None else json.dumps(body).encode()
            req = urllib.request.Request(
                base + path, data=data, method=method, headers=headers or {},
            )
            try:
                response = (client or opener).open(req, timeout=3)
                return response.status, response.headers, response.read()
            except urllib.error.HTTPError as error:
                return error.code, error.headers, error.read()

        deadline = time.time() + 15
        while True:
            if server.poll() is not None:
                raise RuntimeError("Uvicorn exited before health check")
            try:
                status, headers, body = request("/health")
                if status == 200:
                    break
            except OSError:
                if time.time() >= deadline:
                    raise RuntimeError("HTTP health check timed out")
                time.sleep(0.2)
        assert json.loads(body)["status"] == "ok"
        assert headers.get("Cache-Control") == "no-store"

        status, _, body = request(
            "/auth/login", "POST", {
                "username": USERNAME,
                "password": PASSWORD,
                "location_consent": True,
                "location_context": {
                    "latitude": 43.6532,
                    "longitude": -79.3832,
                    "accuracy_meters": 70,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                },
            },
            {"Content-Type": "application/json"},
        )
        assert status == 200 and json.loads(body)["status"] == "authenticated"
        status, _, body = request("/auth/me")
        assert status == 200 and json.loads(body)["role"] == "USER"
        status, _, _ = request("/users")
        assert status == 403, "USER role unexpectedly accessed admin route"
        status, _, _ = request("/users/login-locations")
        assert status == 403, "USER role unexpectedly accessed login-location telemetry"
        status, _, body = request("/files")
        assert status == 200
        listed_files = [item["filename"] for item in json.loads(body)["files"]]
        assert FILENAME in listed_files and SENSITIVE_FILENAME in listed_files
        assert DENIED_FILENAME not in listed_files

        status, _, body = request("/auth/csrf")
        csrf = json.loads(body)["csrf_token"]
        status, _, denial_body = request(
            "/files/access", "POST", {"filename": DENIED_FILENAME},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 404 and b"unavailable" in denial_body.lower()
        connection = sqlite3.connect(DB_PATH)
        try:
            denied_event_count = connection.execute(
                "SELECT COUNT(*) FROM access_events WHERE filename=?", (DENIED_FILENAME,),
            ).fetchone()[0]
        finally:
            connection.close()
        assert denied_event_count == 0, "Denied resource request created an access-decision event"

        status, _, body = request("/auth/csrf")
        assert status == 200
        csrf = json.loads(body)["csrf_token"]
        status, response_headers, delivered = request(
            "/files/access", "POST",
            {"filename": FILENAME, "username": "forged-identity", "device": "forged-device"},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 200, delivered[:300]
        assert delivered == SOURCE, "ORIGINAL response did not match source bytes"
        assert response_headers.get("Cache-Control") == "no-store"
        assert response_headers.get("X-Content-Type-Options") == "nosniff"
        assert response_headers.get("Content-Disposition", "").startswith("attachment;")
        assert not any(name.lower().startswith("x-adcs-") for name in response_headers)
        connection = sqlite3.connect(DB_PATH)
        try:
            event = connection.execute(
                """SELECT username, device, response_mode, request_id
                   FROM access_events WHERE filename=? ORDER BY id DESC LIMIT 1""",
                (FILENAME,),
            ).fetchone()
        finally:
            connection.close()
        assert event and event[:3] == (USERNAME, "registered-device", "ORIGINAL") and event[3]

        low_opener = opener
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        )
        status, _, body = request(
            "/auth/login", "POST",
            {"username": SENSITIVE_USERNAME, "password": PASSWORD},
            {"Content-Type": "application/json"},
        )
        assert status == 200 and json.loads(body)["status"] == "authenticated"

        def access_sensitive():
            status, _, csrf_body = request("/auth/csrf")
            assert status == 200
            token = json.loads(csrf_body)["csrf_token"]
            return request(
                "/files/access", "POST", {"filename": SENSITIVE_FILENAME},
                {"Content-Type": "application/json", "X-ADCS-CSRF": token},
            )

        status, modified_headers, modified_bytes = access_sensitive()
        assert status == 200 and modified_bytes != SENSITIVE_SOURCE
        assert b"[REDACTED]" in modified_bytes
        assert b"Salary: 50000" not in modified_bytes
        assert modified_headers.get("Cache-Control") == "no-store"

        for _ in range(3):
            status, _, original_bytes = access_sensitive()
            assert status == 200 and original_bytes == SENSITIVE_SOURCE

        status, decoy_headers, decoy_bytes = access_sensitive()
        assert status == 200 and decoy_bytes != SENSITIVE_SOURCE
        assert b"ADCS SECURITY METADATA" in decoy_bytes
        assert decoy_headers.get("X-Content-Type-Options") == "nosniff"

        connection = sqlite3.connect(DB_PATH)
        try:
            sensitive_events = connection.execute(
                """SELECT username, device, response_mode, request_id, trace_id, policy_name, id
                   FROM access_events WHERE filename=? ORDER BY id""",
                (SENSITIVE_FILENAME,),
            ).fetchall()
            traces = connection.execute(
                """SELECT trace_id, original_filename, response_mode
                   FROM trace_records WHERE original_filename=? ORDER BY id""",
                (SENSITIVE_FILENAME,),
            ).fetchall()
        finally:
            connection.close()
        assert [row[2] for row in sensitive_events] == [
            "MODIFIED", "ORIGINAL", "ORIGINAL", "ORIGINAL", "DECOY",
        ], sensitive_events
        assert sensitive_events[0][5] == "SENSITIVE_FIRST_ACCESS"
        assert sensitive_events[-1][5] == "SENSITIVE_REPEATED_ACCESS"
        assert all(row[0] == SENSITIVE_USERNAME and row[1] == "sensitive-device" for row in sensitive_events)
        request_ids = [row[3] for row in sensitive_events]
        assert all(request_ids) and len(set(request_ids)) == len(request_ids)
        trace_events = [row for row in sensitive_events if row[2] in {"MODIFIED", "DECOY"}]
        assert all(row[4] for row in trace_events)
        assert len({row[4] for row in trace_events}) == 2
        assert [(row[0], row[1], row[2]) for row in traces] == [
            (trace_events[0][4], SENSITIVE_FILENAME, "MODIFIED"),
            (trace_events[1][4], SENSITIVE_FILENAME, "DECOY"),
        ]

        connection = sqlite3.connect(DB_PATH)
        try:
            trust_before_feedback = connection.execute(
                "SELECT trust_value FROM user_trust WHERE username=?",
                (SENSITIVE_USERNAME,),
            ).fetchone()[0]
        finally:
            connection.close()
        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        )
        status, _, body = request(
            "/auth/login", "POST",
            {"username": ANALYST_USERNAME, "password": PASSWORD},
            {"Content-Type": "application/json"},
        )
        assert status == 200 and json.loads(body)["status"] == "authenticated"
        status, _, body = request("/auth/csrf")
        csrf = json.loads(body)["csrf_token"]
        feedback_payload = {
            "username": SENSITIVE_USERNAME,
            "feedback_type": "MANUAL_SUSPICIOUS",
            "event_id": sensitive_events[0][6],
            "details": "Synthetic HTTP verification label.",
        }
        status, _, feedback_body = request(
            "/feedback", "POST", feedback_payload,
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 200
        feedback_result = json.loads(feedback_body)["feedback"]
        assert feedback_result["feedback_type"] == "MANUAL_SUSPICIOUS"
        assert feedback_result["new_trust"] < feedback_result["old_trust"]
        connection = sqlite3.connect(DB_PATH)
        try:
            feedback_row = connection.execute(
                "SELECT username, feedback_type, event_id FROM feedback_records WHERE id=?",
                (feedback_result["feedback_id"],),
            ).fetchone()
            trust_after_feedback = connection.execute(
                "SELECT trust_value FROM user_trust WHERE username=?",
                (SENSITIVE_USERNAME,),
            ).fetchone()[0]
        finally:
            connection.close()
        assert feedback_row == (
            SENSITIVE_USERNAME, "MANUAL_SUSPICIOUS", sensitive_events[0][6],
        )
        assert trust_after_feedback < trust_before_feedback
        status, _, _ = request(
            "/feedback", "POST", feedback_payload,
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 400, "Duplicate analyst feedback was accepted"
        conflicting_payload = {**feedback_payload, "feedback_type": "MANUAL_NORMAL"}
        status, _, _ = request(
            "/feedback", "POST", conflicting_payload,
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 400, "A conflicting analyst assessment was accepted for one event"

        opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        )
        status, login_headers, body = request(
            "/auth/login", "POST",
            {"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD},
            {"Content-Type": "application/json"},
        )
        assert status == 200 and json.loads(body)["status"] == "mfa-enrollment-required"
        old_cookie = login_headers.get("Set-Cookie", "").split(";", 1)[0]
        assert old_cookie.startswith("adcs_session=")
        status, _, body = request("/auth/csrf")
        csrf = json.loads(body)["csrf_token"]
        status, _, _ = request(
            "/settings", "PATCH", {"settings": {"risk_threshold_moderate": 0.41}},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 403, "Admin settings changed before MFA enrollment"
        status, enroll_headers, enroll_body = request(
            "/auth/mfa/enroll", "POST", {},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 200 and enroll_headers.get("Cache-Control") == "no-store"
        totp = pyotp.TOTP(json.loads(enroll_body)["secret"])
        status, _, body = request(
            "/auth/mfa/confirm", "POST", {"code": totp.now()},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 200 and json.loads(body)["user"]["mfaVerified"] is True
        status, _, body = request("/auth/me")
        assert status == 200 and json.loads(body)["role"] == "ADMIN"
        status, _, body = request("/users/login-locations")
        assert status == 200
        location = next(
            item for item in json.loads(body)["locations"]
            if item["username"] == USERNAME
        )
        assert location["latitude"] == 43.6532
        assert location["longitude"] == -79.3832
        assert location["suspicious"] is False
        status, _, body = request("/settings")
        assert status == 200
        status, _, _ = request(
            "/auth/me", headers={"Cookie": old_cookie}, client=urllib.request.build_opener(),
        )
        assert status == 401, "MFA enrollment did not invalidate the pre-enrollment session"

        status, _, body = request("/auth/csrf")
        csrf = json.loads(body)["csrf_token"]
        status, _, _ = request(
            "/settings", "PATCH", {"settings": {"risk_threshold_moderate": 0.41}},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 403, "Settings mutation succeeded without admin step-up"
        status, _, _ = request(
            "/auth/step-up", "POST", {"code": totp.now()},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 200
        status, _, body = request(
            "/settings", "PATCH", {"settings": {"risk_threshold_moderate": 0.41}},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 200
        assert float(json.loads(body)["settings"]["risk_threshold_moderate"]["value"]) == 0.41
        status, _, body = request("/settings")
        assert status == 200
        assert float(json.loads(body)["settings"]["risk_threshold_moderate"]["value"]) == 0.41
        status, _, body = request("/audit-log")
        assert status == 200 and json.loads(body)["integrity"]["status"] == "VALID"

        status, _, body = request("/auth/csrf")
        csrf = json.loads(body)["csrf_token"]
        status, _, delivered = request(
            "/files/access", "POST", {"filename": FILENAME},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 200 and delivered == SOURCE
        connection = sqlite3.connect(DB_PATH)
        try:
            event_snapshot = connection.execute(
                "SELECT feature_snapshot FROM access_events WHERE username=? AND filename=? ORDER BY id DESC LIMIT 1",
                (ADMIN_USERNAME, FILENAME),
            ).fetchone()
        finally:
            connection.close()
        assert event_snapshot
        assert float(json.loads(event_snapshot[0])["policy_thresholds"]["risk_threshold_moderate"]) == 0.41

        opener = low_opener
        status, _, body = request("/auth/csrf")
        csrf = json.loads(body)["csrf_token"]
        status, _, _ = request(
            "/auth/logout", "POST", {},
            {"Content-Type": "application/json", "X-ADCS-CSRF": csrf},
        )
        assert status == 204
        status, _, _ = request("/auth/me")
        assert status == 401, "Logout did not invalidate the server-side session"

        status, _, body = request(
            "/auth/login", "POST", {"username": USERNAME, "password": PASSWORD},
            {"Content-Type": "application/json"},
        )
        assert status == 200
        connection = sqlite3.connect(DB_PATH)
        try:
            connection.execute("UPDATE users SET account_status=NULL WHERE username=?", (USERNAME,))
            connection.commit()
        finally:
            connection.close()
        status, _, _ = request("/auth/me")
        assert status == 403, "Existing session remained usable after persisted status became NULL"
        print("LIVE_HTTP_RESULT=PASS")
        print("Verified: USER/session/RBAC/resource denial; consented login-location persistence and ADMIN-only retrieval; ORIGINAL/MODIFIED/DECOY delivery and trace persistence; analyst feedback persistence/trust effect/duplicate and conflicting-assessment rejection; ADMIN MFA/session rotation/step-up settings/audit integrity; CSRF logout, NULL-status denial, and private-response headers.")
        print("Database was isolated under .adcs-local; project databases were not selected.")
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
        shutil.rmtree(SCRATCH)


if __name__ == "__main__":
    main()
