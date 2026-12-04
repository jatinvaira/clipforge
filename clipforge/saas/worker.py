"""Distributed (Celery + Redis) and local background worker tasks for ingestion, analysis, rendering, AI, and publishing."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .billing import charge_usage, check_workspace_quota
from .crypto import decrypt_secret, encrypt_secret
from .db import SessionLocal
from .events import publish_event
from .models import ApiKey, Clip, ContentProfile, Job, PublishRecord, SocialAccount, Source, Workspace
from .presets import profile_to_cfg
from .publishers import publish_clip_to_account
from .settings import settings
from .ssrf import safe_slug, validate_external_url
from .storage import storage
from .webhooks import dispatch_webhook
from .. import agent, ai, analyze, config, layout as layout_mod, render as render_mod, seo, thumbnails

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="cf-worker")
_scheduler_started = False
_sched_lock = threading.Lock()

celery_app = None
if settings.redis_url:
    try:
        from celery import Celery

        celery_app = Celery("clipforge", broker=settings.redis_url, backend=settings.redis_url)
        celery_app.conf.task_serializer = "json"
        celery_app.conf.result_serializer = "json"
        celery_app.conf.accept_content = ["json"]
    except Exception:
        celery_app = None


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _workspace_ai_key(db, workspace_id: str, provider: str = "gemini") -> str | None:
    ak = (
        db.query(ApiKey)
        .filter(ApiKey.workspace_id == workspace_id, ApiKey.provider == provider)
        .order_by(ApiKey.created_at.desc())
        .first()
    )
    if ak and ak.encrypted_secret:
        dec = decrypt_secret(ak.encrypted_secret)
        if dec:
            return dec
    return None


def _load_profile_cfg(db, profile_id: str | None) -> dict:
    prof = None
    if profile_id:
        prof = db.query(ContentProfile).filter(ContentProfile.id == profile_id).first()
    if prof is None:
        prof = db.query(ContentProfile).filter(ContentProfile.is_system.is_(True)).first()
    if prof is not None:
        return profile_to_cfg(prof)
    return config.load()


def _make_usage_cb(workspace_id: str, user_id: str | None = None, job_id: str | None = None, clip_id: str | None = None):
    def _cb(model: str, meta: dict, tag: str) -> None:
        inp = int((meta or {}).get("promptTokenCount", 0))
        out = int((meta or {}).get("candidatesTokenCount", 0)) + int((meta or {}).get("thoughtsTokenCount", 0))
        est_usd = inp * 0.5 / 1e6 + out * 3.0 / 1e6
        credits = 5 if tag == "thumbnail" else 1
        with SessionLocal() as db:
            charge_usage(
                db,
                workspace_id=workspace_id,
                purpose=tag,
                credits=credits,
                user_id=user_id,
                job_id=job_id,
                clip_id=clip_id,
                model=model,
                tokens_in=inp,
                tokens_out=out,
                estimated_usd=est_usd,
            )

    return _cb


def _append_job_log(db, job: Job, msg: str, stage: str | None = None, progress: int | None = None) -> None:
    logs = list(job.log_json or [])
    logs.append(msg)
    job.log_json = logs[-50:]
    if stage is not None:
        job.stage = stage
    if progress is not None:
        job.progress_pct = max(0, min(100, progress))
    db.commit()
    publish_event(
        job.workspace_id,
        "job.updated",
        {
            "id": job.id,
            "status": job.status,
            "stage": job.stage,
            "progress_pct": job.progress_pct,
            "log": job.log_json[-5:],
        },
    )


def _download_with_ytdlp(url: str, tmp_dir: Path) -> tuple[Path, dict]:
    validate_external_url(url)
    out_tmpl = str(tmp_dir / "%(id)s.%(ext)s")
    max_size = f"{settings.max_upload_mb}M"
    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--js-runtimes",
        "node",
        "--no-playlist",
        "--max-filesize",
        max_size,
        "-f",
        "bv*[height<=1080]+ba/b[height<=1080]/b",
        "--merge-output-format",
        "mp4",
        "--write-info-json",
        "-o",
        out_tmpl,
        "--print",
        "after_move:filepath",
        url,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if r.returncode != 0 or not r.stdout.strip():
        raise RuntimeError(f"yt-dlp failed: {r.stderr[-300:]}")
    path = Path(r.stdout.strip().splitlines()[-1])
    info = {}
    ij = path.with_suffix(".info.json")
    if ij.exists():
        try:
            info = json.loads(ij.read_text())
        except Exception:
            info = {}
    return path, info


def run_clip_job(job_id: str) -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cf_job_"))
    try:
        with SessionLocal() as db:
            job = db.query(Job).filter(Job.id == job_id).first()
            if not job or job.status == "canceled":
                return
            ws = db.query(Workspace).filter(Workspace.id == job.workspace_id).first()
            if not ws:
                return
            check_workspace_quota(ws, render_sec=10)

            job.status = "running"
            job.started_at = _utcnow()
            _append_job_log(db, job, "Starting ingestion…", stage="ingest", progress=5)

            opts = dict(job.options_json or {})
            cfg = _load_profile_cfg(db, job.profile_id)
            if opts.get("aspect_ratio"):
                cfg["clip"]["aspect_ratio"] = opts["aspect_ratio"]
            if opts.get("layout_mode"):
                cfg["clip"]["layout_mode"] = opts["layout_mode"]
            if opts.get("caption_style"):
                cfg["clip"]["caption_style"] = opts["caption_style"]
            if opts.get("language"):
                cfg["language"] = opts["language"]
            if opts.get("max_clips"):
                cfg["clip"]["max_per_source"] = int(opts["max_clips"])
            if opts.get("analysis_mode"):
                cfg["clip"]["analysis_mode"] = opts["analysis_mode"]

            api_key = _workspace_ai_key(db, ws.id, "gemini")
            usage_cb = _make_usage_cb(ws.id, job.created_by, job_id=job.id)
            source = db.query(Source).filter(Source.id == job.source_id).first() if job.source_id else None

            info: dict = dict((source.metadata_json if source else None) or {})
            if job.kind == "url":
                _append_job_log(db, job, f"Validating and fetching {job.target}…", stage="download", progress=12)
                local_src, dl_info = _download_with_ytdlp(job.target, tmp_dir)
                info.update(dl_info)
                src_key = f"workspaces/{ws.id}/sources/{source.id if source else job.id}/source.mp4"
                storage.put_file(src_key, local_src, "video/mp4")
                size_bytes = local_src.stat().st_size
                if source:
                    source.storage_key = src_key
                    source.title = source.title or info.get("title") or local_src.stem
                    source.channel_name = source.channel_name or info.get("uploader", "")
                    source.metadata_json = info
                charge_usage(db, ws.id, "ingest_storage", storage_bytes_delta=size_bytes, user_id=job.created_by, job_id=job.id)
            else:
                if not source or not source.storage_key:
                    raise RuntimeError("Uploaded source file missing")
                local_src = storage.download_to(source.storage_key, tmp_dir / "source.mp4")

            W, H, dur = layout_mod.probe(local_src)
            if dur > settings.max_source_duration_sec:
                raise RuntimeError(f"Video duration {dur:.0f}s exceeds limit ({settings.max_source_duration_sec}s)")
            if source:
                source.duration_sec = dur
                source.status = "ready"
                db.commit()

            lmode = cfg["clip"]["layout_mode"]
            _append_job_log(db, job, f"Inferring layout ({lmode})…", stage="layout", progress=25)
            lay = layout_mod.get(local_src, layout_mode=lmode)

            _append_job_log(db, job, "Analyzing audio, speech & hooks…", stage="analyze", progress=40)
            wins = analyze.find_clips(
                local_src,
                info,
                cfg,
                log=lambda m: _append_job_log(db, job, m),
                custom_prompt=opts.get("custom_prompt", ""),
                api_key=api_key,
                usage_cb=usage_cb,
            )

            if opts.get("enable_agent") and wins:
                _append_job_log(db, job, "Running AI hype/value scorer…", stage="agent", progress=58)
                n_star = agent.rate(wins, cfg, api_key=api_key, usage_cb=usage_cb)
                if n_star is not None:
                    _append_job_log(db, job, f"AI scorer starred {n_star} clip(s)")

            if not wins:
                raise RuntimeError("No candidate clips matched the minimum duration/score thresholds")

            _append_job_log(db, job, f"Rendering {len(wins)} clip(s)…", stage="render", progress=65)
            ar = cfg["clip"]["aspect_ratio"]
            cstyle = cfg["clip"]["caption_style"]
            captions_on = bool(cfg["clip"].get("captions", True))
            clean_feed = bool(opts.get("clean_feed", False))
            created_ids: list[str] = []

            src_ctx = {
                "title": (source.title if source else "") or info.get("title") or "Source Video",
                "channel": (source.channel_name if source else "") or info.get("uploader", ""),
                "url": (source.source_url if source else "") or info.get("webpage_url", ""),
            }

            for idx, w in enumerate(wins, 1):
                cid = uuid.uuid4().hex
                clip_dir = tmp_dir / f"clip_{cid}"
                clip_dir.mkdir(parents=True, exist_ok=True)
                mp4_out = clip_dir / "clip.mp4"
                render_mod.render(
                    local_src,
                    w["start"],
                    w["end"],
                    mp4_out,
                    segments=w.get("segments", []),
                    captions=captions_on,
                    layout=lay,
                    aspect_ratio=ar,
                    layout_mode=lmode,
                    caption_style=cstyle,
                )
                dur_clip = max(1.0, float(w["end"]) - float(w["start"]))
                prev_jpg = clip_dir / "preview.jpg"
                subprocess.run(
                    [
                        config.FFMPEG,
                        "-y",
                        "-v",
                        "error",
                        "-ss",
                        str(dur_clip * 0.4),
                        "-i",
                        str(mp4_out),
                        "-frames:v",
                        "1",
                        "-vf",
                        "scale=420:-2",
                        str(prev_jpg),
                    ],
                    check=False,
                )

                clean_key = ""
                if clean_feed:
                    clean_mp4 = clip_dir / "clean.mp4"
                    render_mod.render(
                        local_src,
                        w["start"],
                        w["end"],
                        clean_mp4,
                        segments=[],
                        captions=False,
                        layout=lay,
                        aspect_ratio=ar,
                        layout_mode=lmode,
                    )
                    clean_key = f"workspaces/{ws.id}/clips/{cid}/clean.mp4"
                    storage.put_file(clean_key, clean_mp4, "video/mp4")

                srt_text = analyze.format_srt(w.get("segments", []))
                srt_key = f"workspaces/{ws.id}/clips/{cid}/clip.srt"
                storage.put_bytes(srt_key, srt_text.encode("utf-8"), "text/plain")

                video_key = f"workspaces/{ws.id}/clips/{cid}/clip.mp4"
                preview_key = f"workspaces/{ws.id}/clips/{cid}/preview.jpg"
                storage.put_file(video_key, mp4_out, "video/mp4")
                if prev_jpg.exists():
                    storage.put_file(preview_key, prev_jpg, "image/jpeg")
                else:
                    preview_key = ""

                title = seo.generate_title(
                    {"transcript": w.get("transcript", ""), "label": w.get("label", ""), "source": src_ctx},
                    cfg,
                    api_key=api_key,
                    usage_cb=usage_cb,
                )

                clip = Clip(
                    id=cid,
                    workspace_id=ws.id,
                    source_id=source.id if source else None,
                    job_id=job.id,
                    profile_id=job.profile_id,
                    title=title,
                    video_key=video_key,
                    clean_video_key=clean_key,
                    preview_jpg_key=preview_key,
                    srt_key=srt_key,
                    duration_sec=round(dur_clip, 2),
                    start_sec=float(w["start"]),
                    end_sec=float(w["end"]),
                    peak_sec=float(w.get("peak", (w["start"] + w["end"]) / 2)),
                    aspect_ratio=ar,
                    layout_mode=lmode,
                    caption_style=cstyle,
                    score=float(w.get("score", 0.5)),
                    signal_score=float(w.get("signal", 0.5)),
                    kw_score=float(w.get("kw", 0.0)),
                    hype_score=w.get("hype"),
                    hype_label=w.get("label", ""),
                    transcript_text=w.get("transcript", ""),
                    segments_json=w.get("segments", []),
                    layout_json=lay,
                    starred=bool(w.get("star")),
                    status="new",
                )
                db.add(clip)
                db.commit()
                charge_usage(
                    db,
                    ws.id,
                    purpose="render_clip",
                    credits=2,
                    render_sec=int(round(dur_clip)),
                    storage_bytes_delta=mp4_out.stat().st_size,
                    user_id=job.created_by,
                    job_id=job.id,
                    clip_id=cid,
                )
                created_ids.append(cid)
                publish_event(ws.id, "clip.created", {"id": cid, "title": title, "job_id": job.id})
                pct = 65 + int(32 * idx / len(wins))
                _append_job_log(db, job, f"Clip {idx}/{len(wins)}: {title}", stage="render", progress=pct)

            job.status = "done"
            job.finished_at = _utcnow()
            _append_job_log(db, job, f"Completed {len(created_ids)} clip(s)", stage="done", progress=100)
            dispatch_webhook(db, ws.id, "job.completed", {"job_id": job.id, "clip_ids": created_ids})
    except Exception as exc:
        with SessionLocal() as db:
            job = db.query(Job).filter(Job.id == job_id).first()
            if job:
                job.status = "error"
                job.error_message = str(exc)[:500]
                job.finished_at = _utcnow()
                _append_job_log(db, job, f"ERROR: {exc}", stage="error", progress=job.progress_pct)
                dispatch_webhook(db, job.workspace_id, "job.failed", {"job_id": job.id, "error": job.error_message})
    finally:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_rerender_clip(
    clip_id: str,
    start_sec: float | None = None,
    end_sec: float | None = None,
    aspect_ratio: str | None = None,
    layout_mode: str | None = None,
    caption_style: str | None = None,
    segments: list[dict] | None = None,
    layout_json: dict | None = None,
    captions: bool = True,
) -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cf_rerender_"))
    try:
        with SessionLocal() as db:
            clip = db.query(Clip).filter(Clip.id == clip_id).first()
            if not clip:
                return
            ws = db.query(Workspace).filter(Workspace.id == clip.workspace_id).first()
            if ws:
                check_workspace_quota(ws, render_sec=5)
            src = db.query(Source).filter(Source.id == clip.source_id).first() if clip.source_id else None
            if src and src.storage_key and storage.exists(src.storage_key):
                local_in = storage.download_to(src.storage_key, tmp_dir / "source.mp4")
                st = float(start_sec if start_sec is not None else clip.start_sec)
                en = float(end_sec if end_sec is not None else clip.end_sec)
            elif clip.clean_video_key and storage.exists(clip.clean_video_key):
                local_in = storage.download_to(clip.clean_video_key, tmp_dir / "clean.mp4")
                st = 0.0
                en = float(clip.duration_sec or 10.0)
            else:
                local_in = storage.download_to(clip.video_key, tmp_dir / "orig.mp4")
                st = 0.0
                en = float(clip.duration_sec or 10.0)

            ar = aspect_ratio or clip.aspect_ratio
            lmode = layout_mode or clip.layout_mode
            cstyle = caption_style or clip.caption_style
            segs = segments if segments is not None else list(clip.segments_json or [])
            lay = layout_json if layout_json is not None else dict(clip.layout_json or {})
            if "size" not in lay:
                W, H, _ = layout_mod.probe(local_in)
                lay["size"] = [W, H]

            out_mp4 = tmp_dir / "clip.mp4"
            render_mod.render(
                local_in,
                st,
                en,
                out_mp4,
                segments=segs,
                captions=captions,
                layout=lay,
                aspect_ratio=ar,
                layout_mode=lmode,
                caption_style=cstyle,
            )
            dur = max(1.0, en - st)
            prev_jpg = tmp_dir / "preview.jpg"
            subprocess.run(
                [config.FFMPEG, "-y", "-v", "error", "-ss", str(dur * 0.4), "-i", str(out_mp4), "-frames:v", "1", "-vf", "scale=420:-2", str(prev_jpg)],
                check=False,
            )

            storage.put_file(clip.video_key, out_mp4, "video/mp4")
            if prev_jpg.exists() and clip.preview_jpg_key:
                storage.put_file(clip.preview_jpg_key, prev_jpg, "image/jpeg")
            srt_key = clip.srt_key or f"workspaces/{clip.workspace_id}/clips/{clip.id}/clip.srt"
            storage.put_bytes(srt_key, analyze.format_srt(segs).encode("utf-8"), "text/plain")

            clip.start_sec = st
            clip.end_sec = en
            clip.duration_sec = round(dur, 2)
            clip.aspect_ratio = ar
            clip.layout_mode = lmode
            clip.caption_style = cstyle
            clip.segments_json = segs
            clip.transcript_text = " ".join(s.get("text", "") for s in segs).strip()
            clip.layout_json = lay
            clip.srt_key = srt_key
            db.commit()
            charge_usage(db, clip.workspace_id, purpose="rerender", credits=1, render_sec=int(round(dur)), clip_id=clip.id)
            publish_event(clip.workspace_id, "clip.updated", {"id": clip.id, "duration_sec": clip.duration_sec})
    finally:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_generate_clip_assets(
    clip_id: str,
    prompt_override: str | None = None,
    seo_only: bool = False,
    thumb_only: bool = False,
) -> dict:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cf_gen_"))
    try:
        with SessionLocal() as db:
            clip = db.query(Clip).filter(Clip.id == clip_id).first()
            if not clip:
                raise RuntimeError("Clip not found")
            ws = db.query(Workspace).filter(Workspace.id == clip.workspace_id).first()
            if ws:
                check_workspace_quota(ws, credits_needed=1)
            cfg = _load_profile_cfg(db, clip.profile_id)
            api_key = _workspace_ai_key(db, clip.workspace_id, "gemini")
            usage_cb = _make_usage_cb(clip.workspace_id, clip_id=clip.id)
            src = db.query(Source).filter(Source.id == clip.source_id).first() if clip.source_id else None
            src_ctx = {
                "title": src.title if src else "",
                "channel": src.channel_name if src else "",
                "url": src.source_url if src else "",
            }

            if not thumb_only:
                full = seo.generate(
                    {"transcript": clip.transcript_text, "duration": clip.duration_sec, "source": src_ctx, "label": clip.hype_label},
                    cfg,
                    api_key=api_key,
                    usage_cb=usage_cb,
                )
                verdict = ai.judge(
                    cfg["ai"]["gemini_text_model"],
                    clip.transcript_text,
                    src_ctx["title"],
                    cfg=cfg,
                    api_key=api_key,
                    usage_cb=usage_cb,
                )
                hooks = ai.generate_hooks(
                    cfg["ai"]["gemini_text_model"],
                    clip.transcript_text,
                    src_ctx["title"],
                    cfg=cfg,
                    api_key=api_key,
                    usage_cb=usage_cb,
                )
                clip.title = full["title"]
                clip.description = full["description"]
                clip.tags_json = full["tags"]
                clip.thumb_text = full["thumb_text"]
                if verdict is not None:
                    clip.ai_verdict_json = verdict
                if hooks:
                    clip.hooks_json = hooks

            if not seo_only:
                local_clip = storage.download_to(clip.video_key, tmp_dir / "clip.mp4")
                local_src = None
                if src and src.storage_key and storage.exists(src.storage_key):
                    local_src = storage.download_to(src.storage_key, tmp_dir / "source.mp4")
                frames = thumbnails.extract_frames(
                    local_src,
                    local_clip,
                    clip.start_sec,
                    clip.duration_sec,
                    clip.peak_sec,
                    aspect_ratio=clip.aspect_ratio,
                    cam=(clip.layout_json or {}).get("cam"),
                    source_size=tuple((clip.layout_json or {}).get("size", [])) or None,
                )
                thumb_out = tmp_dir / "thumbnail.jpg"
                res = thumbnails.make_thumbnail(
                    thumb_out,
                    {
                        "title": clip.title,
                        "transcript": clip.transcript_text,
                        "source": src_ctx,
                        "thumb_text": clip.thumb_text,
                    },
                    frames,
                    cfg,
                    prompt_override=prompt_override,
                    aspect_ratio=clip.aspect_ratio,
                    api_key=api_key,
                    usage_cb=usage_cb,
                )
                tkey = clip.thumbnail_key or f"workspaces/{clip.workspace_id}/clips/{clip.id}/thumbnail.jpg"
                storage.put_file(tkey, thumb_out, "image/jpeg")
                clip.thumbnail_key = tkey
                clip.thumb_text = res["thumb_text"]
                if res["thumb_prompt"]:
                    clip.thumb_prompt = res["thumb_prompt"]
                clip.thumb_version = int(time.time())

            clip.generated = True
            db.commit()
            db.refresh(clip)
            publish_event(clip.workspace_id, "clip.updated", {"id": clip.id, "generated": True})
            return {"clip_id": clip.id, "generated": True, "thumb_version": clip.thumb_version}
    finally:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_publish_record(record_id: str) -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cf_pub_"))
    try:
        with SessionLocal() as db:
            rec = db.query(PublishRecord).filter(PublishRecord.id == record_id).first()
            if not rec:
                return
            clip = db.query(Clip).filter(Clip.id == rec.clip_id).first()
            acct = db.query(SocialAccount).filter(SocialAccount.id == rec.social_account_id).first()
            if not clip or not acct:
                rec.status = "failed"
                rec.error_message = "Clip or connected social account missing"
                db.commit()
                return

            rec.status = "uploading"
            db.commit()

            video_path = storage.download_to(clip.video_key, tmp_dir / "clip.mp4")
            thumb_path = None
            if clip.thumbnail_key and storage.exists(clip.thumbnail_key):
                thumb_path = storage.download_to(clip.thumbnail_key, tmp_dir / "thumbnail.jpg")

            prof_cfg = _load_profile_cfg(db, clip.profile_id)
            cat_id = prof_cfg.get("youtube", {}).get("category_id", "22")
            try:
                res = publish_clip_to_account(
                    platform=rec.platform,
                    encrypted_credentials=acct.encrypted_credentials,
                    video_path=video_path,
                    thumbnail_path=thumb_path,
                    title=clip.title,
                    description=clip.description,
                    tags=list(clip.tags_json or []),
                    privacy=rec.privacy,
                    category_id=cat_id,
                    scheduled_at=rec.scheduled_at,
                )
                if res.get("updated_credentials"):
                    acct.encrypted_credentials = res["updated_credentials"]
                rec.status = "posted"
                rec.published_at = _utcnow()
                rec.external_id = res.get("external_id", "")
                rec.external_url = res.get("external_url", "")
                clip.status = "posted"
                db.commit()
                publish_event(rec.workspace_id, "clip.published", {"clip_id": clip.id, "url": rec.external_url})
                dispatch_webhook(
                    db,
                    rec.workspace_id,
                    "clip.posted",
                    {"clip_id": clip.id, "platform": rec.platform, "url": rec.external_url},
                )
            except Exception as exc:
                rec.status = "failed"
                rec.error_message = str(exc)[:400]
                db.commit()
    finally:
        import shutil
        shutil.rmtree(tmp_dir, ignore_errors=True)


def run_scheduler_tick() -> int:
    now = _utcnow()
    due_ids: list[str] = []
    with SessionLocal() as db:
        due = (
            db.query(PublishRecord)
            .filter(PublishRecord.status == "scheduled", PublishRecord.scheduled_at <= now)
            .all()
        )
        for rec in due:
            rec.status = "queued"
            due_ids.append(rec.id)
        if due_ids:
            db.commit()
    for rid in due_ids:
        enqueue_publish(rid)
    return len(due_ids)


if celery_app is not None:
    @celery_app.task(name="clipforge.run_clip_job")
    def celery_run_clip_job(job_id: str) -> None:
        run_clip_job(job_id)

    @celery_app.task(name="clipforge.run_publish_record")
    def celery_run_publish_record(record_id: str) -> None:
        run_publish_record(record_id)


def enqueue_clip_job(job_id: str) -> None:
    if settings.worker_mode == "celery" and celery_app is not None:
        celery_app.send_task("clipforge.run_clip_job", args=[job_id])
    else:
        _executor.submit(run_clip_job, job_id)


def enqueue_publish(record_id: str) -> None:
    if settings.worker_mode == "celery" and celery_app is not None:
        celery_app.send_task("clipforge.run_publish_record", args=[record_id])
    else:
        _executor.submit(run_publish_record, record_id)


def start_scheduler_thread() -> None:
    global _scheduler_started
    with _sched_lock:
        if _scheduler_started:
            return
        _scheduler_started = True

    def _loop() -> None:
        while True:
            try:
                run_scheduler_tick()
            except Exception:
                pass
            time.sleep(30)

    threading.Thread(target=_loop, daemon=True, name="cf-scheduler").start()
