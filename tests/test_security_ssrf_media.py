"""Security tests: SSRF blocking, signed media URLs, HTTP Range requests, and ASS sanitization."""
from __future__ import annotations

import time

import pytest

from clipforge.saas.crypto import sign_media_token
from clipforge.saas.ssrf import sanitize_ass_text, validate_external_url
from clipforge.saas.storage import storage
from tests.conftest import signup_user


@pytest.mark.parametrize(
    "bad_url",
    [
        "file:///etc/passwd",
        "http://127.0.0.1:8800/secret",
        "http://localhost:5432/",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.12/internal.mp4",
        "http://internal.local/stream.m3u8",
        "ftp://example.com/video.mp4",
    ],
)
def test_ssrf_blocks_dangerous_urls(app_client, bad_url: str):
    with pytest.raises(ValueError):
        validate_external_url(bad_url)

    u = signup_user(app_client, "sec@example.com")
    ws_id = u["workspaces"][0]["id"]
    r = app_client.post(
        f"/api/v1/workspaces/{ws_id}/jobs",
        headers={"Authorization": f"Bearer {u['access_token']}"},
        json={"url": bad_url},
    )
    assert r.status_code == 400


def test_signed_media_urls_and_range_requests(app_client):
    from clipforge.saas import storage as storage_mod

    key = "workspaces/demo/clips/c1/test.bin"
    payload = b"0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    storage_mod.storage.put_bytes(key, payload, "application/octet-stream")

    signed = storage_mod.storage.signed_url(key, expires_sec=300)
    ok = app_client.get(signed)
    assert ok.status_code == 200
    assert ok.content == payload

    # Range request support for HTML5 video scrubbing
    partial = app_client.get(signed, headers={"Range": "bytes=10-19"})
    assert partial.status_code == 206
    assert partial.content == b"ABCDEFGHIJ"
    assert partial.headers["content-range"] == f"bytes 10-19/{len(payload)}"

    # Tampered signature rejected
    bad_sig = app_client.get(f"/api/v1/media/{key}?sig=deadbeef&exp={int(time.time()) + 300}")
    assert bad_sig.status_code == 403

    # Expired signature rejected
    sig, _ = sign_media_token(key, expires_sec=-10)
    expired = app_client.get(f"/api/v1/media/{key}?sig={sig}&exp={int(time.time()) - 10}")
    assert expired.status_code == 403


def test_ass_sanitization():
    raw = "Hello {\\c&H0000FF&} world\nline2\\N"
    clean = sanitize_ass_text(raw)
    assert "{" not in clean and "}" not in clean and "\\" not in clean and "\n" not in clean
