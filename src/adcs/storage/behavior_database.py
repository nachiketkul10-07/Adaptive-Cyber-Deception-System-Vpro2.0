import json
import sqlite3

from datetime import datetime

from pathlib import Path

from adcs.models.access_event import AccessEvent
from adcs.storage.db_config import DATABASE_PATH


def _decode_feature_snapshot(raw_value):
    try:
        value = json.loads(raw_value or "{}")
    except (TypeError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


class BehaviorDatabase:

    def __init__(self, db_path=DATABASE_PATH):

        self.db_path = Path(db_path)

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.create_table()

        self.upgrade_table()


    # ========================================================
    # DATABASE CONNECTION
    # ========================================================

    def get_connection(self):

        return sqlite3.connect(
            self.db_path
        )


    # ========================================================
    # CREATE TABLE
    # ========================================================

    def create_table(self):

        connection = self.get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS access_events (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                username TEXT NOT NULL,

                device TEXT NOT NULL,

                filename TEXT NOT NULL,

                timestamp TEXT NOT NULL,

                risk_score REAL NOT NULL,

                risk_level TEXT NOT NULL,

                trust_value REAL NOT NULL DEFAULT 0.5,

                effective_risk REAL NOT NULL DEFAULT 0.0,

                baseline_decision TEXT NOT NULL DEFAULT 'UNKNOWN',

                policy_name TEXT NOT NULL DEFAULT 'UNKNOWN',

                policy_reason TEXT NOT NULL DEFAULT '',

                response_mode TEXT NOT NULL DEFAULT 'UNKNOWN',

                trace_id TEXT,

                feature_snapshot TEXT NOT NULL DEFAULT '{}'

            )
            """
        )

        connection.commit()

        connection.close()


    # ========================================================
    # UPGRADE EXISTING TABLE
    # ========================================================

    def upgrade_table(self):

        connection = self.get_connection()

        cursor = connection.cursor()

        cursor.execute(
            "PRAGMA table_info(access_events)"
        )

        columns = cursor.fetchall()

        existing_columns = set()

        for column in columns:

            existing_columns.add(
                column[1]
            )


        new_columns = {

            "trust_value":
                "trust_value REAL NOT NULL DEFAULT 0.5",

            "effective_risk":
                "effective_risk REAL NOT NULL DEFAULT 0.0",

            "baseline_decision":
                "baseline_decision TEXT NOT NULL DEFAULT 'UNKNOWN'",

            "policy_name":
                "policy_name TEXT NOT NULL DEFAULT 'UNKNOWN'",

            "policy_reason":
                "policy_reason TEXT NOT NULL DEFAULT ''",

            "response_mode":
                "response_mode TEXT NOT NULL DEFAULT 'UNKNOWN'",

            "trace_id":
                "trace_id TEXT",

            "request_id":
                "request_id TEXT",

            "feature_snapshot":
                "feature_snapshot TEXT NOT NULL DEFAULT '{}'"
        }


        for column_name, column_definition in new_columns.items():

            if column_name not in existing_columns:

                cursor.execute(
                    f"""
                    ALTER TABLE access_events
                    ADD COLUMN {column_definition}
                    """
                )


        connection.commit()

        connection.close()


    # ========================================================
    # SAVE EVENT
    # ========================================================

    def save_event(self, event: AccessEvent, transaction_hook=None):
        connection = self.get_connection()
        try:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                """
                INSERT INTO access_events (
                    username, device, filename, timestamp, risk_score, risk_level,
                    trust_value, effective_risk, baseline_decision, policy_name,
                    policy_reason, response_mode, trace_id, request_id, feature_snapshot
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.username,
                    event.device,
                    event.filename,
                    event.timestamp.isoformat(),
                    event.risk_score,
                    event.risk_level,
                    event.trust_value,
                    event.effective_risk,
                    event.baseline_decision,
                    event.policy_name,
                    event.policy_reason,
                    event.response_mode,
                    event.trace_id,
                    event.request_id,
                    json.dumps(event.feature_snapshot or {}, sort_keys=True, separators=(",", ":"))
                ),
            )
            event_id = cursor.lastrowid
            if transaction_hook is not None:
                transaction_hook(connection, event_id)
            connection.commit()
            return event_id
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()


    # ========================================================
    # GET USER EVENTS
    # ========================================================

    def get_user_events(self, username):

        connection = self.get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT

                id,

                username,

                device,

                filename,

                timestamp,

                risk_score,

                risk_level,

                trust_value,

                effective_risk,

                baseline_decision,

                policy_name,

                policy_reason,

                response_mode,

                trace_id,

                feature_snapshot

            FROM access_events

            WHERE username = ?

            ORDER BY timestamp ASC, id ASC
            """,

            (username,)
        )

        rows = cursor.fetchall()

        connection.close()

        events = []


        for row in rows:

            event = AccessEvent(

                event_id=row[0],

                username=row[1],

                device=row[2],

                filename=row[3],

                timestamp=datetime.fromisoformat(
                    row[4]
                ),

                risk_score=row[5],

                risk_level=row[6],

                trust_value=row[7],

                effective_risk=row[8],

                baseline_decision=row[9],

                policy_name=row[10],

                policy_reason=row[11],

                response_mode=row[12],

                trace_id=row[13],

                feature_snapshot=_decode_feature_snapshot(row[14])
            )


            events.append(
                event
            )


        return events


    # ========================================================
    # GET EVENT BY TRACE ID
    # ========================================================

    def get_event_by_trace_id(self, trace_id):

        connection = self.get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT

                id

            FROM access_events

            WHERE trace_id = ?

            ORDER BY id DESC

            LIMIT 1
            """,

            (trace_id,)
        )

        row = cursor.fetchone()

        connection.close()


        if row is None:

            return None


        return row[0]

    def get_event_identity(self, event_id):
        """Return the owner and trace binding needed to authorize analyst feedback."""
        connection = self.get_connection()
        cursor = connection.cursor()
        cursor.execute(
            "SELECT id, username, trace_id FROM access_events WHERE id = ?",
            (event_id,),
        )
        row = cursor.fetchone()
        connection.close()
        if row is None:
            return None
        return {"event_id": row[0], "username": row[1], "trace_id": row[2]}

    def get_event_correlation_by_trace_id(self, trace_id):
        connection = self.get_connection()
        cursor = connection.cursor()
        cursor.execute("""
            SELECT id, request_id, username, filename, response_mode
            FROM access_events WHERE trace_id = ? ORDER BY id DESC LIMIT 1
        """, (trace_id,))
        row = cursor.fetchone()
        connection.close()
        if row is None:
            return None
        return {"event_id": row[0], "request_id": row[1], "username": row[2], "filename": row[3], "response_mode": row[4]}


    # ========================================================
    # GET ALL EVENTS
    # ========================================================

    def get_all_events(self):

        connection = self.get_connection()

        cursor = connection.cursor()

        cursor.execute(
            """
            SELECT

                id,

                username,

                device,

                filename,

                timestamp,

                risk_score,

                risk_level,

                trust_value,

                effective_risk,

                baseline_decision,

                policy_name,

                policy_reason,

                response_mode,

                trace_id,

                request_id,

                feature_snapshot

            FROM access_events

            ORDER BY timestamp DESC
            """
        )

        rows = cursor.fetchall()

        connection.close()

        events = []


        for row in rows:

            event = {

                "id": row[0],

                "username": row[1],

                "device": row[2],

                "filename": row[3],

                "timestamp": row[4],

                "risk_score": row[5],

                "risk_level": row[6],

                "trust_value": row[7],

                "effective_risk": row[8],

                "baseline_decision": row[9],

                "policy_name": row[10],

                "policy_reason": row[11],

                "response_mode": row[12],

                "trace_id": row[13],

                "request_id": row[14] if len(row) > 14 else None,

                "feature_snapshot": _decode_feature_snapshot(row[15]) if len(row) > 15 else {}
            }


            events.append(
                event
            )


        return events
