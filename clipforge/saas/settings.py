"""Centralized environment-driven configuration for ClipForge SaaS."""
from __future__ import annotations

import base64
import hashlib
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _load_env_files() -> None:
    """Load optional .env and secrets/keys.env without overriding existing env vars."""
    for candidate in (ROOT / ".env", ROOT / "secrets" / "keys.env"):
        if not candidate.exists():
            continue
        for line in candidate.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def _default_jwt_secret() -> str:
    env = os.environ.get("CLIPFORGE_JWT_SECRET") or os.environ.get("JWT_SECRET")
    if env:
        return env
    secret_file = ROOT / "data" / ".jwt_secret"
    secret_file.parent.mkdir(parents=True, exist_ok=True)
    if secret_file.exists():
        val = secret_file.read_text().strip()
        if val:
            return val
    val = secrets.token_urlsafe(48)
    secret_file.write_text(val)
    return val


def _normalize_db_url(raw: str) -> str:
    if raw.startswith("postgres://"):
        return raw.replace("postgres://", "postgresql+psycopg://", 1)
    if raw.startswith("postgresql://") and "+psycopg" not in raw:
        return raw.replace("postgresql://", "postgresql+psycopg://", 1)
    return raw


@dataclass
class Settings:
    database_url: str
    redis_url: str
    worker_mode: str
    storage_backend: str
    storage_local_root: Path
    s3_bucket: str
    s3_region: str
    s3_endpoint_url: str
    s3_access_key: str
    s3_secret_key: str
    s3_public_url: str
    jwt_secret: str
    encryption_key: str
    app_base_url: str
    frontend_url: str
    cors_origins: list[str] = field(default_factory=list)
    allow_private_urls: bool = False
    allow_http_urls: bool = True
    max_upload_mb: int = 2048
    max_source_duration_sec: int = 14400
    google_client_id: str = ""
    google_client_secret: str = ""
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""
    meta_app_id: str = ""
    meta_app_secret: str = ""
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    x_client_id: str = ""
    x_client_secret: str = ""
    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""
    stripe_price_creator: str = ""
    stripe_price_pro: str = ""
    stripe_price_agency: str = ""


def load_settings() -> Settings:
    _load_env_files()
    jwt_secret = _default_jwt_secret()
    raw_enc = os.environ.get("CLIPFORGE_ENCRYPTION_KEY", "").strip()
    if raw_enc:
        enc_key = raw_enc
    else:
        digest = hashlib.sha256(jwt_secret.encode("utf-8")).digest()
        enc_key = base64.urlsafe_b64encode(digest).decode("ascii")

    db_default = f"sqlite:///{ROOT / 'data' / 'clipforge.db'}"
    db_url = _normalize_db_url(os.environ.get("DATABASE_URL", db_default))
    redis_url = os.environ.get("REDIS_URL", "").strip()
    worker_mode = os.environ.get(
        "CLIPFORGE_WORKER_MODE",
        "celery" if (redis_url and os.environ.get("CLIPFORGE_USE_CELERY", "").lower() == "true") else "local",
    )
    cors_raw = os.environ.get(
        "CLIPFORGE_CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8800,http://127.0.0.1:8800",
    )
    cors = [o.strip() for o in cors_raw.split(",") if o.strip()]

    return Settings(
        database_url=db_url,
        redis_url=redis_url,
        worker_mode=worker_mode,
        storage_backend=os.environ.get("STORAGE_BACKEND", "local").lower(),
        storage_local_root=Path(os.environ.get("STORAGE_LOCAL_ROOT", str(ROOT / "data" / "storage"))),
        s3_bucket=os.environ.get("S3_BUCKET", ""),
        s3_region=os.environ.get("S3_REGION", "us-east-1"),
        s3_endpoint_url=os.environ.get("S3_ENDPOINT_URL", ""),
        s3_access_key=os.environ.get("S3_ACCESS_KEY_ID", ""),
        s3_secret_key=os.environ.get("S3_SECRET_ACCESS_KEY", ""),
        s3_public_url=os.environ.get("S3_PUBLIC_URL", ""),
        jwt_secret=jwt_secret,
        encryption_key=enc_key,
        app_base_url=os.environ.get("APP_BASE_URL", "http://127.0.0.1:8800").rstrip("/"),
        frontend_url=os.environ.get("FRONTEND_URL", "http://localhost:3000").rstrip("/"),
        cors_origins=cors,
        allow_private_urls=os.environ.get("CLIPFORGE_ALLOW_PRIVATE_URLS", "false").lower() == "true",
        allow_http_urls=os.environ.get("CLIPFORGE_ALLOW_HTTP_URLS", "true").lower() == "true",
        max_upload_mb=int(os.environ.get("CLIPFORGE_MAX_UPLOAD_MB", "2048")),
        max_source_duration_sec=int(os.environ.get("CLIPFORGE_MAX_DURATION_SEC", "14400")),
        google_client_id=os.environ.get("GOOGLE_CLIENT_ID", ""),
        google_client_secret=os.environ.get("GOOGLE_CLIENT_SECRET", ""),
        tiktok_client_key=os.environ.get("TIKTOK_CLIENT_KEY", ""),
        tiktok_client_secret=os.environ.get("TIKTOK_CLIENT_SECRET", ""),
        meta_app_id=os.environ.get("META_APP_ID", ""),
        meta_app_secret=os.environ.get("META_APP_SECRET", ""),
        linkedin_client_id=os.environ.get("LINKEDIN_CLIENT_ID", ""),
        linkedin_client_secret=os.environ.get("LINKEDIN_CLIENT_SECRET", ""),
        x_client_id=os.environ.get("X_CLIENT_ID", ""),
        x_client_secret=os.environ.get("X_CLIENT_SECRET", ""),
        stripe_secret_key=os.environ.get("STRIPE_SECRET_KEY", ""),
        stripe_webhook_secret=os.environ.get("STRIPE_WEBHOOK_SECRET", ""),
        stripe_price_creator=os.environ.get("STRIPE_PRICE_CREATOR", ""),
        stripe_price_pro=os.environ.get("STRIPE_PRICE_PRO", ""),
        stripe_price_agency=os.environ.get("STRIPE_PRICE_AGENCY", ""),
    )


settings = load_settings()
