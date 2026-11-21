"""Password hashing, JWT session tokens, Fernet secret encryption, and signed media URLs."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import secrets
from typing import Any

import jwt
from cryptography.fernet import Fernet, InvalidToken

from .settings import settings

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1


def hash_password(password: str) -> str:
    """Hash a password with scrypt and a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    """Verify a password against a stored scrypt hash in constant time."""
    try:
        scheme, n, r, p, salt_b64, hash_b64 = stored.split("$", 5)
        if scheme != "scrypt":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        actual = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _fernet() -> Fernet:
    return Fernet(settings.encryption_key.encode("ascii"))


def encrypt_secret(plaintext: str) -> str:
    """Encrypt sensitive credentials (OAuth tokens, API keys) using Fernet."""
    if not plaintext:
        return ""
    return _fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    """Decrypt a stored Fernet secret; returns empty string if empty or invalid."""
    if not ciphertext:
        return ""
    try:
        return _fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return ""


def create_access_token(user_id: str, email: str, expires_minutes: int = 60 * 24 * 7) -> str:
    """Create a signed HS256 JWT access token."""
    now = dt.datetime.now(dt.timezone.utc)
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "iat": now,
        "exp": now + dt.timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate an HS256 JWT access token."""
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])


def hash_token(raw: str) -> str:
    """SHA-256 hex digest for API keys, invite tokens, and webhook secrets."""
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    """Return (raw_key, display_prefix, sha256_hash) for workspace API keys."""
    raw = f"cf_live_{secrets.token_urlsafe(32)}"
    return raw, raw[:14], hash_token(raw)


def sign_media_token(storage_key: str, expires_sec: int = 3600) -> tuple[str, int]:
    """Create an expiring HMAC signature for local media streaming."""
    exp = int(dt.datetime.now(dt.timezone.utc).timestamp()) + expires_sec
    msg = f"{storage_key}:{exp}".encode("utf-8")
    sig = hmac.new(settings.jwt_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return sig, exp


def verify_media_token(storage_key: str, sig: str, exp: int) -> bool:
    """Verify an expiring media signature."""
    now = int(dt.datetime.now(dt.timezone.utc).timestamp())
    if exp < now:
        return False
    msg = f"{storage_key}:{exp}".encode("utf-8")
    expected = hmac.new(settings.jwt_secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, expected)
