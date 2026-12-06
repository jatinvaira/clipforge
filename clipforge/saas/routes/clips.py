"""Clip Studio API: listing, editing, interactive re-render, AI SEO/hooks/thumbnails, comments, guest review, exports, and signed media streaming."""
from __future__ import annotations

import secrets
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ... import ai, analyze
from ..auth import AuthContext, get_auth_context, record_audit, require_workspace_access
from ..crypto import verify_media_token
from ..db import get_db
from ..events import publish_event
from ..models import Clip, ClipComment, ContentProfile, PublishRecord, Source
from ..presets import profile_to_cfg
from ..storage import storage
from ..worker import run_generate_clip_assets, run_rerender_clip

router = APIRouter(prefix="/api/v1", tags=["clips"])


class ClipUpdateIn(BaseModel):
    title: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    thumb_text: str | None = None
    thumb_prompt: str | None = None


class RerenderIn(BaseModel):
    start_sec: float | None = Field(default=None, ge=0)
    end_sec: float | None = Field(default=None, gt=0)
    aspect_ratio: str | None = Field(default=None, pattern="^(9:16|1:1|4:5|16:9)$")
    layout_mode: str | None = Field(default=None, pattern="^(gaming_facecam|talking_head|podcast_split|screen_pip|blur_fill|landscape)$")
    caption_style: str | None = Field(default=None, pattern="^(bold_yellow|neon_pop|minimal_clean|podcast_box|karaoke_glow)$")
    segments: list[dict] | None = None
    layout_json: dict | None = None
    captions: bool = True


class ThumbReqIn(BaseModel):
    prompt: str | None = None


class CommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)
    timestamp_sec: float | None = None
    author_name: str = ""


def _serialize_clip(c: Clip, db: Session) -> dict:
    posts = db.query(PublishRecord).filter(PublishRecord.clip_id == c.id).order_by(PublishRecord.created_at.desc()).all()
    return {
        "id": c.id,
        "workspace_id": c.workspace_id,
        "source_id": c.source_id,
        "job_id": c.job_id,
        "profile_id": c.profile_id,
        "title": c.title,
        "description": c.description,
        "tags": c.tags_json,
        "hooks": c.hooks_json,
        "thumb_text": c.thumb_text,
        "thumb_prompt": c.thumb_prompt,
        "thumb_version": c.thumb_version,
        "video_url": storage.signed_url(c.video_key) if c.video_key else "",
        "clean_video_url": storage.signed_url(c.clean_video_key) if c.clean_video_key else "",
        "preview_url": storage.signed_url(c.preview_jpg_key) if c.preview_jpg_key else "",
        "thumbnail_url": storage.signed_url(c.thumbnail_key) if c.thumbnail_key else "",
        "duration_sec": c.duration_sec,
        "start_sec": c.start_sec,
        "end_sec": c.end_sec,
        "peak_sec": c.peak_sec,
        "aspect_ratio": c.aspect_ratio,
        "layout_mode": c.layout_mode,
        "caption_style": c.caption_style,
        "score": c.score,
        "signal_score": c.signal_score,
        "kw_score": c.kw_score,
        "hype_score": c.hype_score,
        "hype_label": c.hype_label,
        "ai_verdict": c.ai_verdict_json,
        "transcript": c.transcript_text,
        "segments": c.segments_json,
        "layout": c.layout_json,
        "status": c.status,
        "starred": c.starred,
        "approved": c.approved,
        "generated": c.generated,
        "share_token": c.share_token,
        "posts": [
            {
                "id": p.id,
                "platform": p.platform,
                "status": p.status,
                "privacy": p.privacy,
                "external_url": p.external_url,
                "scheduled_at": p.scheduled_at.isoformat() if p.scheduled_at else None,
                "published_at": p.published_at.isoformat() if p.published_at else None,
                "error_message": p.error_message,
            }
            for p in posts
        ],
        "created_at": c.created_at.isoformat(),
    }


@router.get("/workspaces/{ws_id}/clips")
def list_clips(
    ws_id: str,
    status: Optional[str] = Query(default=None),
    starred: Optional[bool] = Query(default=None),
    profile_id: Optional[str] = Query(default=None),
    source_id: Optional[str] = Query(default=None),
    aspect_ratio: Optional[str] = Query(default=None),
    q: Optional[str] = Query(default=None),
    sort: str = Query(default="newest"),
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "viewer")
    qry = db.query(Clip).filter(Clip.workspace_id == ws_id)
    if status:
        qry = qry.filter(Clip.status == status)
    if starred is not None:
        qry = qry.filter(Clip.starred.is_(starred))
    if profile_id:
        qry = qry.filter(Clip.profile_id == profile_id)
    if source_id:
        qry = qry.filter(Clip.source_id == source_id)
    if aspect_ratio:
        qry = qry.filter(Clip.aspect_ratio == aspect_ratio)
    if q:
        pat = f"%{q.strip()}%"
        qry = qry.filter(or_(Clip.title.ilike(pat), Clip.transcript_text.ilike(pat)))
    if sort == "score":
        qry = qry.order_by(Clip.score.desc())
    elif sort == "hype":
        qry = qry.order_by(Clip.hype_score.desc().nullslast())
    elif sort == "starred":
        qry = qry.order_by(Clip.starred.desc(), Clip.created_at.desc())
    else:
        qry = qry.order_by(Clip.created_at.desc())
    return [_serialize_clip(c, db) for c in qry.limit(200).all()]


@router.get("/workspaces/{ws_id}/clips/{clip_id}")
def get_clip(ws_id: str, clip_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    return _serialize_clip(clip, db)


@router.patch("/workspaces/{ws_id}/clips/{clip_id}")
def update_clip(
    ws_id: str,
    clip_id: str,
    body: ClipUpdateIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    if body.title is not None:
        clip.title = body.title[:200]
    if body.description is not None:
        clip.description = body.description
    if body.tags is not None:
        clip.tags_json = body.tags
    if body.thumb_text is not None:
        clip.thumb_text = body.thumb_text[:120]
    if body.thumb_prompt is not None:
        clip.thumb_prompt = body.thumb_prompt
    db.commit()
    db.refresh(clip)
    return _serialize_clip(clip, db)


@router.post("/workspaces/{ws_id}/clips/{clip_id}/rerender")
def rerender_clip(
    ws_id: str,
    clip_id: str,
    body: RerenderIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    if body.start_sec is not None and body.end_sec is not None and body.end_sec <= body.start_sec:
        raise HTTPException(400, "end_sec must be greater than start_sec")
    run_rerender_clip(
        clip.id,
        start_sec=body.start_sec,
        end_sec=body.end_sec,
        aspect_ratio=body.aspect_ratio,
        layout_mode=body.layout_mode,
        caption_style=body.caption_style,
        segments=body.segments,
        layout_json=body.layout_json,
        captions=body.captions,
    )
    db.expire_all()
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    return _serialize_clip(clip, db)


@router.post("/workspaces/{ws_id}/clips/{clip_id}/generate")
def generate_clip_assets(
    ws_id: str,
    clip_id: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    run_generate_clip_assets(clip.id)
    db.expire_all()
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    return _serialize_clip(clip, db)


@router.post("/workspaces/{ws_id}/clips/{clip_id}/thumbnail")
def regen_thumbnail(
    ws_id: str,
    clip_id: str,
    body: ThumbReqIn | None = None,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    run_generate_clip_assets(clip.id, prompt_override=(body.prompt.strip() or None) if body and body.prompt else None, thumb_only=True)
    db.expire_all()
    clip = db.query(Clip).filter(Clip.id == clip_id).first()
    return _serialize_clip(clip, db)


@router.post("/workspaces/{ws_id}/clips/{clip_id}/hooks")
def generate_hooks(
    ws_id: str,
    clip_id: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    prof = db.query(ContentProfile).filter(ContentProfile.id == clip.profile_id).first() if clip.profile_id else None
    cfg = profile_to_cfg(prof) if prof else {"profile_name": "Creator", "ai": {"gemini_text_model": "gemini-2.5-flash"}}
    src = db.query(Source).filter(Source.id == clip.source_id).first() if clip.source_id else None
    hooks = ai.generate_hooks(cfg["ai"]["gemini_text_model"], clip.transcript_text, src.title if src else clip.title, cfg=cfg)
    clip.hooks_json = hooks
    db.commit()
    return {"hooks": hooks}


@router.post("/workspaces/{ws_id}/clips/{clip_id}/star")
def star_clip(
    ws_id: str,
    clip_id: str,
    value: bool = True,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "reviewer")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    clip.starred = value
    db.commit()
    return {"id": clip.id, "starred": clip.starred}


@router.post("/workspaces/{ws_id}/clips/{clip_id}/approve")
def approve_clip(
    ws_id: str,
    clip_id: str,
    value: bool = True,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "reviewer")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    clip.approved = value
    if clip.status in ("new", "in_review", "approved"):
        clip.status = "approved" if value else "in_review"
    clip.approved_by = auth.user.id if value and auth.user else None
    db.commit()
    record_audit(db, ws_id, auth.user.id if auth.user else None, "clip.approved" if value else "clip.unapproved", "clip", clip.id)
    publish_event(ws_id, "clip.updated", {"id": clip.id, "approved": clip.approved, "status": clip.status})
    return {"id": clip.id, "approved": clip.approved, "status": clip.status}


@router.delete("/workspaces/{ws_id}/clips/{clip_id}")
def delete_clip(ws_id: str, clip_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    for k in (clip.video_key, clip.clean_video_key, clip.preview_jpg_key, clip.thumbnail_key, clip.srt_key):
        if k:
            storage.delete(k)
    db.delete(clip)
    db.commit()
    return {"deleted": True}


@router.get("/workspaces/{ws_id}/clips/{clip_id}/comments")
def list_comments(ws_id: str, clip_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    rows = db.query(ClipComment).filter(ClipComment.clip_id == clip_id, ClipComment.workspace_id == ws_id).order_by(ClipComment.created_at).all()
    return [
        {
            "id": r.id,
            "author_name": r.author_name,
            "timestamp_sec": r.timestamp_sec,
            "body": r.body,
            "resolved": r.resolved,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/workspaces/{ws_id}/clips/{clip_id}/comments")
def add_comment(
    ws_id: str,
    clip_id: str,
    body: CommentIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "reviewer")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    c = ClipComment(
        clip_id=clip.id,
        workspace_id=ws_id,
        author_id=auth.user.id if auth.user else None,
        author_name=body.author_name.strip() or (auth.user.full_name if auth.user else "Team Member"),
        timestamp_sec=body.timestamp_sec,
        body=body.body.strip(),
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {
        "id": c.id,
        "author_name": c.author_name,
        "timestamp_sec": c.timestamp_sec,
        "body": c.body,
        "resolved": c.resolved,
        "created_at": c.created_at.isoformat(),
    }


@router.post("/workspaces/{ws_id}/clips/{clip_id}/share")
def create_share_link(ws_id: str, clip_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    if not clip.share_token:
        clip.share_token = secrets.token_urlsafe(24)
        db.commit()
    return {"share_token": clip.share_token}


@router.get("/workspaces/{ws_id}/clips/{clip_id}/export/{fmt}")
def export_clip(
    ws_id: str,
    clip_id: str,
    fmt: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "viewer")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    if fmt == "srt":
        return Response(analyze.format_srt(list(clip.segments_json or [])), media_type="text/plain; charset=utf-8")
    if fmt == "vtt":
        return Response(analyze.format_vtt(list(clip.segments_json or [])), media_type="text/vtt; charset=utf-8")
    if fmt == "clean" and clip.clean_video_key:
        return {"url": storage.signed_url(clip.clean_video_key)}
    if fmt == "mp4" and clip.video_key:
        return {"url": storage.signed_url(clip.video_key)}
    raise HTTPException(404, f"Export '{fmt}' unavailable for this clip")


# ---- Public Guest Client Review Portal (no login needed, scoped to share_token) ----
@router.get("/review/{share_token}")
def guest_review_get(share_token: str, db: Session = Depends(get_db)):
    clip = db.query(Clip).filter(Clip.share_token == share_token).first()
    if not clip:
        raise HTTPException(404, "Review link invalid or revoked")
    comments = db.query(ClipComment).filter(ClipComment.clip_id == clip.id).order_by(ClipComment.created_at).all()
    return {
        "id": clip.id,
        "title": clip.title,
        "description": clip.description,
        "duration_sec": clip.duration_sec,
        "aspect_ratio": clip.aspect_ratio,
        "video_url": storage.signed_url(clip.video_key) if clip.video_key else "",
        "thumbnail_url": storage.signed_url(clip.thumbnail_key) if clip.thumbnail_key else "",
        "transcript": clip.transcript_text,
        "approved": clip.approved,
        "status": clip.status,
        "comments": [
            {"id": c.id, "author_name": c.author_name, "timestamp_sec": c.timestamp_sec, "body": c.body, "created_at": c.created_at.isoformat()}
            for c in comments
        ],
    }


@router.post("/review/{share_token}/approve")
def guest_review_approve(share_token: str, value: bool = True, db: Session = Depends(get_db)):
    clip = db.query(Clip).filter(Clip.share_token == share_token).first()
    if not clip:
        raise HTTPException(404, "Review link invalid")
    clip.approved = value
    if clip.status in ("new", "in_review", "approved"):
        clip.status = "approved" if value else "in_review"
    db.commit()
    return {"approved": clip.approved, "status": clip.status}


@router.post("/review/{share_token}/comments")
def guest_review_comment(share_token: str, body: CommentIn, db: Session = Depends(get_db)):
    clip = db.query(Clip).filter(Clip.share_token == share_token).first()
    if not clip:
        raise HTTPException(404, "Review link invalid")
    c = ClipComment(
        clip_id=clip.id,
        workspace_id=clip.workspace_id,
        author_name=body.author_name.strip() or "Client Reviewer",
        timestamp_sec=body.timestamp_sec,
        body=body.body.strip(),
    )
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "author_name": c.author_name, "timestamp_sec": c.timestamp_sec, "body": c.body}


# ---- Signed Local Storage Media Streaming with HTTP Range Support ----
@router.get("/media/{key:path}")
def serve_signed_media(key: str, sig: str, exp: int, request: Request):
    if not verify_media_token(key, sig, exp):
        raise HTTPException(403, "Invalid or expired media signature")
    try:
        path = storage.local_path(key)
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc
    if not path.is_file():
        raise HTTPException(404, "Media file not found")

    size = path.stat().st_size
    ext = path.suffix.lower()
    ctype = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".srt": "text/plain"}.get(
        ext, "application/octet-stream"
    )
    range_hdr = request.headers.get("range")
    if range_hdr and range_hdr.startswith("bytes="):
        parts = range_hdr[6:].split("-", 1)
        start = int(parts[0]) if parts[0] else 0
        end = int(parts[1]) if parts[1] else size - 1
        end = min(end, size - 1)
        if start > end or start >= size:
            raise HTTPException(416, "Range Not Satisfiable")
        length = end - start + 1

        def _iter_range():
            with path.open("rb") as f:
                f.seek(start)
                rem = length
                while rem > 0:
                    chunk = f.read(min(65536, rem))
                    if not chunk:
                        break
                    rem -= len(chunk)
                    yield chunk

        return StreamingResponse(
            _iter_range(),
            status_code=206,
            media_type=ctype,
            headers={
                "Content-Range": f"bytes {start}-{end}/{size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(length),
            },
        )

    def _iter_all():
        with path.open("rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                yield chunk

    return StreamingResponse(
        _iter_all(),
        media_type=ctype,
        headers={"Accept-Ranges": "bytes", "Content-Length": str(size)},
    )
