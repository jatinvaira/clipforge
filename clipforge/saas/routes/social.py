"""Multi-platform OAuth accounts, publishing (immediate or scheduled), and content calendar routes."""
from __future__ import annotations

import datetime as dt
import json

import jwt
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..auth import AuthContext, get_auth_context, record_audit, require_workspace_access
from ..billing import PLANS
from ..crypto import encrypt_secret
from ..db import get_db
from ..models import Clip, PublishRecord, SocialAccount
from ..publishers import SUPPORTED_PLATFORMS, build_oauth_authorize_url, exchange_youtube_code, platform_configured
from ..settings import settings
from ..worker import enqueue_publish

router = APIRouter(prefix="/api/v1", tags=["social"])


class SandboxConnectIn(BaseModel):
    account_name: str = "Demo Creator Channel"
    account_handle: str = "@demo_studio"


class PublishIn(BaseModel):
    social_account_id: str
    privacy: str = "private"
    scheduled_at: str | None = None


@router.get("/workspaces/{ws_id}/social/platforms")
def list_platforms(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    return [
        {
            "platform": k,
            "label": v["label"],
            "supports_schedule": v["supports_schedule"],
            "oauth_configured": platform_configured(k),
        }
        for k, v in SUPPORTED_PLATFORMS.items()
    ]


@router.get("/workspaces/{ws_id}/social/accounts")
def list_social_accounts(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    rows = db.query(SocialAccount).filter(SocialAccount.workspace_id == ws_id).order_by(SocialAccount.created_at.desc()).all()
    return [
        {
            "id": a.id,
            "platform": a.platform,
            "account_name": a.account_name,
            "account_handle": a.account_handle,
            "external_id": a.external_id,
            "status": a.status,
            "created_at": a.created_at.isoformat(),
        }
        for a in rows
    ]


@router.post("/workspaces/{ws_id}/social/oauth/{platform}/start")
def start_oauth(
    ws_id: str,
    platform: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    if platform not in SUPPORTED_PLATFORMS:
        raise HTTPException(400, f"Unsupported platform '{platform}'")
    ws, _ = require_workspace_access(ws_id, auth, db, "admin")
    plan_spec = PLANS.get(ws.plan, PLANS["free"])
    cnt = db.query(SocialAccount.id).filter(SocialAccount.workspace_id == ws_id).count()
    if cnt >= plan_spec["max_social_accounts"]:
        raise HTTPException(402, f"Connected social channel limit ({plan_spec['max_social_accounts']}) reached")
    state = jwt.encode(
        {
            "ws_id": ws_id,
            "user_id": auth.user.id if auth.user else "",
            "platform": platform,
            "exp": dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=15),
        },
        settings.jwt_secret,
        algorithm="HS256",
    )
    callback = f"{settings.app_base_url}/api/v1/social/oauth/{platform}/callback"
    return build_oauth_authorize_url(platform, state, callback)


@router.get("/social/oauth/{platform}/callback")
def oauth_callback(platform: str, code: str, state: str, db: Session = Depends(get_db)):
    try:
        st = jwt.decode(state, settings.jwt_secret, algorithms=["HS256"])
    except Exception as exc:
        raise HTTPException(400, "Invalid or expired OAuth state") from exc
    if st.get("platform") != platform:
        raise HTTPException(400, "OAuth platform mismatch")
    ws_id = st["ws_id"]
    callback = f"{settings.app_base_url}/api/v1/social/oauth/{platform}/callback"
    if platform == "youtube":
        info = exchange_youtube_code(code, callback)
    else:
        raise HTTPException(400, f"Direct callback exchange for {platform} requires production app keys")
    acct = SocialAccount(workspace_id=ws_id, platform=platform, status="connected", **info)
    db.add(acct)
    db.commit()
    return RedirectResponse(f"{settings.frontend_url}/app/settings?tab=social&connected={platform}")


@router.post("/workspaces/{ws_id}/social/oauth/{platform}/sandbox")
def connect_sandbox_account(
    ws_id: str,
    platform: str,
    body: SandboxConnectIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    if platform not in SUPPORTED_PLATFORMS:
        raise HTTPException(400, f"Unsupported platform '{platform}'")
    ws, _ = require_workspace_access(ws_id, auth, db, "admin")
    plan_spec = PLANS.get(ws.plan, PLANS["free"])
    cnt = db.query(SocialAccount.id).filter(SocialAccount.workspace_id == ws_id).count()
    if cnt >= plan_spec["max_social_accounts"]:
        raise HTTPException(402, f"Connected social channel limit ({plan_spec['max_social_accounts']}) reached")
    acct = SocialAccount(
        workspace_id=ws_id,
        platform=platform,
        account_name=body.account_name.strip(),
        account_handle=body.account_handle.strip(),
        external_id=f"sbx_{platform}",
        encrypted_credentials=encrypt_secret(json.dumps({"sandbox": True})),
        scopes="sandbox",
        status="sandbox",
    )
    db.add(acct)
    db.commit()
    db.refresh(acct)
    return {
        "id": acct.id,
        "platform": acct.platform,
        "account_name": acct.account_name,
        "account_handle": acct.account_handle,
        "status": acct.status,
    }


@router.delete("/workspaces/{ws_id}/social/accounts/{acct_id}")
def delete_social_account(
    ws_id: str,
    acct_id: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "admin")
    acct = db.query(SocialAccount).filter(SocialAccount.id == acct_id, SocialAccount.workspace_id == ws_id).first()
    if not acct:
        raise HTTPException(404, "Social account not found")
    db.delete(acct)
    db.commit()
    return {"deleted": True}


@router.post("/workspaces/{ws_id}/clips/{clip_id}/publish")
def publish_clip(
    ws_id: str,
    clip_id: str,
    body: PublishIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    clip = db.query(Clip).filter(Clip.id == clip_id, Clip.workspace_id == ws_id).first()
    if not clip:
        raise HTTPException(404, "Clip not found")
    acct = db.query(SocialAccount).filter(SocialAccount.id == body.social_account_id, SocialAccount.workspace_id == ws_id).first()
    if not acct:
        raise HTTPException(404, "Social account not found")

    sched_dt = None
    status = "queued"
    if body.scheduled_at:
        try:
            sched_dt = dt.datetime.fromisoformat(body.scheduled_at.replace("Z", "+00:00"))
        except Exception as exc:
            raise HTTPException(400, "Invalid ISO8601 scheduled_at timestamp") from exc
        if sched_dt > dt.datetime.now(dt.timezone.utc):
            status = "scheduled"

    rec = PublishRecord(
        clip_id=clip.id,
        workspace_id=ws_id,
        social_account_id=acct.id,
        platform=acct.platform,
        privacy=body.privacy,
        scheduled_at=sched_dt,
        status=status,
    )
    db.add(rec)
    if status == "scheduled":
        clip.status = "scheduled"
    db.commit()
    db.refresh(rec)

    if status == "queued":
        enqueue_publish(rec.id)

    record_audit(db, ws_id, auth.user.id if auth.user else None, "clip.publish_requested", "publish_record", rec.id, {"platform": acct.platform})
    return {
        "id": rec.id,
        "clip_id": rec.clip_id,
        "platform": rec.platform,
        "status": rec.status,
        "scheduled_at": rec.scheduled_at.isoformat() if rec.scheduled_at else None,
    }


@router.get("/workspaces/{ws_id}/calendar")
def get_calendar(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    rows = (
        db.query(PublishRecord, Clip)
        .join(Clip, PublishRecord.clip_id == Clip.id)
        .filter(PublishRecord.workspace_id == ws_id)
        .order_by(PublishRecord.scheduled_at.asc().nullslast(), PublishRecord.created_at.desc())
        .all()
    )
    return [
        {
            "id": p.id,
            "clip_id": c.id,
            "clip_title": c.title,
            "platform": p.platform,
            "privacy": p.privacy,
            "status": p.status,
            "scheduled_at": p.scheduled_at.isoformat() if p.scheduled_at else None,
            "published_at": p.published_at.isoformat() if p.published_at else None,
            "external_url": p.external_url,
            "error_message": p.error_message,
        }
        for p, c in rows
    ]
