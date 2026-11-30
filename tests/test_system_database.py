import sqlite3
import uuid

import pytest

from fastapi import HTTPException
from starlette.requests import Request

from adcs.api import auth
from adcs.storage.system_database import SystemDatabase


def test_admin_user_projections_fail_closed_for_invalid_account_status(tmp_path):
    database_path = tmp_path / "system-database.db"
    database = SystemDatabase(database_path=str(database_path))
    null_status_id = database.add_user("null-status", "USER", "IT")
    unknown_status_id = database.add_user("unknown-status", "USER", "IT")

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "UPDATE users SET account_status = NULL WHERE id = ?",
            (null_status_id,),
        )
        connection.execute(
            "UPDATE users SET account_status = ? WHERE id = ?",
            ("SUSPENDED_LEGACY", unknown_status_id),
        )

    listed = {user["id"]: user for user in database.get_users()}

    assert listed[null_status_id]["account_status"] == "DISABLED"
    assert listed[unknown_status_id]["account_status"] == "DISABLED"
    assert database.get_user_by_id(null_status_id)["account_status"] == "DISABLED"
    assert database.get_user_by_id(unknown_status_id)["account_status"] == "DISABLED"


@pytest.mark.parametrize("invalid_status", [None, "SUSPENDED_LEGACY"])
def test_login_and_existing_session_deny_invalid_persisted_account_status(invalid_status):
    username = f"status-denial-{uuid.uuid4().hex[:10]}"
    password = "Test-Only-Password-42!"
    auth.create_user_with_credentials(
        username, "USER", "IT", "test-device", "test-location", password,
    )
    token = auth.create_session(username)

    with sqlite3.connect(auth.DB_PATH) as connection:
        connection.execute(
            "UPDATE users SET account_status = ? WHERE username = ?",
            (invalid_status, username),
        )

    with pytest.raises(HTTPException) as login_error:
        auth.attempt_login(username, password)
    assert login_error.value.status_code == 403

    request = Request({
        "type": "http",
        "headers": [(b"cookie", f"adcs_session={token}".encode("ascii"))],
    })
    with pytest.raises(HTTPException) as session_error:
        auth._resolve_session(request)
    assert session_error.value.status_code == 403
