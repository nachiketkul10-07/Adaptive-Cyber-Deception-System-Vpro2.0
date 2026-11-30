import sqlite3

from pathlib import Path

from datetime import datetime
from adcs.storage.db_config import DATABASE_PATH


class FeedbackDatabase:

    def __init__(self, db_path=DATABASE_PATH):

        self.db_path = Path(db_path)

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        self.create_table()


    # ========================================================
    # CONNECTION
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
            CREATE TABLE IF NOT EXISTS feedback_records (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                event_id INTEGER,

                username TEXT NOT NULL,

                feedback_type TEXT NOT NULL,

                feedback_score REAL NOT NULL,

                trace_id TEXT,

                details TEXT,

                created_at TEXT NOT NULL

            )
            """
        )


        connection.commit()

        connection.close()


    # ========================================================
    # SAVE FEEDBACK
    # ========================================================

    def save_feedback(
        self,
        event_id,
        username,
        feedback_type,
        feedback_score,
        trace_id=None,
        details=""
    ):

        connection = self.get_connection()

        cursor = connection.cursor()


        created_at = datetime.now().isoformat()


        cursor.execute(
            """
            INSERT INTO feedback_records (

                event_id,

                username,

                feedback_type,

                feedback_score,

                trace_id,

                details,

                created_at

            )

            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,

            (
                event_id,
                username,
                feedback_type,
                feedback_score,
                trace_id,
                details,
                created_at
            )
        )


        feedback_id = cursor.lastrowid


        connection.commit()

        connection.close()


        return feedback_id

    def record_feedback_and_update_trust(
        self, event_id, username, feedback_type, feedback_score, learning_rate,
        trace_id=None, details="", connection=None, transaction_hook=None
    ):
        """Persist validated evidence and its bounded trust effect atomically."""
        owns_connection = connection is None
        if owns_connection:
            connection = self.get_connection()
        try:
            if owns_connection:
                connection.execute("BEGIN IMMEDIATE")
            if feedback_type in {"MANUAL_SUSPICIOUS", "MANUAL_NORMAL"}:
                existing_assessment = connection.execute(
                    """SELECT 1 FROM feedback_records
                       WHERE event_id = ?
                         AND feedback_type IN ('MANUAL_SUSPICIOUS', 'MANUAL_NORMAL')
                       LIMIT 1""",
                    (event_id,),
                ).fetchone()
                if existing_assessment:
                    raise ValueError("This access event has already been processed as an analyst assessment.")
            if trace_id:
                existing = connection.execute(
                    "SELECT 1 FROM feedback_records WHERE feedback_type = ? AND trace_id = ? LIMIT 1",
                    (feedback_type, trace_id),
                ).fetchone()
            else:
                existing = connection.execute(
                    "SELECT 1 FROM feedback_records WHERE feedback_type = ? AND event_id = ? LIMIT 1",
                    (feedback_type, event_id),
                ).fetchone()
            if existing:
                raise ValueError("This evidence has already been processed.")

            connection.execute(
                """CREATE TABLE IF NOT EXISTS user_trust (
                    username TEXT PRIMARY KEY,
                    trust_value REAL NOT NULL,
                    last_risk_score REAL NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            trust_row = connection.execute(
                "SELECT trust_value, last_risk_score FROM user_trust WHERE username = ?", (username,)
            ).fetchone()
            old_trust = float(trust_row[0]) if trust_row else 0.5
            last_risk_score = float(trust_row[1]) if trust_row else 0.5
            new_trust = max(0.0, min(1.0, (1.0 - learning_rate) * old_trust + learning_rate * feedback_score))
            updated_at = datetime.now().isoformat()
            connection.execute(
                """INSERT INTO user_trust (username, trust_value, last_risk_score, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(username) DO UPDATE SET
                     trust_value = excluded.trust_value,
                     last_risk_score = excluded.last_risk_score,
                     updated_at = excluded.updated_at""",
                (username, new_trust, last_risk_score, updated_at),
            )
            cursor = connection.execute(
                """INSERT INTO feedback_records
                   (event_id, username, feedback_type, feedback_score, trace_id, details, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (event_id, username, feedback_type, feedback_score, trace_id, (details or "")[:1000], updated_at),
            )
            if transaction_hook is not None:
                transaction_hook(connection, cursor.lastrowid)
            if owns_connection:
                connection.commit()
            return cursor.lastrowid, round(old_trust, 3), round(new_trust, 3)
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()


    # ========================================================
    # GET ALL FEEDBACK
    # ========================================================

    def get_all_feedback(self):

        connection = self.get_connection()

        cursor = connection.cursor()


        cursor.execute(
            """
            SELECT

                id,

                event_id,

                username,

                feedback_type,

                feedback_score,

                trace_id,

                details,

                created_at

            FROM feedback_records

            ORDER BY created_at DESC
            """
        )


        rows = cursor.fetchall()

        connection.close()


        feedback = []


        for row in rows:

            feedback_record = {

                "id": row[0],

                "event_id": row[1],

                "username": row[2],

                "feedback_type": row[3],

                "feedback_score": row[4],

                "trace_id": row[5],

                "details": row[6],

                "created_at": row[7]
            }


            feedback.append(
                feedback_record
            )


        return feedback

    def get_user_feedback_types(self, username):
        """Return persisted feedback labels grouped by their bound access event."""
        connection = self.get_connection()
        try:
            rows = connection.execute(
                """SELECT event_id, feedback_type
                   FROM feedback_records
                   WHERE username = ? AND event_id IS NOT NULL
                   ORDER BY id ASC""",
                (username,),
            ).fetchall()
        finally:
            connection.close()

        labels = {}
        for event_id, feedback_type in rows:
            labels.setdefault(int(event_id), set()).add(str(feedback_type))
        return {event_id: tuple(sorted(types)) for event_id, types in labels.items()}
