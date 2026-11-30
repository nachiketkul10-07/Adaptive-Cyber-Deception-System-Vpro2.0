from fastapi.testclient import TestClient

from adcs.api.main import app


def test_unauthenticated_requests_are_blocked():
    client = TestClient(app)
    for path in ("/access-events", "/stats", "/users", "/settings", "/audit-log", "/alerts/1/history"):
        assert client.get(path).status_code == 401


def test_user_role_is_limited_to_user_workflows(user_context):
    client, username, _ = user_context
    assert client.get("/files").status_code == 200
    events = client.get("/access-events")
    assert events.status_code == 200
    assert all(event["username"] == username for event in events.json()["events"])
    for path in ("/stats", "/users", "/settings", "/traces", "/audit-log", "/alerts/1/history"):
        assert client.get(path).status_code == 403


def test_analyst_cannot_use_admin_only_routes(analyst_file_context):
    client, _, _, _, _ = analyst_file_context
    assert client.get("/stats").status_code == 200
    for path in ("/users", "/settings", "/audit-log"):
        assert client.get(path).status_code == 403


def test_cookie_authenticated_mutations_require_csrf_and_trusted_origin(user_context):
    client, _, _ = user_context
    assert client.post("/auth/logout").status_code == 403
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    rejected = client.post(
        "/auth/logout",
        headers={"X-ADCS-CSRF": csrf, "Origin": "https://untrusted.example"},
    )
    assert rejected.status_code == 403
    assert client.get("/auth/me").status_code == 200
