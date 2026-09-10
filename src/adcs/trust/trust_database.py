import sqlite3


class TrustDatabase:

    def __init__(
        self,
        database_path="data/adcs.db"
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