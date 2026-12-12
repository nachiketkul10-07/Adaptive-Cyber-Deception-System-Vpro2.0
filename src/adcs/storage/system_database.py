import sqlite3
import datetime
from adcs.storage.db_config import DATABASE_PATH


def _account_status_for_admin(value):
    """Project unknown persisted statuses as disabled in administrative views."""
    if value in {"ACTIVE", "DISABLED", "PENDING_CREDENTIALS", "BLOCKED"}:
        return value
    return "DISABLED"


class SystemDatabase:

    def __init__(self, database_path=DATABASE_PATH):

        self.database_path = database_path

        self.create_tables()

    def create_tables(self):

        connection = sqlite3.connect(
            self.database_path
        )

        # Keep schema creation and compatibility checks atomic. Without an
        # explicit transaction SQLite may commit individual CREATE TABLE
        # statements before an incompatible legacy schema is detected.
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_id TEXT UNIQUE,

                username TEXT UNIQUE NOT NULL,

                full_name TEXT,

                email TEXT,

                role TEXT NOT NULL,

                department TEXT NOT NULL,

                device TEXT NOT NULL,

                location TEXT NOT NULL,

                password_hash TEXT,

                mfa_secret_encrypted TEXT,

                mfa_enabled BOOLEAN DEFAULT 0,

                account_status TEXT DEFAULT 'ACTIVE',

                must_change_password BOOLEAN DEFAULT 0,

                failed_login_attempts INTEGER DEFAULT 0,

                locked_until TEXT,

                temporary_password_expires_at TEXT,

                sensitivity_ceiling REAL DEFAULT 1.0,

                resource_scope TEXT DEFAULT 'ALL',

                created_at TEXT,

                last_login TEXT,

                migrated_at TEXT

            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS protected_files (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                resource_id TEXT UNIQUE,

                filename TEXT UNIQUE NOT NULL,

                owner_department TEXT NOT NULL,

                sensitivity REAL NOT NULL,

                file_type TEXT NOT NULL,

                access_scope TEXT DEFAULT 'ALL',

                status TEXT DEFAULT 'ENABLED',

                created_at TEXT,

                modified_at TEXT

            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT,
                category TEXT,
                updated_at TEXT
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id_hash TEXT UNIQUE NOT NULL,
                username TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                mfa_verified BOOLEAN DEFAULT 0,
                step_up_verified_at TEXT,
                pending_mfa_secret_encrypted TEXT
            )
        """)

        session_columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(sessions)")
        }
        if "pending_mfa_secret_encrypted" not in session_columns:
            connection.rollback()
            connection.close()
            raise RuntimeError(
                "Database schema migration required for secure MFA enrollment. "
                "Back up the database, then run migrate_db.py with its explicit path."
            )

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                actor TEXT NOT NULL,
                action TEXT NOT NULL,
                target TEXT,
                detail TEXT,
                status TEXT NOT NULL
            )
        """)

        user_columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(users)")
        }
        for col_name, col_def in (
            ("containment_state", "TEXT DEFAULT 'NORMAL'"),
            ("blocked_reason", "TEXT"),
            ("blocked_at", "TEXT"),
            ("unblocked_by", "TEXT"),
            ("unblocked_at", "TEXT"),
            ("unblock_category", "TEXT"),
            ("unblock_reason", "TEXT"),
            ("unblock_safety_score", "REAL"),
            ("decoy_observation_count", "INTEGER NOT NULL DEFAULT 0"),
        ):
            if col_name not in user_columns:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS sandbox_activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                event_type TEXT NOT NULL,
                target_resource TEXT,
                detail TEXT,
                suspicious INTEGER DEFAULT 0,
                severity TEXT DEFAULT 'MEDIUM',
                source_ip TEXT,
                created_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS file_access_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_uuid TEXT UNIQUE NOT NULL,
                username TEXT NOT NULL,
                user_department TEXT,
                filename TEXT NOT NULL,
                file_department TEXT,
                cross_department INTEGER DEFAULT 0,
                device TEXT,
                status TEXT NOT NULL,
                approval_timeout_seconds INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                resolved_at TEXT,
                resolved_by TEXT,
                admin_note TEXT,
                risk_score REAL,
                effective_risk REAL,
                trust_score REAL,
                response_mode TEXT,
                trace_id TEXT,
                generated_path TEXT,
                downloaded INTEGER DEFAULT 0
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS file_pre_approvals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pre_approval_uuid TEXT UNIQUE NOT NULL,
                username TEXT NOT NULL,
                filename TEXT NOT NULL,
                approved_by TEXT NOT NULL,
                note TEXT,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                created_at TEXT NOT NULL,
                used_at TEXT
            )
        """)

        connection.commit()

        connection.close()

    def add_user(
        self,
        username,
        role,
        department,
        device="web-client",
        location="Corporate HQ",
        full_name=None,
        email=None,
        password_hash=None,
        account_status="ACTIVE",
        must_change_password=0,
        mfa_enabled=0,
        sensitivity_ceiling=1.0,
        resource_scope="ALL",
        temporary_password_expires_at=None,
        mfa_secret_encrypted=None,
        transaction_hook=None
    ):

        connection = sqlite3.connect(
            self.database_path
        )

        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.cursor()
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()

            cursor.execute("""
            INSERT INTO users
            (
                username,
                role,
                department,
                device,
                location,
                full_name,
                email,
                password_hash,
                account_status,
                must_change_password,
                mfa_enabled,
                sensitivity_ceiling,
                resource_scope,
                temporary_password_expires_at,
                mfa_secret_encrypted,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                username,
                role,
                department,
                device,
                location,
                full_name or username,
                email or f"{username}@adcs.local",
                password_hash,
                account_status,
                must_change_password,
                mfa_enabled,
                sensitivity_ceiling,
                resource_scope,
                temporary_password_expires_at,
                mfa_secret_encrypted,
                now
            ))

            u_id = cursor.lastrowid
            formatted_uid = f"ADCS-U-{u_id:06d}"
            cursor.execute(
                "UPDATE users SET user_id = ? WHERE id = ? AND (user_id IS NULL OR user_id = '')",
                (formatted_uid, u_id),
            )
            if transaction_hook is not None:
                transaction_hook(connection, u_id, formatted_uid)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return u_id

    def add_file(
        self,
        filename,
        owner_department,
        sensitivity,
        file_type,
        access_scope="ALL",
        status="ENABLED",
        transaction_hook=None
    ):

        connection = sqlite3.connect(
            self.database_path
        )

        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.cursor()
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()

            cursor.execute("""
            INSERT INTO protected_files
            (
                filename,
                owner_department,
                sensitivity,
                file_type,
                access_scope,
                status,
                created_at,
                modified_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                filename, owner_department, sensitivity, file_type,
                access_scope, status, now, now,
            ))

            f_id = cursor.lastrowid
            formatted_rid = f"ADCS-F-{f_id:06d}"
            cursor.execute(
                "UPDATE protected_files SET resource_id = ? WHERE id = ? AND (resource_id IS NULL OR resource_id = '')",
                (formatted_rid, f_id),
            )
            if transaction_hook is not None:
                transaction_hook(connection, f_id, formatted_rid)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return f_id

    def get_file_by_filename(self, filename):
        connection = sqlite3.connect(self.database_path)
        cursor = connection.cursor()
        cursor.execute("""
            SELECT id, resource_id, filename, owner_department, sensitivity,
                   file_type, access_scope, status, created_at, modified_at
            FROM protected_files WHERE filename = ? COLLATE NOCASE
        """, (filename,))
        row = cursor.fetchone()
        connection.close()
        if not row:
            return None
        return {
            "id": row[0],
            "resource_id": row[1] or f"ADCS-F-{row[0]:06d}",
            "filename": row[2],
            "owner_department": row[3],
            "sensitivity": row[4],
            "file_type": row[5],
            "access_scope": row[6],
            "status": row[7],
            "created_at": row[8],
            "modified_at": row[9]
        }

    def get_users(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                user_id,
                username,
                full_name,
                email,
                role,
                department,
                device,
                location,
                account_status,
                must_change_password,
                mfa_enabled,
                sensitivity_ceiling,
                resource_scope,
                created_at,
                last_login,
                containment_state,
                blocked_reason,
                blocked_at,
                unblocked_by,
                unblocked_at,
                unblock_category,
                unblock_reason,
                unblock_safety_score
            FROM users
            ORDER BY username
        """)

        rows = cursor.fetchall()

        connection.close()

        users = []

        for row in rows:

            users.append({
                "id": row[0],
                "user_id": row[1] or f"ADCS-U-{row[0]:06d}",
                "username": row[2],
                "full_name": row[3] or row[2],
                "email": row[4] or f"{row[2]}@adcs.local",
                "role": row[5],
                "department": row[6],
                "device": row[7],
                "location": row[8],
                "account_status": _account_status_for_admin(row[9]),
                "must_change_password": bool(row[10]),
                "mfa_enabled": bool(row[11]),
                "sensitivity_ceiling": row[12] if row[12] is not None else 1.0,
                "resource_scope": row[13],
                "created_at": row[14],
                "last_login": row[15],
                "containment_state": row[16] or "NORMAL",
                "blocked_reason": row[17],
                "blocked_at": row[18],
                "unblocked_by": row[19],
                "unblocked_at": row[20],
                "unblock_category": row[21],
                "unblock_reason": row[22],
                "unblock_safety_score": row[23],
            })

        return users

    def get_user_by_id(self, user_id: int):
        connection = sqlite3.connect(self.database_path)
        cursor = connection.cursor()
        cursor.execute("""
            SELECT
                id, user_id, username, full_name, email, role, department,
                device, location, account_status, must_change_password,
                mfa_enabled, sensitivity_ceiling, resource_scope, created_at, last_login,
                containment_state, blocked_reason, blocked_at, unblocked_by, unblocked_at,
                unblock_category, unblock_reason, unblock_safety_score
            FROM users WHERE id = ?
        """, (user_id,))
        row = cursor.fetchone()
        connection.close()
        if not row:
            return None
        return {
            "id": row[0],
            "user_id": row[1] or f"ADCS-U-{row[0]:06d}",
            "username": row[2],
            "full_name": row[3] or row[2],
            "email": row[4] or f"{row[2]}@adcs.local",
            "role": row[5],
            "department": row[6],
            "device": row[7],
            "location": row[8],
            "account_status": _account_status_for_admin(row[9]),
            "must_change_password": bool(row[10]),
            "mfa_enabled": bool(row[11]),
            "sensitivity_ceiling": row[12] if row[12] is not None else 1.0,
            "resource_scope": row[13],
            "created_at": row[14],
            "last_login": row[15],
            "containment_state": row[16] or "NORMAL",
            "blocked_reason": row[17],
            "blocked_at": row[18],
            "unblocked_by": row[19],
            "unblocked_at": row[20],
            "unblock_category": row[21],
            "unblock_reason": row[22],
            "unblock_safety_score": row[23],
        }

    def get_files(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                resource_id,
                filename,
                owner_department,
                sensitivity,
                file_type,
                access_scope,
                status,
                created_at,
                modified_at
            FROM protected_files
            ORDER BY filename
        """)

        rows = cursor.fetchall()

        connection.close()

        files = []

        for row in rows:

            files.append({
                "id": row[0],
                "resource_id": row[1] or f"ADCS-F-{row[0]:06d}",
                "filename": row[2],
                "owner_department": row[3],
                "sensitivity": row[4],
                "file_type": row[5],
                "access_scope": row[6],
                "status": row[7],
                "created_at": row[8],
                "modified_at": row[9]
            })

        return files

    def get_file_by_id(self, file_id: int):
        connection = sqlite3.connect(self.database_path)
        cursor = connection.cursor()
        cursor.execute("""
            SELECT id, resource_id, filename, owner_department, sensitivity, file_type, access_scope, status, created_at, modified_at
            FROM protected_files WHERE id = ?
        """, (file_id,))
        row = cursor.fetchone()
        connection.close()
        if not row:
            return None
        return {
            "id": row[0],
            "resource_id": row[1] or f"ADCS-F-{row[0]:06d}",
            "filename": row[2],
            "owner_department": row[3],
            "sensitivity": row[4],
            "file_type": row[5],
            "access_scope": row[6],
            "status": row[7],
            "created_at": row[8],
            "modified_at": row[9]
        }

    def update_user(self, user_id: int, updates: dict, transaction_hook=None):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            fields = []
            values = []
            allowed_fields = (
                "role", "department", "device", "location", "full_name", "email",
                "account_status", "must_change_password", "mfa_enabled",
                "sensitivity_ceiling", "resource_scope", "last_login"
            )
            for k in allowed_fields:
                if k in updates:
                    fields.append(f"{k} = ?")
                    values.append(updates[k])
            if fields:
                values.append(user_id)
                connection.execute(f"UPDATE users SET {', '.join(fields)} WHERE id = ?", tuple(values))
            if transaction_hook is not None:
                transaction_hook(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def deactivate_user(self, user_id: int, transaction_hook=None):
        self.update_user(user_id, {"account_status": "DISABLED"}, transaction_hook)

    def activate_user(self, user_id: int, transaction_hook=None):
        self.update_user(user_id, {"account_status": "ACTIVE"}, transaction_hook)

    def set_user_sandboxed(self, username: str, connection=None):
        """Place an active user into the controlled deception sandbox."""
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
            connection.execute("BEGIN IMMEDIATE")
        try:
            connection.execute(
                """
                UPDATE users
                SET containment_state = 'SANDBOXED',
                    decoy_observation_count = 0
                WHERE username = ? AND account_status = 'ACTIVE'
                """,
                (username,),
            )
            if owns_connection:
                connection.commit()
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()

    def block_user(self, username: str, reason: str, transaction_hook=None, connection=None):
        """Immediately block a user account and revoke all active sessions."""
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
            connection.execute("BEGIN IMMEDIATE")
        try:
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            connection.execute(
                """
                UPDATE users
                SET account_status = 'BLOCKED',
                    containment_state = 'BLOCKED',
                    blocked_reason = ?,
                    blocked_at = ?
                WHERE username = ?
                """,
                (reason, now, username),
            )
            connection.execute("DELETE FROM sessions WHERE username = ?", (username,))
            if transaction_hook is not None:
                transaction_hook(connection)
            if owns_connection:
                connection.commit()
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()

    def unblock_user(
        self,
        user_id: int,
        admin_username: str,
        unblock_category: str = "VERIFIED_FALSE_POSITIVE",
        unblock_reason: str = "",
        unblock_safety_score: float = 0.90,
        transaction_hook=None,
    ):
        """Restore a blocked user to ACTIVE/NORMAL state on explicit admin approval."""
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            connection.execute(
                """
                UPDATE users
                SET account_status = 'ACTIVE',
                    containment_state = 'NORMAL',
                    decoy_observation_count = 0,
                    blocked_reason = NULL,
                    blocked_at = NULL,
                    unblocked_by = ?,
                    unblocked_at = ?,
                    unblock_category = ?,
                    unblock_reason = ?,
                    unblock_safety_score = ?,
                    failed_login_attempts = 0,
                    locked_until = NULL
                WHERE id = ?
                """,
                (
                    admin_username,
                    now,
                    unblock_category,
                    unblock_reason,
                    unblock_safety_score,
                    user_id,
                ),
            )
            if transaction_hook is not None:
                transaction_hook(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def unsandbox_user(
        self,
        user_id: int,
        admin_username: str,
        unblock_category: str = "VERIFIED_FALSE_POSITIVE",
        unblock_reason: str = "",
        unblock_safety_score: float = 0.90,
        transaction_hook=None,
    ):
        """Release a sandboxed user back to NORMAL containment on explicit admin approval."""
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            connection.execute(
                """
                UPDATE users
                SET containment_state = 'NORMAL',
                    decoy_observation_count = 0,
                    unblocked_by = ?,
                    unblocked_at = ?,
                    unblock_category = ?,
                    unblock_reason = ?,
                    unblock_safety_score = ?
                WHERE id = ?
                """,
                (
                    admin_username,
                    now,
                    unblock_category,
                    unblock_reason,
                    unblock_safety_score,
                    user_id,
                ),
            )
            if transaction_hook is not None:
                transaction_hook(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_decoy_observation_count(self, username: str) -> int:
        """Return how many DECOY-qualifying requests have been observed in MEDIUM mode."""
        connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute(
                "SELECT decoy_observation_count FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            return int(row[0] or 0) if row else 0
        except sqlite3.OperationalError:
            return 0
        finally:
            connection.close()

    def increment_decoy_observation_count(self, username: str, connection=None) -> int:
        """Increment and return the user's DECOY observation count."""
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
            connection.execute("BEGIN IMMEDIATE")
        try:
            connection.execute(
                """
                UPDATE users
                SET decoy_observation_count = COALESCE(decoy_observation_count, 0) + 1
                WHERE username = ?
                """,
                (username,),
            )
            row = connection.execute(
                "SELECT decoy_observation_count FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            if owns_connection:
                connection.commit()
            return int(row[0] or 0) if row else 0
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()

    def get_unblock_safety_score(self, username: str) -> float | None:
        """Return the safety score recorded when a previously blocked user was unblocked."""
        connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute(
                "SELECT unblock_safety_score FROM users WHERE username = ?",
                (username,),
            ).fetchone()
            if not row or row[0] is None:
                return None
            return float(row[0])
        finally:
            connection.close()

    def record_sandbox_activity(
        self,
        username: str,
        event_type: str,
        target_resource: str | None = None,
        detail: str | None = None,
        suspicious: bool = False,
        severity: str = "MEDIUM",
        source_ip: str | None = None,
        connection=None,
    ) -> int:
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
            connection.execute("BEGIN IMMEDIATE")
        try:
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            cursor = connection.cursor()
            cursor.execute(
                """
                INSERT INTO sandbox_activity (
                    username, event_type, target_resource, detail,
                    suspicious, severity, source_ip, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    username,
                    event_type,
                    target_resource,
                    detail,
                    1 if suspicious else 0,
                    severity,
                    source_ip,
                    now,
                ),
            )
            row_id = cursor.lastrowid
            if owns_connection:
                connection.commit()
            return row_id
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()

    def get_sandbox_activity(self, username: str | None = None, limit: int = 100):
        connection = sqlite3.connect(self.database_path)
        cursor = connection.cursor()
        if username:
            cursor.execute(
                """
                SELECT id, username, event_type, target_resource, detail,
                       suspicious, severity, source_ip, created_at
                FROM sandbox_activity
                WHERE username = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (username, limit),
            )
        else:
            cursor.execute(
                """
                SELECT id, username, event_type, target_resource, detail,
                       suspicious, severity, source_ip, created_at
                FROM sandbox_activity
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
        rows = cursor.fetchall()
        connection.close()
        return [
            {
                "id": row[0],
                "username": row[1],
                "event_type": row[2],
                "target_resource": row[3],
                "detail": row[4],
                "suspicious": bool(row[5]),
                "severity": row[6],
                "source_ip": row[7],
                "created_at": row[8],
            }
            for row in rows
        ]

    def update_user_security_fields(self, user_id: int, updates: dict, transaction_hook=None):
        allowed_fields = {
            "password_hash",
            "temporary_password_expires_at",
            "mfa_secret_encrypted",
            "mfa_enabled",
            "must_change_password",
        }
        if not updates or not set(updates).issubset(allowed_fields):
            raise ValueError("Unsupported account security field.")
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            assignments = ", ".join(f"{field} = ?" for field in updates)
            connection.execute(
                f"UPDATE users SET {assignments} WHERE id = ?",
                (*updates.values(), user_id),
            )
            if transaction_hook is not None:
                transaction_hook(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def update_file(self, file_id: int, updates: dict, transaction_hook=None):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            fields = []
            values = []
            for k in ("owner_department", "sensitivity", "file_type", "access_scope", "status"):
                if k in updates:
                    fields.append(f"{k} = ?")
                    values.append(updates[k])
            if fields:
                values.append(file_id)
                connection.execute(f"UPDATE protected_files SET {', '.join(fields)} WHERE id = ?", tuple(values))
            if transaction_hook is not None:
                transaction_hook(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def delete_file(self, file_id: int, transaction_hook=None):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM protected_files WHERE id = ?", (file_id,))
            if transaction_hook is not None:
                transaction_hook(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_settings(self):
        connection = sqlite3.connect(self.database_path)
        cursor = connection.cursor()
        cursor.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT, category TEXT, updated_at TEXT)")
        cursor.execute("SELECT key, value, category FROM settings")
        rows = cursor.fetchall()
        connection.close()
        settings = {}
        for r in rows:
            settings[r[0]] = {"value": r[1], "category": r[2]}
        defaults = {
            "risk_threshold_moderate": {"value": "0.40", "category": "risk"},
            "risk_threshold_high": {"value": "0.70", "category": "risk"},
            "suspicious_anomaly_threshold": {"value": "0.95", "category": "behavior"},
            "high_anomaly_threshold": {"value": "0.99", "category": "behavior"},
        }
        # Only report settings that are validated and consumed by runtime
        # behavior. Security/session configuration remains environment policy.
        return {key: settings.get(key, value) for key, value in defaults.items()}

    def update_settings(self, updates: dict, transaction_hook=None):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT, category TEXT, updated_at TEXT)")
            now = datetime.datetime.now(datetime.timezone.utc).isoformat()
            for key, val in updates.items():
                value_str = str(val.get("value", val) if isinstance(val, dict) else val)
                category_str = str(val.get("category", "general") if isinstance(val, dict) else "general")
                connection.execute("""
                    INSERT INTO settings (key, value, category, updated_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, category = excluded.category, updated_at = excluded.updated_at
                """, (key, value_str, category_str, now))
            if transaction_hook is not None:
                transaction_hook(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return self.get_settings()

    def get_audit_logs(self, limit=100, offset=0):
        connection = sqlite3.connect(self.database_path)
        cursor = connection.cursor()
        cursor.execute("CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, target TEXT, detail TEXT, status TEXT NOT NULL)")
        cursor.execute("SELECT COUNT(*) FROM audit_log")
        total = cursor.fetchone()[0]
        cursor.execute("SELECT id, timestamp, actor, action, target, detail, status FROM audit_log ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset))
        rows = cursor.fetchall()
        connection.close()
        logs = []
        for r in rows:
            logs.append({"id": r[0], "timestamp": r[1], "actor": r[2], "action": r[3], "target": r[4], "detail": r[5], "status": r[6]})
        return {"count": total, "audit_log": logs}

    def get_alert_status_history(self, alert_id):
        connection = sqlite3.connect(self.database_path)
        try:
            rows = connection.execute(
                """SELECT id, timestamp, actor, detail
                   FROM audit_log
                   WHERE action = 'ALERT_STATUS_UPDATED' AND target = ?
                   ORDER BY id ASC""",
                (str(alert_id),),
            ).fetchall()
        finally:
            connection.close()
        return [
            {"audit_id": row[0], "timestamp": row[1], "actor": row[2], "detail": row[3]}
            for row in rows
        ]

    # ========================================================
    # TIMED FILE ACCESS APPROVAL REQUESTS
    # ========================================================

    @staticmethod
    def _row_to_file_request(row) -> dict:
        return {
            "id": row[0],
            "request_uuid": row[1],
            "username": row[2],
            "user_department": row[3],
            "filename": row[4],
            "file_department": row[5],
            "cross_department": bool(row[6]),
            "device": row[7],
            "status": row[8],
            "approval_timeout_seconds": int(row[9]),
            "created_at": row[10],
            "expires_at": row[11],
            "resolved_at": row[12],
            "resolved_by": row[13],
            "admin_note": row[14],
            "risk_score": row[15],
            "effective_risk": row[16],
            "trust_score": row[17],
            "response_mode": row[18],
            "trace_id": row[19],
            "generated_path": row[20],
            "downloaded": bool(row[21]),
        }

    def create_file_access_request(
        self,
        *,
        request_uuid: str,
        username: str,
        user_department: str,
        filename: str,
        file_department: str,
        cross_department: bool,
        device: str,
        approval_timeout_seconds: int,
        created_at: str,
        expires_at: str,
        risk_score: float,
        effective_risk: float,
        trust_score: float,
    ) -> dict:
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                """
                INSERT INTO file_access_requests (
                    request_uuid, username, user_department, filename, file_department,
                    cross_department, device, status, approval_timeout_seconds,
                    created_at, expires_at, risk_score, effective_risk, trust_score
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'PENDING_ADMIN', ?, ?, ?, ?, ?, ?)
                """,
                (
                    request_uuid,
                    username,
                    user_department,
                    filename,
                    file_department,
                    1 if cross_department else 0,
                    device,
                    int(approval_timeout_seconds),
                    created_at,
                    expires_at,
                    float(risk_score),
                    float(effective_risk),
                    float(trust_score),
                ),
            )
            connection.commit()
        finally:
            connection.close()
        return self.get_file_access_request(request_uuid)

    def get_file_access_request(self, request_uuid: str) -> dict | None:
        connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute(
                """
                SELECT id, request_uuid, username, user_department, filename, file_department,
                       cross_department, device, status, approval_timeout_seconds,
                       created_at, expires_at, resolved_at, resolved_by, admin_note,
                       risk_score, effective_risk, trust_score, response_mode,
                       trace_id, generated_path, downloaded
                FROM file_access_requests
                WHERE request_uuid = ?
                """,
                (request_uuid,),
            ).fetchone()
            return self._row_to_file_request(row) if row else None
        finally:
            connection.close()

    def list_pending_file_access_requests(self) -> list[dict]:
        connection = sqlite3.connect(self.database_path)
        try:
            rows = connection.execute(
                """
                SELECT id, request_uuid, username, user_department, filename, file_department,
                       cross_department, device, status, approval_timeout_seconds,
                       created_at, expires_at, resolved_at, resolved_by, admin_note,
                       risk_score, effective_risk, trust_score, response_mode,
                       trace_id, generated_path, downloaded
                FROM file_access_requests
                WHERE status = 'PENDING_ADMIN'
                ORDER BY id DESC
                """
            ).fetchall()
            return [self._row_to_file_request(r) for r in rows]
        finally:
            connection.close()

    def list_user_file_access_requests(self, username: str, limit: int = 25) -> list[dict]:
        connection = sqlite3.connect(self.database_path)
        try:
            rows = connection.execute(
                """
                SELECT id, request_uuid, username, user_department, filename, file_department,
                       cross_department, device, status, approval_timeout_seconds,
                       created_at, expires_at, resolved_at, resolved_by, admin_note,
                       risk_score, effective_risk, trust_score, response_mode,
                       trace_id, generated_path, downloaded
                FROM file_access_requests
                WHERE username = ?
                ORDER BY id DESC
                LIMIT ?
                """,
                (username, limit),
            ).fetchall()
            return [self._row_to_file_request(r) for r in rows]
        finally:
            connection.close()

    def count_user_modified_requests(self, username: str, cross_department_only: bool = False) -> int:
        connection = sqlite3.connect(self.database_path)
        try:
            if cross_department_only:
                row = connection.execute(
                    """
                    SELECT COUNT(*) FROM file_access_requests
                    WHERE username = ? AND cross_department = 1 AND response_mode = 'MODIFIED'
                    """,
                    (username,),
                ).fetchone()
            else:
                row = connection.execute(
                    """
                    SELECT COUNT(*) FROM file_access_requests
                    WHERE username = ? AND response_mode = 'MODIFIED'
                    """,
                    (username,),
                ).fetchone()
            return int(row[0]) if row else 0
        finally:
            connection.close()

    def resolve_file_access_request(
        self,
        request_uuid: str,
        *,
        status: str,
        resolved_by: str,
        response_mode: str,
        admin_note: str | None = None,
        trace_id: str | None = None,
        generated_path: str | None = None,
    ) -> dict | None:
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                """
                UPDATE file_access_requests
                SET status = ?,
                    resolved_at = ?,
                    resolved_by = ?,
                    admin_note = ?,
                    response_mode = ?,
                    trace_id = ?,
                    generated_path = ?
                WHERE request_uuid = ?
                """,
                (
                    status,
                    now,
                    resolved_by,
                    admin_note,
                    response_mode,
                    trace_id,
                    generated_path,
                    request_uuid,
                ),
            )
            connection.commit()
        finally:
            connection.close()
        return self.get_file_access_request(request_uuid)

    def mark_file_access_request_downloaded(self, request_uuid: str) -> None:
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "UPDATE file_access_requests SET downloaded = 1 WHERE request_uuid = ?",
                (request_uuid,),
            )
            connection.commit()
        finally:
            connection.close()

    def create_file_pre_approval(
        self,
        *,
        pre_approval_uuid: str,
        username: str,
        filename: str,
        approved_by: str,
        note: str | None = None,
    ) -> dict:
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                """
                INSERT INTO file_pre_approvals (
                    pre_approval_uuid, username, filename, approved_by, note, status, created_at
                ) VALUES (?, ?, ?, ?, ?, 'ACTIVE', ?)
                """,
                (pre_approval_uuid, username, filename, approved_by, note, now),
            )
            connection.commit()
        finally:
            connection.close()
        return {
            "pre_approval_uuid": pre_approval_uuid,
            "username": username,
            "filename": filename,
            "approved_by": approved_by,
            "note": note,
            "status": "ACTIVE",
            "created_at": now,
            "used_at": None,
        }

    def list_file_pre_approvals(
        self,
        *,
        username: str | None = None,
        status: str | None = None,
    ) -> list[dict]:
        connection = sqlite3.connect(self.database_path)
        try:
            clauses = []
            params: list[str] = []
            if username is not None:
                clauses.append("username = ?")
                params.append(username)
            if status is not None:
                clauses.append("status = ?")
                params.append(status)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            rows = connection.execute(
                f"""
                SELECT pre_approval_uuid, username, filename, approved_by, note, status, created_at, used_at
                FROM file_pre_approvals
                {where}
                ORDER BY id DESC
                """,
                params,
            ).fetchall()
            return [
                {
                    "pre_approval_uuid": r[0],
                    "username": r[1],
                    "filename": r[2],
                    "approved_by": r[3],
                    "note": r[4],
                    "status": r[5],
                    "created_at": r[6],
                    "used_at": r[7],
                }
                for r in rows
            ]
        finally:
            connection.close()

    def get_active_pre_approval(self, username: str, filename: str) -> dict | None:
        connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute(
                """
                SELECT pre_approval_uuid, username, filename, approved_by, note, status, created_at, used_at
                FROM file_pre_approvals
                WHERE username = ? AND filename = ? AND status = 'ACTIVE'
                ORDER BY id DESC
                LIMIT 1
                """,
                (username, filename),
            ).fetchone()
            if not row:
                return None
            return {
                "pre_approval_uuid": row[0],
                "username": row[1],
                "filename": row[2],
                "approved_by": row[3],
                "note": row[4],
                "status": row[5],
                "created_at": row[6],
                "used_at": row[7],
            }
        finally:
            connection.close()

    def consume_file_pre_approval(self, pre_approval_uuid: str, connection=None) -> None:
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                """
                UPDATE file_pre_approvals
                SET status = 'USED', used_at = ?
                WHERE pre_approval_uuid = ? AND status = 'ACTIVE'
                """,
                (now, pre_approval_uuid),
            )
            if owns_connection:
                connection.commit()
        finally:
            if owns_connection:
                connection.close()

    def revoke_file_pre_approval(self, pre_approval_uuid: str) -> bool:
        connection = sqlite3.connect(self.database_path)
        try:
            cur = connection.execute(
                """
                UPDATE file_pre_approvals
                SET status = 'REVOKED'
                WHERE pre_approval_uuid = ? AND status = 'ACTIVE'
                """,
                (pre_approval_uuid,),
            )
            connection.commit()
            return cur.rowcount > 0
        finally:
            connection.close()
