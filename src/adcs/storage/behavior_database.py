import sqlite3
from datetime import datetime

from adcs.models.access_event import AccessEvent


class BehaviorDatabase:

    def __init__(self, database_path="data/adcs.db"):

        self.database_path = database_path

        self.create_table()

    def create_table(self):

        connection = sqlite3.connect(self.database_path)

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS access_events (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                username TEXT NOT NULL,

                device TEXT NOT NULL,

                filename TEXT NOT NULL,

                timestamp TEXT NOT NULL,

                risk_score REAL NOT NULL,

                risk_level TEXT NOT NULL

            )
        """)

        connection.commit()

        connection.close()

    def save_event(self, event):

        connection = sqlite3.connect(self.database_path)

        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO access_events
            (
                username,
                device,
                filename,
                timestamp,
                risk_score,
                risk_level
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            event.username,
            event.device,
            event.filename,
            event.timestamp.isoformat(),
            event.risk_score,
            event.risk_level
        ))

        connection.commit()

        connection.close()

    def get_user_events(self, username):

        connection = sqlite3.connect(self.database_path)

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                username,
                device,
                filename,
                timestamp,
                risk_score,
                risk_level
            FROM access_events
            WHERE username = ?
            ORDER BY timestamp
        """, (username,))

        rows = cursor.fetchall()

        connection.close()

        events = []

        for row in rows:

            event = AccessEvent(
                username=row[0],
                device=row[1],
                filename=row[2],
                timestamp=datetime.fromisoformat(row[3]),
                risk_score=row[4],
                risk_level=row[5]
            )

            events.append(event)

        return events