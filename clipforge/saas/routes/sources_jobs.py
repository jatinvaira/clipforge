"""Sources (direct upload, SSRF-checked VOD URLs, live stream watchlist), Jobs, and SSE real-time stream."""
from __future__ import annotations

import shutil
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import AuthContext, get_auth_context, record_audit, require_workspace_access
from ..billing import PLANS, charge_usage, check_workspace_quota
from ..db import get_db
from ..events import subscribe_workspace
from ..models import Job, Source
from ..settings import settings
from ..ssrf import validate_external_url
from ..storage import storage
from ..worker import enqueue_clip_job

router = APIRouter(prefix="/api/v1/workspaces/{ws_id}", tags=["sources_jobs"])


class UrlJobIn(BaseModel):
    url: str
    title: str = ""
    profile_id: str | None = None
    aspect_ratio: str | None = None
    layout_mode: str | None = None
    caption_style: str | None = None
    language: str | None = None
    analysis_mode: str | None = None
    custom_prompt: str = ""
    max_clips: int | None = Field(default=None, ge=1, le=20)
    enable_agent: bool = True
    clean_feed: bool = False


class LiveStreamIn(BaseModel):
    url: str
    name: str = ""
    profile_id: str | None = None
    live_agent_enabled: bool = True


class LiveToggleIn(BaseModel):
    live_enabled: bool | None = None
    live_agent_enabled: bool | None = None


def _serialize_source(s: Source) -> dict:
    return {
        "id": s.id,
        "workspace_id": s.workspace_id,
        "profile_id": s.profile_id,
        "kind": s.kind,
        "title": s.title,
        "channel_name": s.channel_name,
        "source_url": s.source_url,
        "duration_sec": s.duration_sec,
        "status": s.status,
        "live_enabled": s.live_enabled,
        "live_agent_enabled": s.live_agent_enabled,
        "created_at": s.created_at.isoformat(),
    }


def _serialize_job(j: Job) -> dict:
    return {
        "id": j.id,
        "workspace_id": j.workspace_id,
        "source_id": j.source_id,
        "profile_id": j.profile_id,
        "kind": j.kind,
        "target": j.target,
        "status": j.status,
        "progress_pct": j.progress_pct,
        "stage": j.stage,
        "log": j.log_json,
        "error_message": j.error_message,
        "created_at": j.created_at.isoformat(),
        "finished_at": j.finished_at.isoformat() if j.finished_at else None,
    }


@router.get("/events")
async def workspace_events(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    return StreamingResponse(subscribe_workspace(ws_id), media_type="text/event-stream")


@router.get("/sources")
def list_sources(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    rows = db.query(Source).filter(Source.workspace_id == ws_id).order_by(Source.created_at.desc()).all()
    return [_serialize_source(s) for s in rows]


@router.post("/uploads")
async def upload_source(
    ws_id: str,
    file: UploadFile = File(...),
    title: str = Form(default=""),
    profile_id: str = Form(default=""),
    aspect_ratio: str = Form(default=""),
    layout_mode: str = Form(default=""),
    caption_style: str = Form(default=""),
    language: str = Form(default=""),
    analysis_mode: str = Form(default=""),
    custom_prompt: str = Form(default=""),
    enable_agent: bool = Form(default=True),
    clean_feed: bool = Form(default=False),
    auto_process: bool = Form(default=True),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    ws, _ = require_workspace_access(ws_id, auth, db, "editor")
    check_workspace_quota(ws, render_sec=10)
    max_bytes = settings.max_upload_mb * 1024 * 1024
    tmp = Path(tempfile.mkdtemp(prefix="cf_up_"))
    try:
        dest = tmp / (Path(file.filename or "upload.mp4").name)
        written = 0
        with dest.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    raise HTTPException(413, f"File exceeds max upload size ({settings.max_upload_mb} MB)")
                out.write(chunk)
        if written == 0:
            raise HTTPException(400, "Uploaded file is empty")
        check_workspace_quota(ws, extra_bytes=written)

        src_id = uuid.uuid4().hex
        key = f"workspaces/{ws_id}/sources/{src_id}/{dest.name}"
        storage.put_file(key, dest, file.content_type or "video/mp4")
        src = Source(
            id=src_id,
            workspace_id=ws_id,
            profile_id=profile_id or None,
            kind="upload",
            title=title.strip() or dest.stem,
            storage_key=key,
            status="ready",
            created_by=auth.user.id if auth.user else None,
        )
        db.add(src)
        db.commit()
        charge_usage(db, ws_id, "upload_storage", storage_bytes_delta=written, user_id=auth.user.id if auth.user else None)

        job_out = None
        if auto_process:
            job = Job(
                workspace_id=ws_id,
                source_id=src.id,
                profile_id=profile_id or None,
                created_by=auth.user.id if auth.user else None,
                kind="upload",
                target=src.title,
                status="queued",
                stage="queued",
                options_json={
                    "aspect_ratio": aspect_ratio or None,
                    "layout_mode": layout_mode or None,
                    "caption_style": caption_style or None,
                    "language": language or None,
                    "analysis_mode": analysis_mode or None,
                    "custom_prompt": custom_prompt,
                    "enable_agent": enable_agent,
                    "clean_feed": clean_feed,
                },
            )
            db.add(job)
            db.commit()
            db.refresh(job)
            enqueue_clip_job(job.id)
            job_out = _serialize_job(job)

        return {"source": _serialize_source(src), "job": job_out}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


@router.post("/jobs")
def create_url_job(
    ws_id: str,
    body: UrlJobIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    ws, _ = require_workspace_access(ws_id, auth, db, "editor")
    check_workspace_quota(ws, render_sec=10)
    try:
        clean_url = validate_external_url(body.url)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    src = Source(
        workspace_id=ws_id,
        profile_id=body.profile_id,
        kind="url",
        title=body.title.strip() or clean_url,
        source_url=clean_url,
        status="queued",
        created_by=auth.user.id if auth.user else None,
    )
    db.add(src)
    db.flush()

    job = Job(
        workspace_id=ws_id,
        source_id=src.id,
        profile_id=body.profile_id,
        created_by=auth.user.id if auth.user else None,
        kind="url",
        target=clean_url,
        status="queued",
        stage="queued",
        options_json={
            "aspect_ratio": body.aspect_ratio,
            "layout_mode": body.layout_mode,
            "caption_style": body.caption_style,
            "language": body.language,
            "analysis_mode": body.analysis_mode,
            "custom_prompt": body.custom_prompt,
            "max_clips": body.max_clips,
            "enable_agent": body.enable_agent,
            "clean_feed": body.clean_feed,
        },
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    enqueue_clip_job(job.id)
    record_audit(db, ws_id, auth.user.id if auth.user else None, "job.created", "job", job.id, {"url": clean_url})
    return _serialize_job(job)


@router.post("/sources/live")
def add_live_stream(
    ws_id: str,
    body: LiveStreamIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    ws, _ = require_workspace_access(ws_id, auth, db, "editor")
    plan_spec = PLANS.get(ws.plan, PLANS["free"])
    live_count = db.query(Source.id).filter(Source.workspace_id == ws_id, Source.kind == "live").count()
    if live_count >= plan_spec["max_live_streams"]:
        raise HTTPException(402, f"Live stream limit ({plan_spec['max_live_streams']}) reached for '{ws.plan}' plan")
    try:
        clean_url = validate_external_url(body.url)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    src = Source(
        workspace_id=ws_id,
        profile_id=body.profile_id,
        kind="live",
        title=body.name.strip() or clean_url,
        source_url=clean_url,
        status="watching",
        live_enabled=True,
        live_agent_enabled=body.live_agent_enabled,
        created_by=auth.user.id if auth.user else None,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return _serialize_source(src)


@router.patch("/sources/{source_id}/live")
def toggle_live_stream(
    ws_id: str,
    source_id: str,
    body: LiveToggleIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    src = db.query(Source).filter(Source.id == source_id, Source.workspace_id == ws_id).first()
    if not src:
        raise HTTPException(404, "Source not found")
    if body.live_enabled is not None:
        src.live_enabled = body.live_enabled
        src.status = "watching" if body.live_enabled else "paused"
    if body.live_agent_enabled is not None:
        src.live_agent_enabled = body.live_agent_enabled
    db.commit()
    db.refresh(src)
    return _serialize_source(src)


@router.delete("/sources/{source_id}")
def delete_source(ws_id: str, source_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "editor")
    src = db.query(Source).filter(Source.id == source_id, Source.workspace_id == ws_id).first()
    if not src:
        raise HTTPException(404, "Source not found")
    if src.storage_key:
        storage.delete(src.storage_key)
    db.delete(src)
    db.commit()
    return {"deleted": True}


@router.get("/jobs")
def list_jobs(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    rows = db.query(Job).filter(Job.workspace_id == ws_id).order_by(Job.created_at.desc()).limit(50).all()
    return [_serialize_job(j) for j in rows]


@router.get("/jobs/{job_id}")
def get_job(ws_id: str, job_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    job = db.query(Job).filter(Job.id == job_id, Job.workspace_id == ws_id).first()
    if not job:
        raise HTTPException(404, "Job not found")
    return _serialize_job(job)


@router.post("/jobs/{job_id}/cancel")
def cancel_job(ws_id: str, job_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "editor")
    job = db.query(Job).filter(Job.id == job_id, Job.workspace_id == ws_id).first()
    if not job:
        raise HTTPException(404, "Job not found")
    if job.status in ("queued", "running"):
        job.status = "canceled"
        db.commit()
    return _serialize_job(job)
