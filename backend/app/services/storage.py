"""Unified document storage service supporting local filesystem and Amazon S3."""
from __future__ import annotations

from pathlib import Path, PurePosixPath
from typing import Any

from app.core.config import settings


def _parse_s3_uri(uri: str) -> tuple[str, str]:
    without_scheme = uri[len("s3://"):]
    bucket, _, key = without_scheme.partition("/")
    if not bucket or not key:
        raise ValueError(f"Invalid S3 storage URI: {uri}")
    return bucket, key


def _normalize_key(relative_key: str) -> str:
    clean = str(PurePosixPath(relative_key.replace("\\", "/").lstrip("/")))
    if clean.startswith("..") or "/../" in clean:
        raise ValueError("Invalid storage key path.")
    return clean


class StorageService:
    """Abstraction over local disk storage and private Amazon S3 buckets."""

    def __init__(self) -> None:
        self._s3_client: Any = None

    @property
    def backend(self) -> str:
        return (settings.STORAGE_BACKEND or "local").strip().lower()

    def _get_s3_client(self) -> Any:
        if self._s3_client is None:
            try:
                import boto3  # type: ignore[import-untyped]
            except ImportError as exc:
                raise RuntimeError(
                    "boto3 is required when STORAGE_BACKEND='s3'. Install boto3 or switch STORAGE_BACKEND='local'."
                ) from exc
            self._s3_client = boto3.client("s3", region_name=settings.AWS_REGION)
        return self._s3_client

    def save_bytes(self, relative_key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        key = _normalize_key(relative_key)
        if self.backend == "s3":
            bucket = settings.AWS_S3_BUCKET.strip()
            if not bucket:
                raise RuntimeError("AWS_S3_BUCKET must be configured when STORAGE_BACKEND='s3'.")
            self._get_s3_client().put_object(
                Bucket=bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                ServerSideEncryption="AES256",
            )
            return f"s3://{bucket}/{key}"

        root = settings.storage_path.resolve()
        dest = (root / key).resolve()
        if not str(dest).startswith(str(root)):
            raise ValueError("Storage path escapes root directory.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return str(dest)

    def exists(self, storage_ref: str) -> bool:
        if not storage_ref:
            return False
        if storage_ref.startswith("s3://"):
            bucket, key = _parse_s3_uri(storage_ref)
            try:
                self._get_s3_client().head_object(Bucket=bucket, Key=key)
                return True
            except Exception:
                return False
        return Path(storage_ref).exists()

    def read_bytes(self, storage_ref: str) -> bytes:
        if storage_ref.startswith("s3://"):
            bucket, key = _parse_s3_uri(storage_ref)
            resp = self._get_s3_client().get_object(Bucket=bucket, Key=key)
            return resp["Body"].read()
        return Path(storage_ref).read_bytes()

    def delete(self, storage_ref: str) -> None:
        if not storage_ref:
            return
        if storage_ref.startswith("s3://"):
            bucket, key = _parse_s3_uri(storage_ref)
            self._get_s3_client().delete_object(Bucket=bucket, Key=key)
            return
        Path(storage_ref).unlink(missing_ok=True)

    def presign_download_url(self, storage_ref: str, filename: str | None = None, expires_in: int = 300) -> str | None:
        if not storage_ref.startswith("s3://"):
            return None
        bucket, key = _parse_s3_uri(storage_ref)
        params: dict[str, Any] = {"Bucket": bucket, "Key": key}
        if filename:
            params["ResponseContentDisposition"] = f'attachment; filename="{filename}"'
        return self._get_s3_client().generate_presigned_url(
            "get_object",
            Params=params,
            ExpiresIn=expires_in,
        )


storage = StorageService()
