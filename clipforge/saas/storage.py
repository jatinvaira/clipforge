"""Pluggable object storage (Local filesystem with signed URLs, or S3 / Cloudflare R2 / MinIO)."""
from __future__ import annotations

import shutil
from pathlib import Path

from .crypto import sign_media_token
from .settings import settings


class StorageBackend:
    def put_file(self, key: str, src: Path, content_type: str = "application/octet-stream") -> str:
        raise NotImplementedError

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        raise NotImplementedError

    def download_to(self, key: str, dest: Path) -> Path:
        raise NotImplementedError

    def local_path(self, key: str) -> Path:
        raise NotImplementedError

    def delete(self, key: str) -> None:
        raise NotImplementedError

    def exists(self, key: str) -> bool:
        raise NotImplementedError

    def signed_url(self, key: str, expires_sec: int = 3600) -> str:
        raise NotImplementedError


def _clean_key(key: str) -> str:
    norm = "/".join(p for p in key.replace("\\", "/").split("/") if p and p not in (".", ".."))
    if not norm:
        raise ValueError("Invalid storage key")
    return norm


class LocalStorage(StorageBackend):
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        p = (self.root / _clean_key(key)).resolve()
        if self.root not in p.parents and p != self.root:
            raise ValueError("Storage path traversal rejected")
        return p

    def put_file(self, key: str, src: Path, content_type: str = "application/octet-stream") -> str:
        dest = self._path(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        return _clean_key(key)

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        dest = self._path(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return _clean_key(key)

    def download_to(self, key: str, dest: Path) -> Path:
        src = self._path(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        return dest

    def local_path(self, key: str) -> Path:
        return self._path(key)

    def delete(self, key: str) -> None:
        p = self._path(key)
        p.unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def signed_url(self, key: str, expires_sec: int = 3600) -> str:
        clean = _clean_key(key)
        sig, exp = sign_media_token(clean, expires_sec=expires_sec)
        return f"/api/v1/media/{clean}?sig={sig}&exp={exp}"


class S3Storage(StorageBackend):
    def __init__(self) -> None:
        import boto3
        from botocore.config import Config

        kwargs: dict = {
            "region_name": settings.s3_region,
            "config": Config(signature_version="s3v4"),
        }
        if settings.s3_endpoint_url:
            kwargs["endpoint_url"] = settings.s3_endpoint_url
        if settings.s3_access_key and settings.s3_secret_key:
            kwargs["aws_access_key_id"] = settings.s3_access_key
            kwargs["aws_secret_access_key"] = settings.s3_secret_key
        self.client = boto3.client("s3", **kwargs)
        self.bucket = settings.s3_bucket
        self.cache_root = settings.storage_local_root / "_s3_cache"
        self.cache_root.mkdir(parents=True, exist_ok=True)

    def put_file(self, key: str, src: Path, content_type: str = "application/octet-stream") -> str:
        clean = _clean_key(key)
        self.client.upload_file(str(src), self.bucket, clean, ExtraArgs={"ContentType": content_type})
        return clean

    def put_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        clean = _clean_key(key)
        self.client.put_object(Bucket=self.bucket, Key=clean, Body=data, ContentType=content_type)
        return clean

    def download_to(self, key: str, dest: Path) -> Path:
        clean = _clean_key(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        self.client.download_file(self.bucket, clean, str(dest))
        return dest

    def local_path(self, key: str) -> Path:
        clean = _clean_key(key)
        cached = self.cache_root / clean
        if not cached.exists():
            self.download_to(clean, cached)
        return cached

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=_clean_key(key))

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=_clean_key(key))
            return True
        except Exception:
            return False

    def signed_url(self, key: str, expires_sec: int = 3600) -> str:
        clean = _clean_key(key)
        if settings.s3_public_url:
            return f"{settings.s3_public_url.rstrip('/')}/{clean}"
        return self.client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self.bucket, "Key": clean},
            ExpiresIn=expires_sec,
        )


def get_storage() -> StorageBackend:
    if settings.storage_backend == "s3" and settings.s3_bucket:
        return S3Storage()
    return LocalStorage(settings.storage_local_root)


storage = get_storage()
