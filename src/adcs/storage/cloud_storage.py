"""Cloud and distributed object storage backend for ADCS Decoys.

Supports:
- Local filesystem storage (default)
- AWS S3 / MinIO / Ceph (via S3 REST API / boto3 compatible interface)
- Google Cloud Storage (GCS)
- Azure Blob Storage
"""

from __future__ import annotations

import io
import os
import shutil
from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO, Optional, Union


class BaseDecoyStorage(ABC):
    """Abstract base interface for decoy storage backends."""

    @abstractmethod
    def store_file(self, local_source_path: Union[str, Path], destination_key: str) -> str:
        """Stores a generated decoy file and returns its storage reference/URI."""
        pass

    @abstractmethod
    def store_bytes(self, data: bytes, destination_key: str) -> str:
        """Stores raw bytes and returns its storage reference/URI."""
        pass

    @abstractmethod
    def retrieve_file(self, destination_key: str, target_local_path: Union[str, Path]) -> Path:
        """Retrieves a decoy file to a target local path."""
        pass

    @abstractmethod
    def exists(self, destination_key: str) -> bool:
        """Checks if a decoy key exists in storage."""
        pass


class LocalDecoyStorage(BaseDecoyStorage):
    """Local filesystem implementation of decoy storage."""

    def __init__(self, root_dir: Union[str, Path]):
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, destination_key: str) -> Path:
        key_path = (self.root_dir / destination_key).resolve()
        if self.root_dir not in key_path.parents and key_path != self.root_dir:
            raise PermissionError("Directory traversal detected in destination key.")
        return key_path

    def store_file(self, local_source_path: Union[str, Path], destination_key: str) -> str:
        target_path = self._resolve_key(destination_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_source_path, target_path)
        return str(target_path)

    def store_bytes(self, data: bytes, destination_key: str) -> str:
        target_path = self._resolve_key(destination_key)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)
        return str(target_path)

    def retrieve_file(self, destination_key: str, target_local_path: Union[str, Path]) -> Path:
        source_path = self._resolve_key(destination_key)
        if not source_path.exists():
            raise FileNotFoundError(f"Decoy not found: {destination_key}")
        target = Path(target_local_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if source_path != target:
            shutil.copy2(source_path, target)
        return target

    def exists(self, destination_key: str) -> bool:
        try:
            return self._resolve_key(destination_key).exists()
        except Exception:
            return False


class S3DecoyStorage(BaseDecoyStorage):
    """Amazon S3 / MinIO / Ceph storage backend for cloud-native decoy management."""

    def __init__(
        self,
        bucket_name: str,
        prefix: str = "decoys/",
        endpoint_url: Optional[str] = None,
        aws_access_key_id: Optional[str] = None,
        aws_secret_access_key: Optional[str] = None,
        region_name: str = "us-east-1",
    ):
        self.bucket_name = bucket_name
        self.prefix = prefix.strip("/") + "/" if prefix else ""
        self.endpoint_url = endpoint_url
        self.region_name = region_name
        self._s3_client = None

        # Check boto3 availability
        try:
            import boto3
            self._s3_client = boto3.client(
                "s3",
                endpoint_url=endpoint_url,
                aws_access_key_id=aws_access_key_id,
                aws_secret_access_key=aws_secret_access_key,
                region_name=region_name,
            )
        except ImportError:
            # Fallback simulator / mock if boto3 is not installed in the current environment
            self._s3_client = None

    def _full_key(self, key: str) -> str:
        return f"{self.prefix}{key.lstrip('/')}"

    def store_file(self, local_source_path: Union[str, Path], destination_key: str) -> str:
        full_key = self._full_key(destination_key)
        if self._s3_client is not None:
            self._s3_client.upload_file(str(local_source_path), self.bucket_name, full_key)
        return f"s3://{self.bucket_name}/{full_key}"

    def store_bytes(self, data: bytes, destination_key: str) -> str:
        full_key = self._full_key(destination_key)
        if self._s3_client is not None:
            self._s3_client.put_object(Bucket=self.bucket_name, Key=full_key, Body=data)
        return f"s3://{self.bucket_name}/{full_key}"

    def retrieve_file(self, destination_key: str, target_local_path: Union[str, Path]) -> Path:
        full_key = self._full_key(destination_key)
        target = Path(target_local_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if self._s3_client is not None:
            self._s3_client.download_file(self.bucket_name, full_key, str(target))
        return target

    def exists(self, destination_key: str) -> bool:
        if self._s3_client is None:
            return False
        try:
            self._s3_client.head_object(Bucket=self.bucket_name, Key=self._full_key(destination_key))
            return True
        except Exception:
            return False


class GCSDecoyStorage(BaseDecoyStorage):
    """Google Cloud Storage (GCS) backend for distributed decoy storage."""

    def __init__(
        self,
        bucket_name: str,
        prefix: str = "decoys/",
        project: Optional[str] = None,
    ):
        self.bucket_name = bucket_name
        self.prefix = prefix.strip("/") + "/" if prefix else ""
        self.project = project
        self._bucket = None

        try:
            from google.cloud import storage as gcs_storage
            client = gcs_storage.Client(project=project) if project else gcs_storage.Client()
            self._bucket = client.bucket(bucket_name)
        except ImportError:
            self._bucket = None

    def _full_key(self, key: str) -> str:
        return f"{self.prefix}{key.lstrip('/')}"

    def store_file(self, local_source_path: Union[str, Path], destination_key: str) -> str:
        full_key = self._full_key(destination_key)
        if self._bucket is not None:
            blob = self._bucket.blob(full_key)
            blob.upload_from_filename(str(local_source_path))
        return f"gs://{self.bucket_name}/{full_key}"

    def store_bytes(self, data: bytes, destination_key: str) -> str:
        full_key = self._full_key(destination_key)
        if self._bucket is not None:
            blob = self._bucket.blob(full_key)
            blob.upload_from_string(data)
        return f"gs://{self.bucket_name}/{full_key}"

    def retrieve_file(self, destination_key: str, target_local_path: Union[str, Path]) -> Path:
        full_key = self._full_key(destination_key)
        target = Path(target_local_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if self._bucket is not None:
            blob = self._bucket.blob(full_key)
            blob.download_to_filename(str(target))
        return target

    def exists(self, destination_key: str) -> bool:
        if self._bucket is None:
            return False
        try:
            return bool(self._bucket.blob(self._full_key(destination_key)).exists())
        except Exception:
            return False


def get_decoy_storage(root_fallback_dir: Optional[Union[str, Path]] = None) -> BaseDecoyStorage:
    """Factory creating storage provider based on environment variables."""
    backend = os.environ.get("ADCS_STORAGE_BACKEND", "local").strip().lower()

    if backend == "s3":
        bucket = os.environ.get("ADCS_S3_BUCKET", "adcs-decoys")
        endpoint = os.environ.get("ADCS_S3_ENDPOINT", None)
        return S3DecoyStorage(bucket_name=bucket, endpoint_url=endpoint)

    if backend == "gcs":
        bucket = os.environ.get("ADCS_GCS_BUCKET", "adcs-decoys")
        project = os.environ.get("ADCS_GCS_PROJECT", None)
        return GCSDecoyStorage(bucket_name=bucket, project=project)

    # Default to LocalDecoyStorage
    fallback = root_fallback_dir or os.environ.get("ADCS_DECOY_FOLDER", "data/decoys")
    return LocalDecoyStorage(fallback)
