import sqlite3
from datetime import datetime, timezone
from adcs.storage.db_config import DATABASE_PATH
from adcs.feedback.siem_dispatcher import get_alert_dispatcher


class AlertDatabase:

    def __init__(self, database_path=DATABASE_PATH):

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
        severity="HIGH",
        connection=None
    ):

        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)

        try:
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
                alert_type, trace_id, username, original_filename,
                generated_filename, datetime.now(timezone.utc).isoformat(), severity, "OPEN",
            ))
            alert_id = cursor.lastrowid
            if owns_connection:
                connection.commit()

            # Asynchronously dispatch alert to configured SIEM endpoints
            try:
                dispatcher = get_alert_dispatcher()
                dispatcher.dispatch_alert(
                    alert_id=alert_id,
                    alert_type=alert_type,
                    trace_id=trace_id,
                    username=username,
                    original_filename=original_filename,
                    generated_filename=generated_filename,
                    severity=severity,
                    status="OPEN",
                )
            except Exception:
                pass
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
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

    def get_alert_by_trace_id(self, trace_id):
        connection = sqlite3.connect(self.database_path)
        cursor = connection.cursor()
        cursor.execute("""
            SELECT id, alert_type, trace_id, username, original_filename,
                   generated_filename, detected_at, severity, status
            FROM security_alerts WHERE trace_id = ? ORDER BY id DESC LIMIT 1
        """, (trace_id,))
        row = cursor.fetchone()
        connection.close()
        if row is None:
            return None
        return {"id": row[0], "alert_type": row[1], "trace_id": row[2], "username": row[3], "original_filename": row[4], "generated_filename": row[5], "detected_at": row[6], "severity": row[7], "status": row[8]}

    def get_alert_by_id(self, alert_id):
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
            WHERE id = ?
        """, (alert_id,))
        row = cursor.fetchone()
        connection.close()
        if row is None:
            return None
        return {
            "id": row[0],
            "alert_type": row[1],
            "trace_id": row[2],
            "username": row[3],
            "original_filename": row[4],
            "generated_filename": row[5],
            "detected_at": row[6],
            "severity": row[7],
            "status": row[8]
        }

    def update_alert_status(self, alert_id, new_status, transaction_hook=None):
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("BEGIN IMMEDIATE")
            current = connection.execute(
                "SELECT status FROM security_alerts WHERE id = ?",
                (alert_id,),
            ).fetchone()
            if current is None:
                connection.rollback()
                return None
            cursor = connection.execute(
                "UPDATE security_alerts SET status = ? WHERE id = ?",
                (new_status, alert_id),
            )
            if cursor.rowcount == 0:
                connection.rollback()
                return None
            if transaction_hook is not None:
                transaction_hook(connection, current[0])
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return self.get_alert_by_id(alert_id)
