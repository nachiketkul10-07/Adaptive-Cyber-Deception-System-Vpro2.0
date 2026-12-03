"""
ADCS Authentication Module
===========================
Provides:
- Secure server-side sessions (opaque, HttpOnly cookie, hash-stored)
- bcrypt password hashing
- TOTP MFA (pyotp) with Fernet-encrypted secret storage
- Login lockout (configurable via env)
- Session rotation on login/MFA
- Admin step-up
- Audit logging
- RBAC FastAPI dependencies

NEVER logs: passwords, hashes, TOTP secrets, session tokens, keys.
"""

import os
import secrets
import hashlib
import hmac
import sqlite3
import datetime
import logging
import json
import math
import threading
from urllib.parse import quote

import bcrypt
import pyotp

from cryptography.fernet import Fernet, InvalidToken

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from pathlib import Path
from adcs.storage.db_config import DATABASE_PATH


# ============================================================
# CONFIGURATION FROM ENVIRONMENT
# ============================================================

DB_PATH = DATABASE_PATH

SECRET_KEY_RAW = os.environ.get(
    "ADCS_SECRET_KEY", ""
)
APP_ENV = os.environ.get("ADCS_ENV", "development").lower()
COOKIE_SECURE = os.environ.get("ADCS_COOKIE_SECURE", "true" if APP_ENV == "production" else "false").lower() == "true"
ADMIN_MFA_REQUIRED = os.environ.get("ADCS_REQUIRE_MFA_ADMIN", "true").lower() == "true"
if APP_ENV == "production" and not ADMIN_MFA_REQUIRED:
    raise RuntimeError("Administrator MFA cannot be disabled in production.")

if len(SECRET_KEY_RAW) < 32 or SECRET_KEY_RAW == "replace-with-a-long-random-secret-before-starting":
    raise RuntimeError("Set ADCS_SECRET_KEY to a unique random value of at least 32 characters before starting ADCS.")

MAX_LOGIN_ATTEMPTS = int(os.environ.get("ADCS_MAX_LOGIN_ATTEMPTS", "5"))
LOCKOUT_MINUTES    = int(os.environ.get("ADCS_LOCKOUT_MINUTES", "15"))
SESSION_MINUTES    = int(os.environ.get("ADCS_SESSION_MINUTES", "480"))  # 8 hours
STEP_UP_MINUTES    = int(os.environ.get("ADCS_STEP_UP_MINUTES", "15"))

ALLOWED_ORIGINS_RAW = os.environ.get(
    "ADCS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://localhost:3000"
)
ALLOWED_ORIGINS = [o.strip() for o in ALLOWED_ORIGINS_RAW.split(",") if o.strip()]

_SESSION_COOKIE_NAME = "adcs_session"
_SUPPORTED_ROLES = frozenset({"USER", "ANALYST", "ADMIN"})


# ============================================================
# ENCRYPTION KEY BOOTSTRAP
# ============================================================

def _get_fernet() -> Fernet:
    """
    Derive a stable Fernet key from ADCS_SECRET_KEY.
    Fail loudly if the key is absent.
    """
    if not SECRET_KEY_RAW:
        raise RuntimeError(
            "ADCS_SECRET_KEY is not set. "
            "Set it in .env or as an environment variable before starting the server."
        )
    import base64
    raw_bytes = hashlib.sha256(SECRET_KEY_RAW.encode()).digest()
    fernet_key = base64.urlsafe_b64encode(raw_bytes)
    return Fernet(fernet_key)


def encrypt_totp_secret(plain_secret: str) -> str:
    return _get_fernet().encrypt(plain_secret.encode()).decode()


def decrypt_totp_secret(encrypted: str) -> str:
    try:
        return _get_fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken:
        raise ValueError("Could not decrypt TOTP secret — key mismatch or corrupted data.")


# ============================================================
# DATABASE HELPERS
# ============================================================

def _get_conn():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def _now_utc() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _future_utc(minutes: int) -> str:
    dt = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
    return dt.isoformat()


def _is_past(ts_iso: str) -> bool:
    dt = datetime.datetime.fromisoformat(ts_iso)
    return dt < datetime.datetime.now(datetime.timezone.utc)


_AUDIT_CHAIN_GENESIS = "0" * 64
_AUDIT_CHAIN_KEY = hmac.new(
    SECRET_KEY_RAW.encode("utf-8"),
    b"ADCS audit chain v1",
    hashlib.sha256,
).digest()
_AUDIT_CHAIN_SCHEMA_PATHS: set[str] = set()
_AUDIT_LEGACY_ADOPTION_ENABLED = os.environ.get(
    "ADCS_AUDIT_ALLOW_UNANCHORED_MIGRATION", "false"
).lower() == "true"


def _audit_record_digest(record: dict, previous_digest: str) -> str:
    payload = json.dumps(
        [
            record["id"], record["timestamp"], record["actor"], record["action"],
            record["target"], record["detail"], record["status"], previous_digest,
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(_AUDIT_CHAIN_KEY, payload, hashlib.sha256).hexdigest()


def _audit_checkpoint_digest(origin: str, initialized_at: str, last_id: int, last_hash: str) -> str:
    payload = json.dumps(
        [1, origin, initialized_at, int(last_id), last_hash],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(
        _AUDIT_CHAIN_KEY,
        b"ADCS audit tail checkpoint v1\0" + payload,
        hashlib.sha256,
    ).hexdigest()


def _read_audit_rows(connection):
    return connection.execute(
        """SELECT id, timestamp, actor, action, target, detail, status, prev_hash, record_hash
           FROM audit_log ORDER BY id"""
    ).fetchall()


def _validate_audit_rows(rows):
    previous = _AUDIT_CHAIN_GENESIS
    for row in rows:
        record = dict(row) if isinstance(row, sqlite3.Row) else dict(zip(
            ("id", "timestamp", "actor", "action", "target", "detail", "status", "prev_hash", "record_hash"),
            row,
        ))
        expected = _audit_record_digest(record, previous)
        stored_hash = record.get("record_hash")
        if record.get("prev_hash") != previous or not stored_hash or not hmac.compare_digest(stored_hash, expected):
            return False, record["id"], previous
        previous = stored_hash
    return True, None, previous


def _checkpoint_matches(state, rows, tail_hash=None) -> bool:
    if state is None:
        return False
    if isinstance(state, sqlite3.Row):
        origin, initialized_at, last_id, last_hash, state_mac = (
            state["origin"], state["initialized_at"], state["last_id"],
            state["last_hash"], state["state_mac"],
        )
    else:
        origin, initialized_at, last_id, last_hash, state_mac = state
    actual_id = int(rows[-1][0]) if rows else 0
    actual_hash = tail_hash if tail_hash is not None else (rows[-1][8] if rows else _AUDIT_CHAIN_GENESIS)
    expected_mac = _audit_checkpoint_digest(origin, initialized_at, last_id, last_hash)
    return (
        hmac.compare_digest(str(state_mac), expected_mac)
        and int(last_id) == actual_id
        and hmac.compare_digest(str(last_hash), str(actual_hash))
    )


def _ensure_audit_chain_schema() -> None:
    """Initialize a new chain or explicitly adopt legacy history without hiding it."""
    database_key = str(Path(DB_PATH).resolve())
    if database_key in _AUDIT_CHAIN_SCHEMA_PATHS:
        return
    conn = _get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        audit_table_existed = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'audit_log'"
        ).fetchone() is not None
        if not audit_table_existed:
            conn.execute(
                """CREATE TABLE audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                target TEXT,
                detail TEXT,
                status TEXT NOT NULL,
                prev_hash TEXT NOT NULL,
                record_hash TEXT NOT NULL
            )"""
            )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(audit_log)")}
        chain_fields_present = {"prev_hash", "record_hash"}.issubset(columns)
        row_count = conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
        checkpoint_table_existed = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'audit_chain_state'"
        ).fetchone() is not None
        needs_adoption = row_count > 0 and (not chain_fields_present or not checkpoint_table_existed)
        if needs_adoption and not _AUDIT_LEGACY_ADOPTION_ENABLED:
            raise RuntimeError(
                "Existing audit history needs an explicit one-time adoption. "
                "Set ADCS_AUDIT_ALLOW_UNANCHORED_MIGRATION=true only after preserving and reviewing the database, then remove it."
            )

        if "prev_hash" not in columns:
            conn.execute("ALTER TABLE audit_log ADD COLUMN prev_hash TEXT NOT NULL DEFAULT ''")
        if "record_hash" not in columns:
            conn.execute("ALTER TABLE audit_log ADD COLUMN record_hash TEXT NOT NULL DEFAULT ''")
        if not chain_fields_present and row_count:
            rows = conn.execute(
                "SELECT id, timestamp, actor, action, target, detail, status FROM audit_log ORDER BY id"
            ).fetchall()
            previous = _AUDIT_CHAIN_GENESIS
            for row in rows:
                record = dict(row)
                digest = _audit_record_digest(record, previous)
                conn.execute(
                    "UPDATE audit_log SET prev_hash = ?, record_hash = ? WHERE id = ?",
                    (previous, digest, record["id"]),
                )
                previous = digest
        conn.execute(
            """CREATE TABLE IF NOT EXISTS audit_chain_state (
                singleton_id INTEGER PRIMARY KEY CHECK (singleton_id = 1),
                origin TEXT NOT NULL,
                initialized_at TEXT NOT NULL,
                last_id INTEGER NOT NULL,
                last_hash TEXT NOT NULL,
                state_mac TEXT NOT NULL
            )"""
        )
        rows = _read_audit_rows(conn)
        valid, invalid_id, tail_hash = _validate_audit_rows(rows)
        if not valid:
            raise RuntimeError(f"Audit history failed integrity verification at row {invalid_id}.")

        state = conn.execute(
            "SELECT origin, initialized_at, last_id, last_hash, state_mac FROM audit_chain_state WHERE singleton_id = 1"
        ).fetchone()
        if state is not None:
            if not _checkpoint_matches(state, rows, tail_hash):
                raise RuntimeError("Audit history does not match its keyed tail checkpoint.")
        else:
            if checkpoint_table_existed:
                raise RuntimeError("Audit checkpoint state is missing; refusing automatic reconstruction.")
            if row_count and not _AUDIT_LEGACY_ADOPTION_ENABLED:
                raise RuntimeError("Audit history has no keyed checkpoint; explicit adoption is required.")
            if row_count and not chain_fields_present:
                origin = "LEGACY_BACKFILL_UNANCHORED"
            elif row_count:
                origin = "EXISTING_CHAIN_UNANCHORED"
            else:
                origin = "NATIVE"
            initialized_at = _now_utc()
            last_id = int(rows[-1][0]) if rows else 0
            last_hash = tail_hash
            state_mac = _audit_checkpoint_digest(origin, initialized_at, last_id, last_hash)
            conn.execute(
                """INSERT INTO audit_chain_state
                   (singleton_id, origin, initialized_at, last_id, last_hash, state_mac)
                   VALUES (1, ?, ?, ?, ?, ?)""",
                (origin, initialized_at, last_id, last_hash, state_mac),
            )
        conn.commit()
        _AUDIT_CHAIN_SCHEMA_PATHS.add(database_key)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def verify_audit_chain() -> dict:
    """Check every audit row from the genesis entry through the current tail."""
    try:
        _ensure_audit_chain_schema()
        conn = _get_conn()
        try:
            rows = _read_audit_rows(conn)
            state = conn.execute(
                "SELECT origin, initialized_at, last_id, last_hash, state_mac FROM audit_chain_state WHERE singleton_id = 1"
            ).fetchone()
        finally:
            conn.close()
    except Exception:
        logging.getLogger("adcs.audit").exception("Audit chain verification could not read storage")
        return {"valid": False, "status": "UNAVAILABLE", "checked": 0, "first_invalid_id": None}

    valid, invalid_id, tail_hash = _validate_audit_rows(rows)
    if not valid:
        return {"valid": False, "status": "INVALID", "checked": len(rows), "first_invalid_id": invalid_id}
    if not _checkpoint_matches(state, rows, tail_hash):
        return {
            "valid": False,
            "status": "INVALID",
            "checked": len(rows),
            "first_invalid_id": rows[-1][0] if rows else None,
        }
    anchor = state["origin"]
    return {
        "valid": True,
        "status": "VALID",
        "checked": len(rows),
        "first_invalid_id": None,
        "anchor": anchor,
    }


_ensure_audit_chain_schema()


def _ensure_login_location_schema() -> None:
    """Create short-retention storage for explicitly consented browser locations."""
    conn = _get_conn()
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS login_location_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                session_id_hash TEXT NOT NULL UNIQUE,
                location_encrypted TEXT NOT NULL,
                accuracy_meters REAL NOT NULL CHECK(accuracy_meters >= 0),
                client_timestamp TEXT NOT NULL,
                captured_at TEXT NOT NULL,
                mfa_verified INTEGER NOT NULL DEFAULT 0 CHECK(mfa_verified IN (0, 1)),
                source TEXT NOT NULL DEFAULT 'BROWSER_REPORTED_UNVERIFIED'
            )"""
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_login_location_user_time "
            "ON login_location_events(username, captured_at DESC)"
        )
        conn.commit()
    finally:
        conn.close()


def _purge_expired_login_locations() -> None:
    now = datetime.datetime.now(datetime.timezone.utc)
    retention_cutoff = (now - datetime.timedelta(days=30)).isoformat()
    pending_cutoff = (now - datetime.timedelta(hours=24)).isoformat()
    conn = _get_conn()
    try:
        conn.execute("DELETE FROM login_location_events WHERE captured_at < ?", (retention_cutoff,))
        conn.execute(
            "DELETE FROM login_location_events WHERE mfa_verified = 0 AND captured_at < ?",
            (pending_cutoff,),
        )
        conn.commit()
    finally:
        conn.close()


_ensure_login_location_schema()
_purge_expired_login_locations()


# ============================================================
# AUDIT LOG
# ============================================================

def audit(
    actor: str,
    action: str,
    target: str = "",
    detail: str = "",
    status: str = "OK",
    connection: sqlite3.Connection | None = None,
):
    """Append a secret-keyed, hash-linked audit entry. Never logs secrets."""
    owns_connection = connection is None
    conn = connection
    try:
        if owns_connection:
            _ensure_audit_chain_schema()
            conn = _get_conn()
            conn.execute("BEGIN IMMEDIATE")
        chain_rows = _read_audit_rows(conn)
        chain_valid, invalid_id, current_tail_hash = _validate_audit_rows(chain_rows)
        checkpoint = conn.execute(
            "SELECT origin, initialized_at, last_id, last_hash, state_mac FROM audit_chain_state WHERE singleton_id = 1"
        ).fetchone()
        if not chain_valid or not _checkpoint_matches(checkpoint, chain_rows, current_tail_hash):
            raise RuntimeError(
                f"Audit integrity check failed before append (row {invalid_id or 'tail'})."
            )
        previous_row = conn.execute(
            "SELECT id, record_hash FROM audit_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        next_id = (previous_row[0] + 1) if previous_row else 1
        previous = previous_row[1] if previous_row else _AUDIT_CHAIN_GENESIS
        record = {
            "id": next_id,
            "timestamp": _now_utc(),
            "actor": actor,
            "action": action,
            "target": target,
            "detail": detail,
            "status": status,
        }
        digest = _audit_record_digest(record, previous)
        conn.execute(
            """INSERT INTO audit_log
               (id, timestamp, actor, action, target, detail, status, prev_hash, record_hash)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                next_id, record["timestamp"], actor, action, target, detail, status,
                previous, digest,
            ),
        )
        origin, initialized_at = checkpoint[0], checkpoint[1]
        checkpoint_mac = _audit_checkpoint_digest(origin, initialized_at, next_id, digest)
        conn.execute(
            """UPDATE audit_chain_state
               SET last_id = ?, last_hash = ?, state_mac = ?
               WHERE singleton_id = 1""",
            (next_id, digest, checkpoint_mac),
        )
        if owns_connection:
            conn.commit()
    except Exception:
        if owns_connection and conn is not None:
            conn.rollback()
        logging.getLogger("adcs.audit").exception("Audit write failed for action %s", action)
        # Fail closed for actions that would otherwise be reported as
        # successful. Failed-login/denial paths remain denied, but their
        # audit-storage outage is still visible in the server log.
        if status.upper() in {"OK", "SUCCESS"}:
            raise HTTPException(
                status_code=503,
                detail="The operation could not be confirmed because security audit storage is unavailable.",
            )
    finally:
        if owns_connection and conn is not None:
            conn.close()


# ============================================================
# USER LOOKUP
# ============================================================

def get_user_by_username(username: str) -> dict | None:
    conn = _get_conn()
    row = conn.execute(
        """
        SELECT id, username, role, department, device, location,
               password_hash, mfa_secret_encrypted, mfa_enabled,
               account_status, must_change_password, sensitivity_ceiling,
               resource_scope, user_id, full_name, email, temporary_password_expires_at,
               failed_login_attempts, locked_until,
               containment_state, blocked_reason, blocked_at
        FROM users WHERE username = ?
        """,
        (username,),
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return dict(row)


# ============================================================
# PASSWORD HASHING
# ============================================================

def hash_password(plain: str) -> str:
    return bcrypt.hashpw(plain.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except Exception:
        return False


# ============================================================
# LOCKOUT MANAGEMENT
# ============================================================

def _record_failed_login(username: str):
    conn = _get_conn()
    conn.execute(
        "UPDATE users SET failed_login_attempts = failed_login_attempts + 1 WHERE username = ?",
        (username,),
    )
    row = conn.execute(
        "SELECT failed_login_attempts FROM users WHERE username = ?", (username,)
    ).fetchone()
    attempts = row[0] if row else 0
    if attempts >= MAX_LOGIN_ATTEMPTS:
        locked_until = _future_utc(LOCKOUT_MINUTES)
        conn.execute(
            "UPDATE users SET locked_until = ? WHERE username = ?",
            (locked_until, username),
        )
    conn.commit()
    conn.close()


def _reset_failed_logins(username: str):
    conn = _get_conn()
    conn.execute(
        "UPDATE users SET failed_login_attempts = 0, locked_until = NULL WHERE username = ?",
        (username,),
    )
    conn.commit()
    conn.close()


def _is_locked(user: dict) -> bool:
    if not user.get("locked_until"):
        return False
    return not _is_past(user["locked_until"])


# ============================================================
# SESSION MANAGEMENT
# ============================================================

def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _store_login_location(username: str, session_token: str, context, mfa_verified: bool) -> None:
    if context is None:
        return
    conn = _get_conn()
    try:
        conn.execute(
            """INSERT INTO login_location_events
               (username, session_id_hash, location_encrypted, accuracy_meters,
                client_timestamp, captured_at, mfa_verified, source)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'BROWSER_REPORTED_UNVERIFIED')""",
            (
                username,
                _hash_token(session_token),
                _get_fernet().encrypt(json.dumps({
                    "latitude": context.latitude,
                    "longitude": context.longitude,
                }, separators=(",", ":")).encode()).decode(),
                context.accuracy_meters,
                context.timestamp.isoformat(),
                _now_utc(),
                int(mfa_verified),
            ),
        )
        location_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    if mfa_verified:
        _raise_location_review_alert(username, location_id)


def _raise_location_review_alert(username: str, location_id: int) -> None:
    """Raise a review-only alert for a high-confidence impossible-travel signal."""
    conn = _get_conn()
    try:
        current = conn.execute(
            "SELECT location_encrypted, accuracy_meters, captured_at FROM login_location_events "
            "WHERE id = ? AND username = ? AND mfa_verified = 1",
            (location_id, username),
        ).fetchone()
        prior = conn.execute(
            "SELECT id, location_encrypted, accuracy_meters, captured_at FROM login_location_events "
            "WHERE username = ? AND mfa_verified = 1 AND id < ? ORDER BY id DESC LIMIT 1",
            (username, location_id),
        ).fetchone()
        if current is None or prior is None:
            return

        try:
            now_loc = json.loads(_get_fernet().decrypt(current[0].encode()).decode())
            old_loc = json.loads(_get_fernet().decrypt(prior[1].encode()).decode())
            elapsed = (datetime.datetime.fromisoformat(current[2]) - datetime.datetime.fromisoformat(prior[3])).total_seconds() / 3600
            if elapsed < (5 / 60) or current[1] > 10_000 or prior[2] > 10_000:
                return
            lat1, lat2 = map(lambda value: value * 0.017453292519943295, (old_loc["latitude"], now_loc["latitude"]))
            dlat = lat2 - lat1
            dlon = (now_loc["longitude"] - old_loc["longitude"]) * 0.017453292519943295
            haversine = (math.sin(dlat / 2) ** 2
                + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2)
            distance_km = 6371.0088 * 2 * math.asin(min(1, math.sqrt(haversine)))
            uncertainty_km = (current[1] + prior[2]) / 1000
            estimated_speed = max(0, distance_km - uncertainty_km) / elapsed
            if estimated_speed <= 900:
                return
        except (ValueError, KeyError, TypeError, InvalidToken, OverflowError):
            return

        trace_id = f"login-location-{location_id}"
        # The regular alert store is initialized by the API application. Avoid
        # creating a parallel schema if auth is used independently.
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='security_alerts'"
        ).fetchone()
        if exists:
            if conn.execute("SELECT 1 FROM security_alerts WHERE trace_id = ?", (trace_id,)).fetchone():
                return
            conn.execute("BEGIN IMMEDIATE")
            conn.execute(
                "INSERT INTO security_alerts "
                "(alert_type, trace_id, username, original_filename, generated_filename, detected_at, severity, status) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                ("SUSPICIOUS_LOGIN_LOCATION", trace_id, username,
                 "Previous consented browser location", "Unverified location jump requires review",
                 _now_utc(), "HIGH", "OPEN"),
            )
            audit(
                actor="SYSTEM",
                action="SUSPICIOUS_LOGIN_LOCATION_ALERT_CREATED",
                target=username,
                detail=f"Review alert created for consented browser-location event {location_id}.",
                status="OK",
                connection=conn,
            )
            conn.commit()
    except Exception:
        conn.rollback()
        # Location is optional telemetry. Do not fail login if alert/audit
        # persistence is unavailable; never leave an unaudited alert row.
        logging.getLogger("adcs.auth").exception("Suspicious login-location alert could not be persisted")
    finally:
        conn.close()


def _promote_login_location(old_token: str, new_token: str, username: str) -> None:
    conn = _get_conn()
    try:
        updated = conn.execute(
            """UPDATE login_location_events
               SET session_id_hash = ?, mfa_verified = 1
               WHERE session_id_hash = ? AND username = ?""",
            (_hash_token(new_token), _hash_token(old_token), username),
        )
        promoted_id = conn.execute(
            "SELECT id FROM login_location_events WHERE session_id_hash = ? AND username = ? AND mfa_verified = 1",
            (_hash_token(new_token), username),
        ).fetchone() if updated.rowcount else None
        conn.commit()
    finally:
        conn.close()
    if promoted_id:
        _raise_location_review_alert(username, promoted_id[0])


def list_latest_login_locations() -> list[dict]:
    """Return each user's latest consented, MFA-verified browser location."""
    conn = _get_conn()
    try:
        rows = conn.execute(
            """SELECT l.id, l.username, l.location_encrypted, l.accuracy_meters,
                      l.captured_at, l.source
               FROM login_location_events l
               JOIN (SELECT username, MAX(id) AS id FROM login_location_events
                     WHERE mfa_verified = 1 GROUP BY username) latest ON latest.id = l.id
               ORDER BY l.username COLLATE NOCASE"""
        ).fetchall()
        output = []
        for row in rows:
            try:
                coordinates = json.loads(_get_fernet().decrypt(row[2].encode()).decode())
            except (InvalidToken, ValueError, TypeError):
                continue
            alert = conn.execute(
                "SELECT id, severity, status FROM security_alerts WHERE trace_id = ?",
                (f"login-location-{row[0]}",),
            ).fetchone() if conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='security_alerts'"
            ).fetchone() else None
            output.append({
                "event_id": row[0], "username": row[1],
                "latitude": coordinates["latitude"], "longitude": coordinates["longitude"],
                "accuracy_meters": row[3], "captured_at": row[4], "source": row[5],
                "suspicious": bool(alert and alert[2] not in {"RESOLVED", "DISMISSED"}),
                "alert_id": alert[0] if alert else None,
            })
        return output
    finally:
        conn.close()


def csrf_token_for_session(token: str) -> str:
    return hmac.new(SECRET_KEY_RAW.encode(), token.encode(), hashlib.sha256).hexdigest()


def create_session_in_transaction(
    connection: sqlite3.Connection,
    username: str,
    mfa_verified: bool = False,
) -> str:
    """Insert a session into a caller-owned transaction and return its opaque token."""
    token = secrets.token_urlsafe(48)
    token_hash = _hash_token(token)
    expires_at = _future_utc(SESSION_MINUTES)
    connection.execute(
        """
        INSERT INTO sessions (session_id_hash, username, created_at, expires_at, mfa_verified)
        VALUES (?, ?, ?, ?, ?)
        """,
        (token_hash, username, _now_utc(), expires_at, int(mfa_verified)),
    )
    return token


def create_session(username: str, mfa_verified: bool = False) -> str:
    """Create a new session; return opaque token (never stored raw)."""
    conn = _get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        token = create_session_in_transaction(conn, username, mfa_verified)
        conn.commit()
        return token
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def invalidate_session(token: str):
    conn = _get_conn()
    conn.execute(
        "DELETE FROM sessions WHERE session_id_hash = ?", (_hash_token(token),)
    )
    conn.commit()
    conn.close()


def invalidate_all_user_sessions(username: str):
    conn = _get_conn()
    conn.execute("DELETE FROM sessions WHERE username = ?", (username,))
    conn.commit()
    conn.close()


def get_session(token: str) -> dict | None:
    conn = _get_conn()
    row = conn.execute(
        """
        SELECT session_id_hash, username, created_at, expires_at,
               mfa_verified, step_up_verified_at, pending_mfa_secret_encrypted
        FROM sessions WHERE session_id_hash = ?
        """,
        (_hash_token(token),),
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return dict(row)


def set_mfa_verified(token: str):
    conn = _get_conn()
    conn.execute(
        "UPDATE sessions SET mfa_verified = 1 WHERE session_id_hash = ?",
        (_hash_token(token),),
    )
    conn.commit()
    conn.close()


def set_step_up(token: str):
    conn = _get_conn()
    conn.execute(
        "UPDATE sessions SET step_up_verified_at = ? WHERE session_id_hash = ?",
        (_now_utc(), _hash_token(token)),
    )
    conn.commit()
    conn.close()


# ============================================================
# FASTAPI DEPENDENCY HELPERS
# ============================================================

def _extract_token(request: Request) -> str | None:
    return request.cookies.get(_SESSION_COOKIE_NAME)


def _resolve_session(request: Request) -> tuple:
    """Returns (session_row, user_row) or raises 401/403."""
    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated.")

    session = get_session(token)
    if session is None:
        raise HTTPException(status_code=401, detail="Session not found or expired.")

    if _is_past(session["expires_at"]):
        invalidate_session(token)
        raise HTTPException(status_code=401, detail="Session expired.")

    user = get_user_by_username(session["username"])
    if user is None:
        raise HTTPException(status_code=401, detail="User no longer exists.")

    if user.get("role") not in _SUPPORTED_ROLES:
        invalidate_session(token)
        raise HTTPException(status_code=403, detail="Account role is not recognized. Contact your administrator.")

    if user.get("account_status") == "BLOCKED":
        invalidate_session(token)
        raise HTTPException(
            status_code=403,
            detail="Account has been blocked due to suspicious activity. Contact an administrator to review and unblock."
        )

    if user.get("account_status") not in ("ACTIVE",):
        raise HTTPException(
            status_code=403,
            detail="Account is not active. Contact your administrator."
        )
    if _is_locked(user):
        invalidate_session(token)
        raise HTTPException(status_code=403, detail="Account temporarily locked. Please try again later.")

    return session, user


def _mfa_required(user: dict) -> bool:
    return bool(user.get("mfa_enabled")) or (
        user.get("role") == "ADMIN" and ADMIN_MFA_REQUIRED
    )


def _require_completed_mfa(session: dict, user: dict) -> None:
    if _mfa_required(user) and not bool(session.get("mfa_verified")):
        raise HTTPException(status_code=403, detail="MFA verification required.")


# ============================================================
# RBAC DEPENDENCIES
# ============================================================

def authenticated_user(request: Request) -> dict:
    """Any valid non-expired session."""
    session, user = _resolve_session(request)
    _require_completed_mfa(session, user)
    if user.get("must_change_password"):
        raise HTTPException(status_code=403, detail="Password change required before using protected features.")
    return user


def require_user(request: Request) -> dict:
    return authenticated_user(request)


def require_analyst(request: Request) -> dict:
    user = authenticated_user(request)
    if user["role"] not in ("ANALYST", "ADMIN"):
        raise HTTPException(status_code=403, detail="Analyst or Admin role required.")
    return user


def require_admin(request: Request) -> dict:
    user = authenticated_user(request)
    if user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin role required.")
    return user


def require_admin_mfa(request: Request) -> dict:
    session, user = _resolve_session(request)
    if user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin role required.")
    if not session.get("mfa_verified"):
        raise HTTPException(status_code=403, detail="MFA verification required.")
    if user.get("must_change_password"):
        raise HTTPException(status_code=403, detail="Password change required before using protected features.")
    return user


def require_recent_step_up(request: Request) -> dict:
    session, user = _resolve_session(request)
    if user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin role required.")
    if not session.get("mfa_verified"):
        raise HTTPException(status_code=403, detail="MFA verification required.")
    if user.get("must_change_password"):
        raise HTTPException(status_code=403, detail="Password change required before using protected features.")
    step_up_at = session.get("step_up_verified_at")
    if not step_up_at:
        raise HTTPException(status_code=403, detail="Step-up authentication required.")
    dt_step = datetime.datetime.fromisoformat(step_up_at)
    window = datetime.timedelta(minutes=STEP_UP_MINUTES)
    if datetime.datetime.now(datetime.timezone.utc) - dt_step > window:
        raise HTTPException(status_code=403, detail="Step-up session expired. Re-authenticate.")
    return user


def get_current_token(request: Request) -> str | None:
    return _extract_token(request)


# ============================================================
# AUTH LOGIC — LOGIN
# ============================================================

def attempt_login(username: str, password: str) -> dict:
    """
    Validates credentials; returns dict with keys: user, mfa_required.
    Raises HTTPException on failure.
    """
    user = get_user_by_username(username)

    # Timing-safe: if user not found, still do a hash check to avoid enumeration
    if user is None:
        bcrypt.checkpw(password.encode(), bcrypt.hashpw(b"dummy", bcrypt.gensalt()))
        audit("SYSTEM", "LOGIN_FAILED", username, "User not found", "FAILED")
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if _is_locked(user):
        audit(username, "LOGIN_BLOCKED", username, "Account locked", "BLOCKED")
        raise HTTPException(
            status_code=403,
            detail="Account temporarily locked. Please try again later."
        )

    if user.get("account_status") == "PENDING_CREDENTIALS":
        audit(username, "LOGIN_FAILED", username, "Pending credentials", "FAILED")
        raise HTTPException(
            status_code=403,
            detail="Account credentials not yet provisioned. Contact your administrator."
        )

    if user.get("account_status") == "BLOCKED":
        audit(username, "LOGIN_BLOCKED", username, "Account blocked due to suspicious activity", "BLOCKED")
        raise HTTPException(
            status_code=403,
            detail="Account has been blocked due to suspicious activity. Contact an administrator to review and unblock."
        )

    if user.get("account_status") != "ACTIVE":
        audit(username, "LOGIN_FAILED", username, "Account disabled", "FAILED")
        raise HTTPException(
            status_code=403,
            detail="Account is not active. Contact your administrator."
        )

    temp_expiry = user.get("temporary_password_expires_at")
    if bool(user.get("must_change_password")) and temp_expiry and _is_past(temp_expiry):
        audit(username, "LOGIN_FAILED", username, "Temporary credential expired", "FAILED")
        raise HTTPException(status_code=403, detail="Temporary credential expired. Contact your administrator.")

    if not user.get("password_hash") or not verify_password(password, user["password_hash"]):
        _record_failed_login(username)
        audit(username, "LOGIN_FAILED", username, "Bad password", "FAILED")
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if user.get("role") not in _SUPPORTED_ROLES:
        audit(username, "LOGIN_BLOCKED", username, "Unsupported account role", "BLOCKED")
        raise HTTPException(status_code=403, detail="Account role is not recognized. Contact your administrator.")

    _reset_failed_logins(username)
    audit(username, "LOGIN_SUCCESS", username, "", "OK")

    mfa_required = _mfa_required(user)
    return {
        "user": user,
        "mfa_required": mfa_required and bool(user.get("mfa_secret_encrypted")),
        "mfa_enrollment_required": mfa_required and not bool(user.get("mfa_secret_encrypted")),
    }


# ============================================================
# AUTH LOGIC — MFA TOTP VERIFY
# ============================================================

_totp_step_lock = threading.Lock()
_USER_LAST_TOTP_STEP: dict[str, int] = {}


def _check_and_record_totp_step(username: str, step: int) -> bool:
    """Enforce RFC 6238 Section 5.2: disallow second use of an OTP in the same time-step."""
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with _totp_step_lock:
        mem_last = _USER_LAST_TOTP_STEP.get(username)
        if mem_last is not None and step <= mem_last:
            return False

        try:
            conn = _get_conn()
            try:
                conn.execute(
                    """CREATE TABLE IF NOT EXISTS totp_replay_history (
                        username TEXT PRIMARY KEY,
                        last_step INTEGER NOT NULL,
                        updated_at TEXT NOT NULL
                    )"""
                )
                row = conn.execute(
                    "SELECT last_step FROM totp_replay_history WHERE username = ?",
                    (username,),
                ).fetchone()
                if row is not None and step <= int(row[0]):
                    return False
                conn.execute(
                    """INSERT INTO totp_replay_history (username, last_step, updated_at)
                       VALUES (?, ?, ?)
                       ON CONFLICT(username) DO UPDATE SET last_step = excluded.last_step, updated_at = excluded.updated_at""",
                    (username, step, now_iso),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            pass

        _USER_LAST_TOTP_STEP[username] = step
        return True


def verify_totp(user: dict, code: str) -> bool:
    return _verify_totp_secret(
        user.get("mfa_secret_encrypted"),
        code,
        username=user.get("username")
    )


def _verify_totp_secret(enc: str | None, code: str, username: str | None = None) -> bool:
    if not enc or not code:
        return False
    try:
        secret = decrypt_totp_secret(enc)
    except ValueError:
        return False
    totp = pyotp.TOTP(secret)
    now_ts = int(datetime.datetime.now(datetime.timezone.utc).timestamp())
    current_step = now_ts // 30
    matched_step = None
    clean_code = str(code).strip()
    for offset in (0, -1, 1):
        step = current_step + offset
        try:
            expected = totp.at(datetime.datetime.fromtimestamp(step * 30, tz=datetime.timezone.utc))
            if secrets.compare_digest(expected, clean_code):
                matched_step = step
                break
        except Exception:
            continue
    if matched_step is None:
        return False
    if username:
        if not _check_and_record_totp_step(username, matched_step):
            return False
    return True


# ============================================================
# PROVISIONING HELPERS (used by CLI)
# ============================================================

def provision_credentials(username: str, password_plain: str, totp_secret: str | None = None):
    pw_hash = hash_password(password_plain)
    conn = _get_conn()
    if totp_secret:
        enc_secret = encrypt_totp_secret(totp_secret)
        conn.execute(
            """
            UPDATE users
            SET password_hash = ?, mfa_secret_encrypted = ?,
                mfa_enabled = 1, account_status = 'ACTIVE',
                must_change_password = 0
            WHERE username = ?
            """,
            (pw_hash, enc_secret, username),
        )
    else:
        conn.execute(
            """
            UPDATE users
            SET password_hash = ?, account_status = 'ACTIVE',
                must_change_password = 0
            WHERE username = ?
            """,
            (pw_hash, username),
        )
    conn.commit()
    conn.close()


def create_user_with_credentials(
    username: str, role: str, department: str,
    device: str, location: str, password_plain: str
):
    """Insert a new user with hashed credentials."""
    pw_hash = hash_password(password_plain)
    conn = _get_conn()
    conn.execute(
        """
        INSERT INTO users
            (username, role, department, device, location,
             password_hash, account_status, must_change_password,
             failed_login_attempts, mfa_enabled, migrated_at)
        VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', 0, 0, 0, ?)
        """,
        (username, role, department, device, location, pw_hash, _now_utc()),
    )
    conn.commit()
    conn.close()


# ============================================================
# FASTAPI ROUTER FOR AUTHENTICATION
# ============================================================

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.get("/csrf")
def csrf_token_route(request: Request):
    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    session = get_session(token)
    if not session or _is_past(session["expires_at"]):
        raise HTTPException(status_code=401, detail="Session expired.")
    return {"csrf_token": csrf_token_for_session(token)}


class LoginLocationContextSchema(BaseModel):
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    accuracy_meters: float = Field(ge=0, le=1_000_000, allow_inf_nan=False)
    timestamp: datetime.datetime


class LoginSchema(BaseModel):
    username: str
    password: str
    location_consent: bool = False
    location_context: LoginLocationContextSchema | None = None


class MfaVerifySchema(BaseModel):
    code: str


class StepUpSchema(BaseModel):
    password: str | None = None
    code: str | None = None


class PasswordChangeSchema(BaseModel):
    current_password: str | None = None
    new_password: str


@router.post("/login")
def login_route(data: LoginSchema, response: Response, request: Request):
    _purge_expired_login_locations()
    if data.location_context is not None and not data.location_consent:
        raise HTTPException(status_code=422, detail="Location context requires explicit consent.")
    if data.location_context is not None:
        now = datetime.datetime.now(datetime.timezone.utc)
        if data.location_context.timestamp.tzinfo is None or abs(
            (now - data.location_context.timestamp.astimezone(datetime.timezone.utc)).total_seconds()
        ) > 600:
            raise HTTPException(status_code=422, detail="Location timestamp is invalid or stale.")

    auth_result = attempt_login(data.username, data.password)
    user = auth_result["user"]
    mfa_required = auth_result["mfa_required"]
    mfa_enrollment_required = auth_result["mfa_enrollment_required"]

    session_token = create_session(user["username"], mfa_verified=not (mfa_required or mfa_enrollment_required))
    if data.location_consent and data.location_context is not None:
        try:
            _store_login_location(
                user["username"],
                session_token,
                data.location_context,
                mfa_verified=not (mfa_required or mfa_enrollment_required),
            )
        except sqlite3.Error:
            # Location is optional contextual telemetry; its storage failure must not block login.
            logging.getLogger("adcs.auth").exception("Consented login location could not be stored")

    response.set_cookie(
        key=_SESSION_COOKIE_NAME,
        value=session_token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/"
    )

    if mfa_required:
        return {"status": "mfa-required"}

    if mfa_enrollment_required:
        return {"status": "mfa-enrollment-required"}

    return {
        "status": "authenticated",
        "user": {
            "id": user["id"],
            "user_id": user.get("user_id") or f"ADCS-U-{user['id']:06d}",
            "username": user["username"],
            "full_name": user.get("full_name") or user["username"],
            "email": user.get("email") or f"{user['username']}@adcs.local",
            "role": user["role"],
            "department": user["department"],
            "mfaVerified": True,
            "mustChangePassword": bool(user.get("must_change_password"))
        }
    }


@router.get("/me")
def me_route(request: Request):
    session, user = _resolve_session(request)
    mfa_verified = bool(session.get("mfa_verified"))
    if _mfa_required(user) and not mfa_verified:
        raise HTTPException(status_code=401, detail="MFA verification required.")

    return {
        "id": user["id"],
        "user_id": user.get("user_id") or f"ADCS-U-{user['id']:06d}",
        "username": user["username"],
        "full_name": user.get("full_name") or user["username"],
        "email": user.get("email") or f"{user['username']}@adcs.local",
        "role": user["role"],
        "department": user["department"],
        "mfaVerified": mfa_verified,
        "mustChangePassword": bool(user.get("must_change_password"))
    }


@router.post("/change-password")
def change_password_route(data: PasswordChangeSchema, request: Request, response: Response):
    session, user = _resolve_session(request)
    username = user["username"]
    if not user.get("must_change_password"):
        _require_completed_mfa(session, user)

    must_change = bool(user.get("must_change_password"))
    if not must_change:
        if not data.current_password:
            raise HTTPException(status_code=400, detail="Current password is required.")
        if not verify_password(data.current_password, user.get("password_hash", "")):
            audit(username, "PASSWORD_CHANGE_FAILED", username, "Current password incorrect", "FAILED")
            raise HTTPException(status_code=400, detail="Current password is incorrect.")

    if len(data.new_password) < 12 or not any(c.islower() for c in data.new_password) or not any(c.isupper() for c in data.new_password) or not any(c.isdigit() for c in data.new_password):
        raise HTTPException(status_code=400, detail="Password must be at least 12 characters and include upper-case, lower-case, and numeric characters.")
    if user.get("password_hash") and verify_password(data.new_password, user["password_hash"]):
        raise HTTPException(status_code=400, detail="New password must differ from the current password.")

    new_hash = hash_password(data.new_password)
    old_token = _extract_token(request)
    new_token = None
    conn = _get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        changed = conn.execute(
            "UPDATE users SET password_hash = ?, must_change_password = 0, "
            "temporary_password_expires_at = NULL WHERE username = ?",
            (new_hash, username),
        )
        if changed.rowcount != 1:
            raise HTTPException(status_code=401, detail="Account is no longer available.")

        if old_token:
            conn.execute("DELETE FROM sessions WHERE username = ?", (username,))
            new_token = create_session_in_transaction(
                conn, username, mfa_verified=bool(session.get("mfa_verified"))
            )

        audit(
            username, "PASSWORD_CHANGED", username, "User updated password", "OK",
            connection=conn,
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    if new_token:
        response.set_cookie(
            key=_SESSION_COOKIE_NAME,
            value=new_token,
            httponly=True,
            samesite="lax",
            secure=COOKIE_SECURE,
            path="/"
        )

    return {"message": "Password updated successfully."}


@router.post("/mfa/enroll")
def mfa_enroll_route(request: Request, response: Response):
    session, user = _resolve_session(request)
    if user.get("mfa_secret_encrypted") and _mfa_required(user) and not session.get("mfa_verified"):
        raise HTTPException(status_code=403, detail="Complete MFA verification before changing MFA enrollment.")
    secret = pyotp.random_base32()
    enc_secret = encrypt_totp_secret(secret)
    totp = pyotp.TOTP(secret)
    issuer_name = "ADCS System"
    account_name = user["username"]
    label = f"{quote(issuer_name)}:{quote(account_name)}"
    provision_uri = (
        f"otpauth://totp/{label}"
        f"?secret={secret}"
        f"&issuer={quote(issuer_name)}"
        f"&algorithm=SHA1"
        f"&digits=6"
        f"&period=30"
    )

    qr_code_svg = None
    try:
        import qrcode
        import qrcode.image.svg
        import io

        img = qrcode.make(
            provision_uri,
            image_factory=qrcode.image.svg.SvgPathImage,
            box_size=10,
            border=4,
        )
        stream = io.BytesIO()
        img.save(stream)
        qr_code_svg = stream.getvalue().decode("utf-8")
    except Exception:
        qr_code_svg = None

    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    conn = _get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        # Only the most recent enrollment initiated for this account may be
        # confirmed. An abandoned session cannot later activate an older key.
        conn.execute(
            "UPDATE sessions SET pending_mfa_secret_encrypted = NULL WHERE username = ?",
            (user["username"],),
        )
        updated = conn.execute(
            "UPDATE sessions SET pending_mfa_secret_encrypted = ? "
            "WHERE session_id_hash = ? AND username = ? AND expires_at > ?",
            (enc_secret, _hash_token(token), user["username"], _now_utc()),
        )
        if updated.rowcount != 1:
            raise HTTPException(status_code=401, detail="Session expired.")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    payload = {"secret": secret, "provisioning_uri": provision_uri}
    if qr_code_svg:
        payload["qr_code_svg"] = qr_code_svg
    return payload


@router.post("/mfa/confirm")
def mfa_confirm_route(data: MfaVerifySchema, request: Request, response: Response):
    session, user = _resolve_session(request)
    pending_secret = session.get("pending_mfa_secret_encrypted")
    if not pending_secret:
        raise HTTPException(status_code=400, detail="No pending MFA enrollment exists for this session.")
    if not _verify_totp_secret(pending_secret, data.code):
        _record_failed_login(user["username"])
        audit(user["username"], "MFA_ENROLLMENT_FAILED", user["username"], "Invalid TOTP code", "FAILED")
        raise HTTPException(status_code=400, detail="Invalid MFA verification code.")

    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    new_token = secrets.token_urlsafe(48)
    now = _now_utc()
    expires_at = _future_utc(SESSION_MINUTES)
    conn = _get_conn()
    try:
        conn.execute("BEGIN IMMEDIATE")
        current = conn.execute(
            "SELECT username, expires_at, pending_mfa_secret_encrypted FROM sessions WHERE session_id_hash = ?",
            (_hash_token(token),),
        ).fetchone()
        if (
            current is None
            or current["username"] != user["username"]
            or _is_past(current["expires_at"])
            or current["pending_mfa_secret_encrypted"] != pending_secret
        ):
            raise HTTPException(status_code=401, detail="MFA enrollment expired. Start enrollment again.")

        conn.execute(
            "UPDATE users SET mfa_secret_encrypted = ?, mfa_enabled = 1, "
            "failed_login_attempts = 0, locked_until = NULL WHERE username = ?",
            (pending_secret, user["username"]),
        )
        # Factor activation invalidates every prior session and pending setup.
        # The verified replacement session is inserted in the same transaction.
        conn.execute("DELETE FROM sessions WHERE username = ?", (user["username"],))
        conn.execute(
            """INSERT INTO sessions
               (session_id_hash, username, created_at, expires_at, mfa_verified,
                step_up_verified_at, pending_mfa_secret_encrypted)
               VALUES (?, ?, ?, ?, 1, NULL, NULL)""",
            (_hash_token(new_token), user["username"], now, expires_at),
        )
        conn.execute(
            """UPDATE login_location_events
               SET session_id_hash = ?, mfa_verified = 1
               WHERE session_id_hash = ? AND username = ?""",
            (_hash_token(new_token), _hash_token(token), user["username"]),
        )
        audit(
            user["username"], "MFA_ENROLLED", user["username"],
            "User completed MFA enrollment", "OK", connection=conn,
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    location_conn = _get_conn()
    try:
        promoted_location = location_conn.execute(
            "SELECT id FROM login_location_events WHERE session_id_hash = ? AND username = ? AND mfa_verified = 1",
            (_hash_token(new_token), user["username"]),
        ).fetchone()
    finally:
        location_conn.close()
    if promoted_location:
        _raise_location_review_alert(user["username"], promoted_location[0])

    response.set_cookie(
        key=_SESSION_COOKIE_NAME,
        value=new_token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/"
    )
    updated_user = get_user_by_username(user["username"])
    return {
        "status": "authenticated",
        "user": {
            "id": updated_user["id"],
            "user_id": updated_user.get("user_id") or f"ADCS-U-{updated_user['id']:06d}",
            "username": updated_user["username"],
            "full_name": updated_user.get("full_name") or updated_user["username"],
            "email": updated_user.get("email") or f"{updated_user['username']}@adcs.local",
            "role": updated_user["role"],
            "department": updated_user["department"],
            "mfaVerified": True,
            "mustChangePassword": bool(updated_user.get("must_change_password"))
        }
    }


@router.post("/logout")
def logout_route(request: Request, response: Response):
    token = _extract_token(request)
    if token:
        session = get_session(token)
        if session:
            audit(session["username"], "LOGOUT", session["username"], "User logged out", "OK")
            invalidate_session(token)
    response.delete_cookie(key=_SESSION_COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=COOKIE_SECURE)
    response.status_code = 204
    return response


@router.post("/mfa/verify")
def mfa_verify_route(data: MfaVerifySchema, request: Request, response: Response):
    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="No active session.")

    # Use the shared resolver so pending-MFA sessions receive the same expiry,
    # account-status, and lockout checks as every other authenticated route.
    session, user = _resolve_session(request)

    if not _mfa_required(user) or not user.get("mfa_secret_encrypted"):
        raise HTTPException(status_code=403, detail="MFA verification is not available for this account.")

    if not verify_totp(user, data.code):
        _record_failed_login(user["username"])
        audit(user["username"], "MFA_FAILED", user["username"], "Invalid TOTP code", "FAILED")
        raise HTTPException(status_code=401, detail="Invalid MFA code.")

    invalidate_session(token)
    _reset_failed_logins(user["username"])
    new_token = create_session(user["username"], mfa_verified=True)
    _promote_login_location(token, new_token, user["username"])
    response.set_cookie(
        key=_SESSION_COOKIE_NAME,
        value=new_token,
        httponly=True,
        samesite="lax",
        secure=COOKIE_SECURE,
        path="/"
    )
    audit(user["username"], "MFA_SUCCESS", user["username"], "", "OK")

    return {
        "status": "authenticated",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "department": user["department"],
            "mfaVerified": True
        }
    }


@router.post("/step-up")
def step_up_route(data: StepUpSchema, request: Request):
    token = _extract_token(request)
    if not token:
        raise HTTPException(status_code=401, detail="No active session.")

    session = get_session(token)
    if not session or _is_past(session["expires_at"]):
        raise HTTPException(status_code=401, detail="Session expired.")

    user = get_user_by_username(session["username"])
    if not user or user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin role required for step-up.")
    _require_completed_mfa(session, user)

    verified = False
    if data.password:
        verified = verify_password(data.password, user.get("password_hash", ""))
    elif data.code:
        verified = verify_totp(user, data.code)

    if not verified:
        _record_failed_login(user["username"])
        audit(user["username"], "STEP_UP_FAILED", user["username"], "Step-up auth failed", "FAILED")
        raise HTTPException(status_code=401, detail="Invalid step-up verification credentials.")

    _reset_failed_logins(user["username"])
    set_step_up(token)
    audit(user["username"], "STEP_UP_SUCCESS", user["username"], "Step-up verified", "OK")
    return {"verified": True}
