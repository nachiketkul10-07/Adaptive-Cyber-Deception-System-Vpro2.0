import asyncio
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.responses import FileResponse

from adcs.api.responses import GeneratedArtifactResponse
from adcs.deception.deception_engine import DeceptionEngine


def test_generated_artifact_is_removed_when_asgi_send_is_interrupted(monkeypatch):
    workspace = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix=".response-cleanup-", dir=workspace) as temp_root:
        artifact = Path(temp_root) / "response.txt"
        artifact.write_text("synthetic generated output", encoding="utf-8")
        _assert_interrupted_response_cleans_artifact(artifact, monkeypatch)


def test_concurrent_generated_artifacts_are_unique_and_cleaned(tmp_path):
    originals = tmp_path / "originals"
    generated = tmp_path / "generated"
    originals.mkdir()
    source = originals / "personnel.txt"
    source.write_text(
        "Employee: Alex Example\nEmployee ID: ADCS-DEMO-001\nSalary: 50000\n",
        encoding="utf-8",
    )
    engine = DeceptionEngine(generated)

    with ThreadPoolExecutor(max_workers=8) as executor:
        outputs = list(executor.map(engine.generate_decoy, [source] * 8))

    paths = [path for path, _trace_id in outputs]
    trace_ids = [trace_id for _path, trace_id in outputs]
    assert len(set(paths)) == 8
    assert len(set(trace_ids)) == 8
    assert all(path.is_file() for path in paths)
    try:
        for path, trace_id in outputs:
            content = path.read_bytes()
            assert trace_id.encode() not in content
            assert trace_id not in path.name
            assert "_DECOY_" not in path.name
            assert content != source.read_bytes()
    finally:
        for path in paths:
            path.unlink(missing_ok=True)

    assert all(not path.exists() for path in paths)


def _assert_interrupted_response_cleans_artifact(artifact: Path, monkeypatch):
    response = GeneratedArtifactResponse(artifact, filename=artifact.name)

    async def interrupted_file_response(self, scope, receive, send):
        raise OSError("simulated client disconnect during ASGI send")

    monkeypatch.setattr(FileResponse, "__call__", interrupted_file_response)
    with pytest.raises(OSError, match="simulated client disconnect"):
        asyncio.run(response({}, None, None))

    assert not artifact.exists()
