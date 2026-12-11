import hashlib
import sqlite3
from datetime import datetime
from pathlib import Path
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

                generated_sha256 TEXT,

                cache_key TEXT,

                response_mode TEXT NOT NULL,

                created_at TEXT NOT NULL,

                status TEXT NOT NULL

            )
        """)

        columns = {
            row[1] for row in cursor.execute("PRAGMA table_info(trace_records)")
        }
        if "generated_sha256" not in columns:
            cursor.execute("ALTER TABLE trace_records ADD COLUMN generated_sha256 TEXT")
        if "cache_key" not in columns:
            cursor.execute("ALTER TABLE trace_records ADD COLUMN cache_key TEXT")
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_trace_records_generated_sha256
            ON trace_records (generated_sha256)
        """)
        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_trace_records_cache_key
            ON trace_records (cache_key)
            WHERE cache_key IS NOT NULL
        """)

        connection.commit()

        connection.close()

    @staticmethod
    def sha256_bytes(raw_bytes):
        return hashlib.sha256(raw_bytes).hexdigest()

    @staticmethod
    def sha256_file(file_path):
        digest = hashlib.sha256()
        with Path(file_path).open("rb") as generated_file:
            for chunk in iter(lambda: generated_file.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def save_trace(
        self,
        trace_id,
        username,
        original_filename,
        generated_filename,
        response_mode,
        connection=None,
        generated_sha256=None,
        cache_key=None,
    ):
        if generated_sha256 is not None:
            try:
                digest_bytes = bytes.fromhex(generated_sha256)
            except (TypeError, ValueError) as error:
                raise ValueError("generated_sha256 must be a SHA-256 hex digest.") from error
            if len(digest_bytes) != hashlib.sha256().digest_size:
                raise ValueError("generated_sha256 must be a SHA-256 hex digest.")
        if cache_key is not None:
            if not isinstance(cache_key, str) or len(cache_key) != 64:
                raise ValueError("cache_key must be a SHA-256 hex digest.")
            try:
                bytes.fromhex(cache_key)
            except ValueError as error:
                raise ValueError("cache_key must be a SHA-256 hex digest.") from error
            if response_mode != "DECOY":
                raise ValueError("Only generated decoys can use a stable cache key.")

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
                generated_sha256,
                cache_key,
                response_mode,
                created_at,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trace_id,
                username,
                original_filename,
                generated_filename,
                generated_sha256,
                cache_key,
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

    def find_cached_decoy(self, cache_key, connection=None):
        owns_connection = connection is None
        if owns_connection:
            connection = sqlite3.connect(self.database_path)
        try:
            row = connection.execute("""
                SELECT
                    trace_id,
                    username,
                    original_filename,
                    generated_filename,
                    generated_sha256,
                    created_at,
                    status
                FROM trace_records
                WHERE cache_key = ? AND response_mode = 'DECOY'
            """, (cache_key,)).fetchone()
        finally:
            if owns_connection:
                connection.close()

        if row is None:
            return None
        return {
            "trace_id": row[0],
            "username": row[1],
            "original_filename": row[2],
            "generated_filename": row[3],
            "generated_sha256": row[4],
            "created_at": row[5],
            "status": row[6],
        }

    def find_traces_by_sha256(self, generated_sha256):
        connection = sqlite3.connect(self.database_path)
        try:
            rows = connection.execute("""
                SELECT
                    trace_id,
                    username,
                    original_filename,
                    generated_filename,
                    response_mode,
                    created_at,
                    status
                FROM trace_records
                WHERE generated_sha256 = ?
                ORDER BY created_at DESC
            """, (generated_sha256,)).fetchall()
        finally:
            connection.close()

        return [
            {
                "trace_id": row[0],
                "username": row[1],
                "original_filename": row[2],
                "generated_filename": row[3],
                "response_mode": row[4],
                "created_at": row[5],
                "status": row[6],
            }
            for row in rows
        ]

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
