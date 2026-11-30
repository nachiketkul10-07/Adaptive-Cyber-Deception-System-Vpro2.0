import sqlite3
from datetime import datetime
from adcs.storage.db_config import DATABASE_PATH


class TraceDatabase:

    def __init__(self, database_path=DATABASE_PATH):

        self.database_path = database_path

        self.create_table()

    def create_table(self):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trace_records (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                trace_id TEXT UNIQUE NOT NULL,

                username TEXT NOT NULL,

                original_filename TEXT NOT NULL,

                generated_filename TEXT NOT NULL,

                response_mode TEXT NOT NULL,

                created_at TEXT NOT NULL,

                status TEXT NOT NULL

            )
        """)

        connection.commit()

        connection.close()

    def save_trace(
        self,
        trace_id,
        username,
        original_filename,
        generated_filename,
        response_mode,
        connection=None,
    ):
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("""
            INSERT INTO trace_records
            (
                trace_id,
                username,
                original_filename,
                generated_filename,
                response_mode,
                created_at,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                trace_id,
                username,
                original_filename,
                generated_filename,
                response_mode,
                datetime.now().isoformat(),
                "ACTIVE"
            ))
            if owns_connection:
                connection.commit()
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()

    def find_trace(self, trace_id):

        connection = sqlite3.connect(
            self.database_path
        )

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                trace_id,
                username,
                original_filename,
                generated_filename,
                response_mode,
                created_at,
                status
            FROM trace_records
            WHERE trace_id = ?
        """, (trace_id,))

        row = cursor.fetchone()

        connection.close()

        if row is None:

            return None

        return {
            "trace_id": row[0],
            "username": row[1],
            "original_filename": row[2],
            "generated_filename": row[3],
            "response_mode": row[4],
            "created_at": row[5],
            "status": row[6]
        }

    def get_all_traces(self):
        connection = sqlite3.connect(
            self.database_path
        )
        cursor = connection.cursor()
        cursor.execute("""
            SELECT
                trace_id,
                username,
                original_filename,
                generated_filename,
                response_mode,
                created_at,
                status
            FROM trace_records
            ORDER BY created_at DESC
        """)
        rows = cursor.fetchall()
        connection.close()
        traces = []
        for row in rows:
            traces.append({
                "trace_id": row[0],
                "username": row[1],
                "original_filename": row[2],
                "generated_filename": row[3],
                "response_mode": row[4],
                "created_at": row[5],
                "status": row[6]
            })
        return traces

    def update_status(self, trace_id, status, connection=None):
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
        try:
            cursor = connection.execute(
                "UPDATE trace_records SET status = ? WHERE trace_id = ?",
                (status, trace_id),
            )
            changed = cursor.rowcount
            if owns_connection:
                connection.commit()
        except Exception:
            if owns_connection:
                connection.rollback()
            raise
        finally:
            if owns_connection:
                connection.close()
        return changed > 0
