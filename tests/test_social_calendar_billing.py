"""Tests for multi-platform publishing, scheduled calendar, webhooks, and billing quotas."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

from clipforge.saas import worker as worker_mod
from clipforge.saas.routes import social as social_route
from clipforge.saas.webhooks import sign_payload
from tests.conftest import make_sample_mp4, signup_user


def test_social_sandbox_publish_schedule_and_billing(app_client, tmp_path: Path, monkeypatch):
    from clipforge import analyze
    from clipforge.saas.routes import sources_jobs as sj_route

    monkeypatch.setattr(analyze, "transcribe", lambda *a, **kw: [{"start": 0.1, "end": 2.0, "text": "Great moment!", "words": []}])
    monkeypatch.setattr(sj_route, "enqueue_clip_job", worker_mod.run_clip_job)
    monkeypatch.setattr(social_route, "enqueue_publish", worker_mod.run_publish_record)

    u = signup_user(app_client, "pub@example.com", "Pub", "Agency Co")
    ws_id = u["workspaces"][0]["id"]
    h = {"Authorization": f"Bearer {u['access_token']}"}

    # Upload & process a clip
    mp4 = make_sample_mp4(tmp_path / "src.mp4", duration=16)
    with mp4.open("rb") as f:
        app_client.post(
            f"/api/v1/workspaces/{ws_id}/uploads",
            headers=h,
            files={"file": ("clip_src.mp4", f, "video/mp4")},
            data={"enable_agent": "false"},
        )
    clips = app_client.get(f"/api/v1/workspaces/{ws_id}/clips", headers=h).json()
    cid = clips[0]["id"]

    # Connect sandbox YouTube account
    acct = app_client.post(
        f"/api/v1/workspaces/{ws_id}/social/oauth/youtube/sandbox",
        headers=h,
        json={"account_name": "Main Studio", "account_handle": "@mainstudio"},
    )
    assert acct.status_code == 200
    acct_id = acct.json()["id"]

    # Free plan caps at 1 social account -> second fails with 402
    acct2 = app_client.post(
        f"/api/v1/workspaces/{ws_id}/social/oauth/tiktok/sandbox",
        headers=h,
        json={"account_name": "TikTok", "account_handle": "@tt"},
    )
    assert acct2.status_code == 402

    # Sandbox checkout upgrades workspace to Pro -> now TikTok succeeds
    upg = app_client.post(
        f"/api/v1/workspaces/{ws_id}/billing/checkout",
        headers=h,
        json={"plan": "pro"},
    )
    assert upg.status_code == 200
    assert upg.json()["plan"] == "pro"

    acct2_ok = app_client.post(
        f"/api/v1/workspaces/{ws_id}/social/oauth/tiktok/sandbox",
        headers=h,
        json={"account_name": "TikTok", "account_handle": "@tt"},
    )
    assert acct2_ok.status_code == 200

    # Immediate sandbox publish
    pub = app_client.post(
        f"/api/v1/workspaces/{ws_id}/clips/{cid}/publish",
        headers=h,
        json={"social_account_id": acct_id, "privacy": "public"},
    )
    assert pub.status_code == 200

    # Scheduled future publish
    future = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=2)).isoformat()
    sched = app_client.post(
        f"/api/v1/workspaces/{ws_id}/clips/{cid}/publish",
        headers=h,
        json={"social_account_id": acct2_ok.json()["id"], "privacy": "public", "scheduled_at": future},
    )
    assert sched.status_code == 200
    assert sched.json()["status"] == "scheduled"

    cal = app_client.get(f"/api/v1/workspaces/{ws_id}/calendar", headers=h).json()
    assert len(cal) == 2
    assert any(item["status"] == "posted" for item in cal)
    assert any(item["status"] == "scheduled" for item in cal)

    # Webhook signature check
    sig = sign_payload("whsec_test", b'{"hello":1}')
    assert sig.startswith("sha256=") and len(sig) == 71

    # Analytics endpoint
    ana = app_client.get(f"/api/v1/workspaces/{ws_id}/analytics", headers=h).json()
    assert ana["counts"]["clips"] >= 1
    assert ana["posts_by_platform"]["youtube"] == 1
