"""SSRF validation, safe slugging, and ffmpeg/ASS string sanitization."""
from __future__ import annotations

import ipaddress
import re
import socket
from urllib.parse import urlparse

from .settings import settings

_BLOCKED_HOSTNAMES = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
    "metadata",
}


def _is_forbidden_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    )


def validate_external_url(url: str) -> str:
    """Validate an external HTTP(S) media URL and reject SSRF targets (private/loopback/metadata IPs)."""
    clean = (url or "").strip()
    if not clean:
        raise ValueError("URL cannot be empty")
    parsed = urlparse(clean)
    allowed_schemes = {"https", "http"} if settings.allow_http_urls else {"https"}
    if parsed.scheme.lower() not in allowed_schemes:
        raise ValueError(f"Unsupported URL scheme '{parsed.scheme}'. Only HTTPS/HTTP URLs are allowed.")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("URL is missing a hostname")
    if settings.allow_private_urls:
        return clean
    if host in _BLOCKED_HOSTNAMES or host.endswith(".local") or host.endswith(".internal"):
        raise ValueError(f"Blocked internal hostname: {host}")

    # Direct IP literal check
    try:
        if _is_forbidden_ip(host):
            raise ValueError(f"Blocked non-public IP address: {host}")
        return clean
    except ValueError as exc:
        if "Blocked" in str(exc):
            raise

    # DNS resolution check to prevent DNS rebinding / internal network access
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve hostname '{host}': {exc}") from exc
    if not infos:
        raise ValueError(f"No DNS records resolved for '{host}'")
    for info in infos:
        ip_str = info[4][0].split("%")[0]
        if _is_forbidden_ip(ip_str):
            raise ValueError(f"Hostname '{host}' resolves to blocked IP '{ip_str}'")
    return clean


def safe_slug(value: str, max_len: int = 48) -> str:
    """Normalize arbitrary strings into URL/filesystem-safe slugs."""
    return re.sub(r"[^a-z0-9]+", "-", (value or "").lower()).strip("-")[:max_len] or "item"


def sanitize_ass_text(text: str) -> str:
    """Escape characters that carry control meaning inside ASS subtitle Dialogue events."""
    return re.sub(r"[{}\\\r\n]", " ", text or "").strip()
