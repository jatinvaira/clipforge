"""End-to-end tests for Content Profiles, real ffmpeg upload/clip pipeline, interactive re-render, AI metadata, and guest review."""
from __future__ import annotations

from pathlib import Path

from clipforge import analyze, layout as layout_mod
from tests.conftest import make_sample_mp4, signup_user


def test_system_profiles_are_universal_not_gta6(app_client):
    presets = app_client.get("/api/v1/profiles/presets").json()
    slugs = {p["slug"] for p in presets}
    assert {"gaming-highlights", "podcast-interviews", "education-courses", "tech-saas-demos", "news-commentary"}.issubset(slugs)
    for p in presets:
        assert "gta 6" not in p["name"].lower()
        assert "gta 6" not in p["seo_prompt_template"].lower()


def test_upload_pipeline_rerender_and_guest_review_e2e(app_client, tmp_path: Path, monkeypatch):
    # Mock Whisper transcription so CI/tests run fast offline without downloading HuggingFace weights
    def fake_transcribe(_path, start, end, _model, language="en"):
        return [
            {
                "start": 0.2,
                "end": 4.2,
                "text": "Here is the exact pricing framework that doubled our SaaS revenue.",
                "words": [
                    {"w": "Here", "start": 0.2, "end": 0.5},
                    {"w": "is", "start": 0.5, "end": 0.7},
                    {"w": "the", "start": 0.7, "end": 0.9},
                    {"w": "pricing", "start": 0.9, "end": 1.5},
                    {"w": "framework.", "start": 1.5, "end": 2.3},
                ],
            }
        ]

    monkeypatch.setattr(analyze, "transcribe", fake_transcribe)

    # Run job synchronously when enqueued so we can inspect results immediately
    from clipforge.saas import worker as worker_mod
    from clipforge.saas.routes import sources_jobs as sj_route

    monkeypatch.setattr(sj_route, "enqueue_clip_job", worker_mod.run_clip_job)

    u = signup_user(app_client, "creator@example.com", "Creator", "Podcast Studio")
    ws_id = u["workspaces"][0]["id"]
    h = {"Authorization": f"Bearer {u['access_token']}"}

    presets = app_client.get("/api/v1/profiles/presets").json()
    podcast_id = next(p["id"] for p in presets if p["slug"] == "podcast-interviews")

    # Clone podcast profile and customize
    cloned = app_client.post(f"/api/v1/workspaces/{ws_id}/profiles/{podcast_id}/clone", headers=h)
    assert cloned.status_code == 200
    custom_prof_id = cloned.json()["id"]

    sample_mp4 = make_sample_mp4(tmp_path / "sample.mp4", duration=27)
    with sample_mp4.open("rb") as f:
        up = app_client.post(
            f"/api/v1/workspaces/{ws_id}/uploads",
            headers=h,
            files={"file": ("episode1.mp4", f, "video/mp4")},
            data={
                "title": "Episode 1: Pricing Strategy",
                "profile_id": custom_prof_id,
                "aspect_ratio": "9:16",
                "layout_mode": "blur_fill",
                "caption_style": "podcast_box",
                "clean_feed": "true",
                "enable_agent": "false",
            },
        )
    assert up.status_code == 200, up.text
    job_id = up.json()["job"]["id"]
    job_res = app_client.get(f"/api/v1/workspaces/{ws_id}/jobs/{job_id}", headers=h).json()
    assert job_res["status"] == "done", job_res

    clips = app_client.get(f"/api/v1/workspaces/{ws_id}/clips", headers=h).json()
    assert len(clips) >= 1
    clip = clips[0]
    cid = clip["id"]
    assert clip["aspect_ratio"] == "9:16"
    assert "pricing" in clip["transcript"].lower()

    # Media playback works via signed URL
    vid_resp = app_client.get(clip["video_url"])
    assert vid_resp.status_code == 200
    assert len(vid_resp.content) > 1000

    # Export SRT, VTT, and clean MP4
    srt = app_client.get(f"/api/v1/workspaces/{ws_id}/clips/{cid}/export/srt", headers=h)
    assert srt.status_code == 200 and "pricing framework" in srt.text
    vtt = app_client.get(f"/api/v1/workspaces/{ws_id}/clips/{cid}/export/vtt", headers=h)
    assert vtt.status_code == 200 and "WEBVTT" in vtt.text
    clean = app_client.get(f"/api/v1/workspaces/{ws_id}/clips/{cid}/export/clean", headers=h)
    assert clean.status_code == 200 and clean.json()["url"]

    # Interactive Clip Studio Re-render: switch to 1:1 square + podcast_split + neon_pop + trimmed duration
    rer = app_client.post(
        f"/api/v1/workspaces/{ws_id}/clips/{cid}/rerender",
        headers=h,
        json={
            "start_sec": 1.0,
            "end_sec": 7.0,
            "aspect_ratio": "1:1",
            "layout_mode": "podcast_split",
            "caption_style": "neon_pop",
            "segments": [{"start": 0.2, "end": 3.0, "text": "Edited caption line", "words": []}],
        },
    )
    assert rer.status_code == 200, rer.text
    rer_clip = rer.json()
    assert rer_clip["aspect_ratio"] == "1:1"
    assert rer_clip["duration_sec"] == 6.0
    assert "Edited caption line" in rer_clip["transcript"]

    # Verify rendered MP4 dimensions are actually 1080x1080 using ffprobe
    from clipforge.saas import storage as storage_mod
    from clipforge.saas.db import SessionLocal
    from clipforge.saas.models import Clip as ClipModel

    with SessionLocal() as db:
        row = db.query(ClipModel).filter(ClipModel.id == cid).first()
        mp4_path = storage_mod.storage.local_path(row.video_key)
    w, h_px, _ = layout_mod.probe(mp4_path)
    assert (w, h_px) == (1080, 1080)

    # Generate SEO + thumbnail + A/B hooks (falls back cleanly to template/frame without external API key)
    gen = app_client.post(f"/api/v1/workspaces/{ws_id}/clips/{cid}/generate", headers=h)
    assert gen.status_code == 200, gen.text
    gen_clip = gen.json()
    assert gen_clip["generated"] is True
    assert gen_clip["thumbnail_url"]
    assert len(gen_clip["hooks"]) == 3

    # Guest share review flow (unauthenticated reviewer via share_token)
    share = app_client.post(f"/api/v1/workspaces/{ws_id}/clips/{cid}/share", headers=h).json()
    stoken = share["share_token"]

    guest_get = app_client.get(f"/api/v1/review/{stoken}")
    assert guest_get.status_code == 200
    assert guest_get.json()["id"] == cid

    guest_cmt = app_client.post(
        f"/api/v1/review/{stoken}/comments",
        json={"author_name": "Client Jane", "timestamp_sec": 2.5, "body": "Love this cut!"},
    )
    assert guest_cmt.status_code == 200

    guest_app = app_client.post(f"/api/v1/review/{stoken}/approve?value=true")
    assert guest_app.status_code == 200
    assert guest_app.json()["approved"] is True
