import sqlite3
from adcs.storage.db_config import DATABASE_PATH
from datetime import datetime


class TrustDatabase:

    def __init__(
        self,
        database_path=DATABASE_PATH
    ):

        self.database_path = database_path

        self.create_table()

    def create_table(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_trust (

                username TEXT PRIMARY KEY,

                trust_value REAL NOT NULL,

                last_risk_score REAL NOT NULL,

                updated_at TEXT NOT NULL

            )
        """)

        connection.commit()

        connection.close()

    def get_trust(self, username):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                trust_value
            FROM user_trust
            WHERE username = ?
        """, (username,))

        row = cursor.fetchone()

        connection.close()

        if row is None:

            return 0.5

        return row[0]

    def save_trust(
        self,
        username,
        trust_value,
        risk_score,
        updated_at
    ):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            INSERT OR REPLACE INTO user_trust
            (
                username,
                trust_value,
                last_risk_score,
                updated_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            username,
            trust_value,
            risk_score,
            updated_at
        ))

        connection.commit()

        connection.close()

    def update_from_risk(self, username, risk_score, learning_rate, updated_at=None, connection=None):
        """Apply one request's computed risk to the user's EW trust value."""
        if updated_at is None:
            updated_at = datetime.now().isoformat()

        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path, timeout=5.0)
        try:
            if owns_connection:
                connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT trust_value FROM user_trust WHERE username = ?", (username,)
            ).fetchone()
            old_trust = float(row[0]) if row else 0.5
            evidence_trust = 1.0 - risk_score
            new_trust = max(
                0.0,
                min(1.0, (1.0 - learning_rate) * old_trust + learning_rate * evidence_trust),
            )
            connection.execute(
                """INSERT INTO user_trust (username, trust_value, last_risk_score, updated_at)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(username) DO UPDATE SET
                     trust_value = excluded.trust_value,
                     last_risk_score = excluded.last_risk_score,
                     updated_at = excluded.updated_at""",
                (username, new_trust, risk_score, updated_at),
            )
            if owns_connection:
                connection.commit()
            return round(old_trust, 3), round(new_trust, 3)
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()

    def get_all_trust(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                username,
                trust_value,
                last_risk_score,
                updated_at
            FROM user_trust
            ORDER BY trust_value ASC
        """)

        rows = cursor.fetchall()

        connection.close()

        trust_records = []

        for row in rows:

            trust_records.append({
                "username": row[0],
                "trust_value": row[1],
                "last_risk_score": row[2],
                "updated_at": row[3]
            })

        return trust_records
