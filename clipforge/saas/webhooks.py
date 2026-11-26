"""Signed outbound webhooks for workspace automation (Zapier, n8n, custom backends)."""
from __future__ import annotations

import hashlib
import hmac
import json
import threading
import time

import httpx
from sqlalchemy.orm import Session

from .models import WebhookEndpoint
from .ssrf import validate_external_url


def sign_payload(secret: str, body_bytes: bytes) -> str:
    mac = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return f"sha256={mac}"


def dispatch_webhook(db: Session, workspace_id: str, event: str, data: dict) -> int:
    """Send signed webhook notifications asynchronously; returns count of matching endpoints."""
    eps = (
        db.query(WebhookEndpoint)
        .filter(WebhookEndpoint.workspace_id == workspace_id, WebhookEndpoint.enabled.is_(True))
        .all()
    )
    matched = [ep for ep in eps if not ep.events_json or event in ep.events_json or "*" in ep.events_json]
    if not matched:
        return 0

    body = json.dumps({"event": event, "workspace_id": workspace_id, "timestamp": int(time.time()), "data": data}).encode(
        "utf-8"
    )
    targets = [(ep.url, ep.secret) for ep in matched]

    def _send_all() -> None:
        with httpx.Client(timeout=8.0) as client:
            for url, secret in targets:
                try:
                    validate_external_url(url)
                    client.post(
                        url,
                        content=body,
                        headers={
                            "Content-Type": "application/json",
                            "X-ClipForge-Event": event,
                            "X-ClipForge-Signature": sign_payload(secret, body),
                        },
                    )
                except Exception:
                    continue

    threading.Thread(target=_send_all, daemon=True).start()
    return len(targets)
