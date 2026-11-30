import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]


def test_audit_benchmark_uses_disposable_db_and_does_not_overwrite_output(tmp_path):
    temp_root = tmp_path / "benchmark-temp"
    output = tmp_path / "benchmark.json"
    command = [
        sys.executable,
        str(ROOT / "experiments" / "benchmark_audit_chain.py"),
        "--rows",
        "3",
        "--checkpoints",
        "1,3",
        "--temp-root",
        str(temp_root),
        "--output",
        str(output),
    ]

    result = subprocess.run(command, capture_output=True, text=True, check=False, env=os.environ.copy())

    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["database"] == "temporary disposable SQLite database"
    assert [item["rows"] for item in report["results"]] == [1, 3]
    assert list(temp_root.iterdir()) == []

    repeat = subprocess.run(command, capture_output=True, text=True, check=False, env=os.environ.copy())
    assert repeat.returncode != 0
    assert "already exists" in repeat.stderr

