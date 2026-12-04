from pathlib import Path

from adcs.deception.deception_engine import DeceptionEngine


def test_generate_text_decoy(tmp_path):

    original_file = tmp_path / "salary.txt"

    original_file.write_text(
        "Employee salary information\n"
        "Aryan 50000\n",
        encoding="utf-8"
    )

    decoy_folder = tmp_path / "decoys"

    engine = DeceptionEngine(
        decoy_folder
    )

    decoy_path, trace_id = engine.generate_decoy(
        original_file
    )

    assert decoy_path.exists()

    assert trace_id.startswith(
        "ADCS-"
    )

    content = decoy_path.read_text(
        encoding="utf-8"
    )

    assert "Trace ID:" not in content
    assert "ADCS SECURITY METADATA" not in content

    assert content != original_file.read_text(
        encoding="utf-8"
    )