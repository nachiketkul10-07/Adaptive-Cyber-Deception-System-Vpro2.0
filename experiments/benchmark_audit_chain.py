"""Measure ADCS audit append/verification scaling on a disposable SQLite DB.

This benchmark never opens a project database. It replaces ADCS_DB_PATH with a
temporary path before importing the authentication module and prints only
synthetic row counts and timing data.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import time


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=2000, help="Number of synthetic audit appends.")
    parser.add_argument(
        "--checkpoints",
        default="500,1000,2000",
        help="Comma-separated append counts at which to report timing (must not exceed --rows).",
    )
    parser.add_argument(
        "--temp-root",
        type=Path,
        default=None,
        help="Optional directory under which the disposable SQLite database is created.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional new JSON output file; existing files are never overwritten.",
    )
    args = parser.parse_args()
    if args.rows < 1:
        parser.error("--rows must be positive")
    try:
        checkpoints = sorted({int(value) for value in args.checkpoints.split(",") if value.strip()})
    except ValueError:
        parser.error("--checkpoints must be comma-separated integers")
    if not checkpoints or checkpoints[0] < 1 or checkpoints[-1] > args.rows:
        parser.error("checkpoints must be positive and no greater than --rows")
    temp_root = args.temp_root.expanduser().resolve() if args.temp_root else None
    output_path = args.output.expanduser().resolve() if args.output else None
    if output_path is not None:
        if output_path.exists():
            parser.error("--output already exists; choose a new path so no result is overwritten")
        if not output_path.parent.is_dir():
            parser.error("--output parent directory must already exist")
    if temp_root is not None:
        temp_root.mkdir(parents=True, exist_ok=True)

    if str(ROOT / "src") not in sys.path:
        sys.path.insert(0, str(ROOT / "src"))

    results = []
    with tempfile.TemporaryDirectory(prefix="adcs-audit-benchmark-", dir=temp_root) as temporary_directory:
        os.environ.update({
            "ADCS_DB_PATH": str(Path(temporary_directory) / "audit-benchmark.db"),
            "ADCS_SECRET_KEY": secrets.token_urlsafe(48),
            "ADCS_ENV": "benchmark",
        })
        from adcs.api.auth import audit, verify_audit_chain

        started = time.perf_counter()
        for row_number in range(1, args.rows + 1):
            audit("synthetic-benchmark", "BENCHMARK_EVENT", str(row_number), "synthetic row", "SUCCESS")
            if row_number in checkpoints:
                elapsed = time.perf_counter() - started
                verify_started = time.perf_counter()
                integrity = verify_audit_chain()
                verify_seconds = time.perf_counter() - verify_started
                if not integrity["valid"]:
                    raise RuntimeError(f"Audit chain failed verification at {row_number} rows.")
                results.append({
                    "rows": row_number,
                    "append_elapsed_seconds": round(elapsed, 4),
                    "average_appends_per_second": round(row_number / elapsed, 2),
                    "full_verify_seconds": round(verify_seconds, 4),
                })

    report = {
        "database": "temporary disposable SQLite database",
        "results": results,
        "limitations": [
            "Single-process local SQLite timing; not production hardware or concurrency evidence.",
            "Append timing includes full-chain verification performed before each audit write.",
        ],
    }
    serialized_report = json.dumps(report, indent=2)
    if output_path is not None:
        with output_path.open("x", encoding="utf-8") as stream:
            stream.write(serialized_report)
            stream.write("\n")
    print(serialized_report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
