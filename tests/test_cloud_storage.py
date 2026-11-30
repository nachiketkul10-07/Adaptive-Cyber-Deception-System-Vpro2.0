import pytest
from pathlib import Path

from adcs.storage.cloud_storage import (
    BaseDecoyStorage,
    LocalDecoyStorage,
    S3DecoyStorage,
    get_decoy_storage,
)


def test_local_decoy_storage_lifecycle(tmp_path):
    storage_dir = tmp_path / "decoys"
    storage = LocalDecoyStorage(storage_dir)

    # Store bytes
    raw_content = b"Mock Decoy Financial Data 2026"
    dest_key = "subfolder/decoy_report.csv"
    uri = storage.store_bytes(raw_content, dest_key)

    assert storage.exists(dest_key) is True
    assert Path(uri).exists()
    assert Path(uri).read_bytes() == raw_content

    # Retrieve to another file
    target_copy = tmp_path / "downloads" / "recovered.csv"
    retrieved = storage.retrieve_file(dest_key, target_copy)
    assert retrieved.exists()
    assert retrieved.read_bytes() == raw_content


def test_local_decoy_storage_traversal_protection(tmp_path):
    storage_dir = tmp_path / "decoys"
    storage = LocalDecoyStorage(storage_dir)

    with pytest.raises(PermissionError):
        storage.store_bytes(b"bad", "../../escaped.txt")


def test_decoy_storage_factory(tmp_path, monkeypatch):
    monkeypatch.setenv("ADCS_STORAGE_BACKEND", "local")
    monkeypatch.setenv("ADCS_DECOY_FOLDER", str(tmp_path / "factory_decoys"))

    storage = get_decoy_storage()
    assert isinstance(storage, LocalDecoyStorage)

    monkeypatch.setenv("ADCS_STORAGE_BACKEND", "s3")
    monkeypatch.setenv("ADCS_S3_BUCKET", "my-test-bucket")
    s3_storage = get_decoy_storage()
    assert isinstance(s3_storage, S3DecoyStorage)
    assert s3_storage.bucket_name == "my-test-bucket"
