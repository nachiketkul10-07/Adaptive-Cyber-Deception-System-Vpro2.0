import sqlite3

from adcs.feedback.trace_database import TraceDatabase


def test_existing_trace_records_migrate_and_match_exact_file_fingerprints(tmp_path):
    database_path = tmp_path / "existing.db"
    with sqlite3.connect(database_path) as connection:
        connection.execute("""
            CREATE TABLE trace_records (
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
        connection.execute("""
            INSERT INTO trace_records (
                trace_id, username, original_filename, generated_filename,
                response_mode, created_at, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            "ADCS-LEGACY",
            "analyst",
            "source.txt",
            "generated.txt",
            "DECOY",
            "2026-01-01T00:00:00",
            "ACTIVE",
        ))

    database = TraceDatabase(database_path)
    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(trace_records)")
        }
    assert "generated_sha256" in columns
    assert "cache_key" in columns
    assert database.find_trace("ADCS-LEGACY")["status"] == "ACTIVE"

    fingerprint = database.sha256_bytes(b"generated artifact")
    cache_key = database.sha256_bytes(b"user/resource/source-version")
    database.save_trace(
        "ADCS-NEW",
        "analyst",
        "source.txt",
        "generated-random.txt",
        "DECOY",
        generated_sha256=fingerprint,
        cache_key=cache_key,
    )
    matches = database.find_traces_by_sha256(fingerprint)
    assert [match["trace_id"] for match in matches] == ["ADCS-NEW"]
    assert database.find_cached_decoy(cache_key)["trace_id"] == "ADCS-NEW"
