import sqlite3
from datetime import datetime


class AlertDatabase:

    def __init__(self, database_path="data/adcs.db"):

        self.database_path = database_path

        self.create_table()

    def create_table(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS security_alerts (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                alert_type TEXT NOT NULL,

                trace_id TEXT NOT NULL,

                username TEXT NOT NULL,

                original_filename TEXT NOT NULL,

                generated_filename TEXT NOT NULL,

                detected_at TEXT NOT NULL,

                severity TEXT NOT NULL,

                status TEXT NOT NULL

            )
        """)

        connection.commit()

        connection.close()

    def create_alert(
        self,
        alert_type,
        trace_id,
        username,
        original_filename,
        generated_filename,
        severity="HIGH"
    ):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            INSERT INTO security_alerts
            (
                alert_type,
                trace_id,
                username,
                original_filename,
                generated_filename,
                detected_at,
                severity,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            alert_type,
            trace_id,
            username,
            original_filename,
            generated_filename,
            datetime.now().isoformat(),
            severity,
            "OPEN"
        ))

        connection.commit()

        alert_id = cursor.lastrowid

        connection.close()

        return alert_id

    def get_alerts(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                id,
                alert_type,
                trace_id,
                username,
                original_filename,
                generated_filename,
                detected_at,
                severity,
                status
            FROM security_alerts
            ORDER BY detected_at DESC
        """)

        rows = cursor.fetchall()

        connection.close()

        alerts = []

        for row in rows:

            alerts.append({
                "id": row[0],
                "alert_type": row[1],
                "trace_id": row[2],
                "username": row[3],
                "original_filename": row[4],
                "generated_filename": row[5],
                "detected_at": row[6],
                "severity": row[7],
                "status": row[8]
            })

        return alerts