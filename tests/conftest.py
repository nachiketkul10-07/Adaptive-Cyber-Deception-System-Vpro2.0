"""Keep API tests isolated from both preserved project databases."""

import os
from pathlib import Path
import shutil
import tempfile
import uuid

import pytest


_test_root = Path(tempfile.mkdtemp(prefix=".adcs-pytest-", dir=Path(__file__).resolve().parents[1]))
(_test_root / "data" / "originals").mkdir(parents=True)
(_test_root / "data" / "decoys").mkdir(parents=True)
os.environ["ADCS_ORIGINALS_PATH"] = str(_test_root / "data" / "originals")
os.environ["ADCS_DECOYS_PATH"] = str(_test_root / "data" / "decoys")
os.environ["ADCS_DB_PATH"] = str(_test_root / "data" / "pytest-adcs.db")
os.environ["ADCS_SECRET_KEY"] = "test-only-secret-key-32-bytes-minimum"
os.environ["ADCS_ENV"] = "test"
os.environ["ADCS_COOKIE_SECURE"] = "false"
os.environ["ADCS_REQUIRE_MFA_ADMIN"] = "true"
os.environ["ADCS_ALLOWED_ORIGINS"] = "http://localhost:5173,http://testserver"


@pytest.fixture(autouse=True)
def reset_persisted_test_policy():
    # Settings intentionally persist in SQLite; reset them between tests so a
    # policy-mutation test cannot influence later request-path assertions.
    from adcs.api.main import system_database

    system_database.update_settings({
        "risk_threshold_moderate": {"value": 0.40, "category": "risk"},
        "risk_threshold_high": {"value": 0.70, "category": "risk"},
        "suspicious_anomaly_threshold": {"value": 0.95, "category": "behavior"},
        "high_anomaly_threshold": {"value": 0.99, "category": "behavior"},
    })


def pytest_sessionfinish(session, exitstatus):
    # Test databases and sample files contain test identities; remove this
    # disposable tree after every run and never touch project databases.
    shutil.rmtree(_test_root, ignore_errors=True)


@pytest.fixture
def admin_context():
    from fastapi.testclient import TestClient
    import pyotp
    from adcs.api.main import app
    from adcs.api.auth import create_user_with_credentials, decrypt_totp_secret, get_session

    username = f"test_admin_{uuid.uuid4().hex[:10]}"
    password = "Test-Only-Password-42!"
    create_user_with_credentials(username, "ADMIN", "IT", "test-device", "test-location", password)
    client = TestClient(app)

    login = client.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200
    assert login.json()["status"] == "mfa-enrollment-required"
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    enroll = client.post("/auth/mfa/enroll", headers={"X-ADCS-CSRF": csrf})
    assert enroll.status_code == 200
    session = get_session(client.cookies.get("adcs_session"))
    secret = decrypt_totp_secret(session["pending_mfa_secret_encrypted"])
    confirm = client.post(
        "/auth/mfa/confirm",
        json={"code": pyotp.TOTP(secret).now()},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert confirm.status_code == 200
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    step_up = client.post(
        "/auth/step-up",
        json={"password": password},
        headers={"X-ADCS-CSRF": csrf},
    )
    assert step_up.status_code == 200
    return client, username, password, {"X-ADCS-CSRF": csrf}


@pytest.fixture
def analyst_file_context():
    from fastapi.testclient import TestClient
    from adcs.api.main import app, system_database
    from adcs.api.auth import create_user_with_credentials

    username = f"test_analyst_{uuid.uuid4().hex[:10]}"
    password = "Test-Only-Password-42!"
    filename = f"demo-{uuid.uuid4().hex[:8]}.txt"
    source_path = _test_root / "data" / "originals" / filename
    source_path.write_text("Prototype access record with a harmless sample value.\n", encoding="utf-8")
    content = source_path.read_bytes()
    system_database.add_file(filename, "IT", 0.2, "TXT", access_scope=f"USER:{username}")
    create_user_with_credentials(username, "ANALYST", "IT", "analyst-device", "test-location", password)
    client = TestClient(app)
    login = client.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200 and login.json()["status"] == "authenticated"
    csrf = client.get("/auth/csrf").json()["csrf_token"]
    return client, username, filename, content, {"X-ADCS-CSRF": csrf}


@pytest.fixture
def user_context():
    from fastapi.testclient import TestClient
    from adcs.api.main import app
    from adcs.api.auth import create_user_with_credentials

    username = f"test_user_{uuid.uuid4().hex[:10]}"
    password = "Test-Only-Password-42!"
    create_user_with_credentials(username, "USER", "IT", "user-device", "test-location", password)
    client = TestClient(app)
    login = client.post("/auth/login", json={"username": username, "password": password})
    assert login.status_code == 200 and login.json()["status"] == "authenticated"
    return client, username, password

