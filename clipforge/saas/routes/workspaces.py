"""Workspaces, RBAC members/invites, API keys, webhooks, analytics, and Stripe billing routes."""
from __future__ import annotations

import datetime as dt
import secrets

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..auth import AuthContext, get_auth_context, record_audit, require_workspace_access, unique_workspace_slug
from ..billing import PLANS, apply_plan_to_workspace, create_checkout_url
from ..crypto import encrypt_secret, generate_api_key
from ..db import get_db
from ..models import (
    ApiKey,
    AuditLog,
    Clip,
    PublishRecord,
    Source,
    UsageEvent,
    User,
    WebhookEndpoint,
    Workspace,
    WorkspaceInvite,
    WorkspaceMember,
)
from ..settings import settings
from ..ssrf import validate_external_url

router = APIRouter(prefix="/api/v1", tags=["workspaces"])


class WorkspaceCreateIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class InviteIn(BaseModel):
    email: str
    role: str = Field(default="editor", pattern="^(admin|editor|reviewer|viewer)$")


class MemberRoleIn(BaseModel):
    role: str = Field(pattern="^(admin|editor|reviewer|viewer)$")


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    provider: str = Field(default="clipforge", pattern="^(clipforge|gemini|anthropic|openai)$")
    secret: str = ""


class WebhookIn(BaseModel):
    url: str
    events: list[str] = Field(default_factory=lambda: ["*"])


class CheckoutIn(BaseModel):
    plan: str
    success_url: str = ""
    cancel_url: str = ""


@router.get("/billing/plans")
def list_plans():
    return {"plans": PLANS}


@router.post("/workspaces")
def create_workspace(body: WorkspaceCreateIn, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    if auth.user is None:
        raise HTTPException(403, "User session required to create workspaces")
    ws = Workspace(
        name=body.name.strip(),
        slug=unique_workspace_slug(db, body.name),
        owner_id=auth.user.id,
        plan="free",
        credits_balance=100,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMember(workspace_id=ws.id, user_id=auth.user.id, role="owner"))
    db.commit()
    db.refresh(ws)
    return {"id": ws.id, "name": ws.name, "slug": ws.slug, "plan": ws.plan, "role": "owner"}


@router.get("/workspaces/{ws_id}")
def get_workspace(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    ws, role = require_workspace_access(ws_id, auth, db, "viewer")
    return {
        "id": ws.id,
        "name": ws.name,
        "slug": ws.slug,
        "plan": ws.plan,
        "role": role,
        "credits_balance": ws.credits_balance,
        "monthly_render_seconds_used": ws.monthly_render_seconds_used,
        "monthly_render_seconds_limit": ws.monthly_render_seconds_limit,
        "storage_bytes_used": ws.storage_bytes_used,
        "storage_bytes_limit": ws.storage_bytes_limit,
        "settings": ws.settings_json,
    }


@router.get("/workspaces/{ws_id}/members")
def list_members(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    rows = (
        db.query(WorkspaceMember, User)
        .join(User, WorkspaceMember.user_id == User.id)
        .filter(WorkspaceMember.workspace_id == ws_id)
        .all()
    )
    invites = (
        db.query(WorkspaceInvite)
        .filter(WorkspaceInvite.workspace_id == ws_id, WorkspaceInvite.accepted_at.is_(None))
        .all()
    )
    return {
        "members": [
            {"id": m.id, "user_id": u.id, "email": u.email, "full_name": u.full_name, "role": m.role}
            for m, u in rows
        ],
        "invites": [
            {"id": inv.id, "email": inv.email, "role": inv.role, "token": inv.token, "expires_at": inv.expires_at.isoformat()}
            for inv in invites
        ],
    }


@router.post("/workspaces/{ws_id}/invites")
def invite_member(ws_id: str, body: InviteIn, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    ws, _ = require_workspace_access(ws_id, auth, db, "admin")
    plan_spec = PLANS.get(ws.plan, PLANS["free"])
    count = db.query(WorkspaceMember.id).filter(WorkspaceMember.workspace_id == ws_id).count()
    if count >= plan_spec["max_members"]:
        raise HTTPException(402, f"Seat limit ({plan_spec['max_members']}) reached for '{ws.plan}' plan")
    tok = secrets.token_urlsafe(24)
    inv = WorkspaceInvite(
        workspace_id=ws_id,
        email=body.email.strip().lower(),
        role=body.role,
        token=tok,
        invited_by=auth.user.id if auth.user else None,
        expires_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=7),
    )
    db.add(inv)
    db.commit()
    record_audit(db, ws_id, auth.user.id if auth.user else None, "member.invited", "invite", inv.id, {"email": inv.email, "role": inv.role})
    return {"id": inv.id, "email": inv.email, "role": inv.role, "token": inv.token}


@router.post("/invites/{invite_token}/accept")
def accept_invite(invite_token: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    if auth.user is None:
        raise HTTPException(403, "Login as a user to accept workspace invites")
    inv = db.query(WorkspaceInvite).filter(WorkspaceInvite.token == invite_token, WorkspaceInvite.accepted_at.is_(None)).first()
    if not inv:
        raise HTTPException(404, "Invite not found or already used")
    now = dt.datetime.now(dt.timezone.utc)
    exp = inv.expires_at if inv.expires_at.tzinfo else inv.expires_at.replace(tzinfo=dt.timezone.utc)
    if exp < now:
        raise HTTPException(410, "Invite has expired")
    existing = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == inv.workspace_id, WorkspaceMember.user_id == auth.user.id)
        .first()
    )
    if not existing:
        db.add(WorkspaceMember(workspace_id=inv.workspace_id, user_id=auth.user.id, role=inv.role))
    inv.accepted_at = now
    db.commit()
    return {"workspace_id": inv.workspace_id, "role": inv.role}


@router.patch("/workspaces/{ws_id}/members/{member_id}")
def update_member_role(
    ws_id: str,
    member_id: str,
    body: MemberRoleIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "admin")
    mem = db.query(WorkspaceMember).filter(WorkspaceMember.id == member_id, WorkspaceMember.workspace_id == ws_id).first()
    if not mem:
        raise HTTPException(404, "Member not found")
    if mem.role == "owner":
        raise HTTPException(400, "Cannot demote workspace owner")
    mem.role = body.role
    db.commit()
    return {"id": mem.id, "role": mem.role}


@router.get("/workspaces/{ws_id}/api-keys")
def list_api_keys(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "admin")
    rows = db.query(ApiKey).filter(ApiKey.workspace_id == ws_id).order_by(ApiKey.created_at.desc()).all()
    return [
        {"id": k.id, "name": k.name, "provider": k.provider, "key_prefix": k.key_prefix, "created_at": k.created_at.isoformat()}
        for k in rows
    ]


@router.post("/workspaces/{ws_id}/api-keys")
def create_api_key(ws_id: str, body: ApiKeyIn, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "admin")
    if body.provider == "clipforge":
        raw, prefix, khash = generate_api_key()
        ak = ApiKey(workspace_id=ws_id, name=body.name.strip(), provider="clipforge", key_prefix=prefix, key_hash=khash)
        db.add(ak)
        db.commit()
        return {"id": ak.id, "name": ak.name, "provider": ak.provider, "api_key": raw, "key_prefix": prefix}
    if not body.secret.strip():
        raise HTTPException(400, "BYOK secret cannot be empty")
    sec = body.secret.strip()
    ak = ApiKey(
        workspace_id=ws_id,
        name=body.name.strip(),
        provider=body.provider,
        key_prefix=f"{sec[:6]}…",
        encrypted_secret=encrypt_secret(sec),
    )
    db.add(ak)
    db.commit()
    return {"id": ak.id, "name": ak.name, "provider": ak.provider, "key_prefix": ak.key_prefix}


@router.delete("/workspaces/{ws_id}/api-keys/{key_id}")
def delete_api_key(ws_id: str, key_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "admin")
    ak = db.query(ApiKey).filter(ApiKey.id == key_id, ApiKey.workspace_id == ws_id).first()
    if not ak:
        raise HTTPException(404, "Key not found")
    db.delete(ak)
    db.commit()
    return {"deleted": True}


@router.get("/workspaces/{ws_id}/webhooks")
def list_webhooks(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "admin")
    eps = db.query(WebhookEndpoint).filter(WebhookEndpoint.workspace_id == ws_id).all()
    return [{"id": e.id, "url": e.url, "events": e.events_json, "enabled": e.enabled} for e in eps]


@router.post("/workspaces/{ws_id}/webhooks")
def create_webhook(ws_id: str, body: WebhookIn, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "admin")
    try:
        clean_url = validate_external_url(body.url)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    sec = f"whsec_{secrets.token_urlsafe(24)}"
    ep = WebhookEndpoint(workspace_id=ws_id, url=clean_url, events_json=body.events, secret=sec, enabled=True)
    db.add(ep)
    db.commit()
    return {"id": ep.id, "url": ep.url, "events": ep.events_json, "secret": sec}


@router.delete("/workspaces/{ws_id}/webhooks/{wh_id}")
def delete_webhook(ws_id: str, wh_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "admin")
    ep = db.query(WebhookEndpoint).filter(WebhookEndpoint.id == wh_id, WebhookEndpoint.workspace_id == ws_id).first()
    if not ep:
        raise HTTPException(404, "Webhook not found")
    db.delete(ep)
    db.commit()
    return {"deleted": True}


@router.get("/workspaces/{ws_id}/analytics")
def workspace_analytics(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    ws, _ = require_workspace_access(ws_id, auth, db, "viewer")
    clips = db.query(Clip).filter(Clip.workspace_id == ws_id).all()
    sources_count = db.query(func.count(Source.id)).filter(Source.workspace_id == ws_id).scalar() or 0
    posts = db.query(PublishRecord).filter(PublishRecord.workspace_id == ws_id).all()
    usage_rows = db.query(UsageEvent).filter(UsageEvent.workspace_id == ws_id).all()

    by_purpose: dict[str, dict] = {}
    total_usd = 0.0
    for u in usage_rows:
        total_usd += u.estimated_usd
        b = by_purpose.setdefault(u.purpose, {"credits": 0, "usd": 0.0, "count": 0})
        b["credits"] += u.credits_charged
        b["usd"] = round(b["usd"] + u.estimated_usd, 5)
        b["count"] += 1

    by_platform: dict[str, int] = {}
    for p in posts:
        by_platform[p.platform] = by_platform.get(p.platform, 0) + 1

    return {
        "credits_balance": ws.credits_balance,
        "render_seconds_used": ws.monthly_render_seconds_used,
        "render_seconds_limit": ws.monthly_render_seconds_limit,
        "storage_bytes_used": ws.storage_bytes_used,
        "storage_bytes_limit": ws.storage_bytes_limit,
        "counts": {
            "sources": sources_count,
            "clips": len(clips),
            "approved": sum(1 for c in clips if c.approved),
            "posted": sum(1 for c in clips if c.status == "posted"),
            "starred": sum(1 for c in clips if c.starred),
            "generated": sum(1 for c in clips if c.generated),
        },
        "estimated_ai_usd": round(total_usd, 4),
        "usage_by_purpose": by_purpose,
        "posts_by_platform": by_platform,
    }


@router.get("/workspaces/{ws_id}/audit-logs")
def list_audit_logs(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "admin")
    logs = db.query(AuditLog).filter(AuditLog.workspace_id == ws_id).order_by(AuditLog.created_at.desc()).limit(100).all()
    return [
        {
            "id": l.id,
            "actor_id": l.actor_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": l.details_json,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


@router.post("/workspaces/{ws_id}/billing/checkout")
def billing_checkout(ws_id: str, body: CheckoutIn, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    ws, _ = require_workspace_access(ws_id, auth, db, "owner")
    succ = body.success_url or f"{settings.frontend_url}/app/settings?tab=billing&status=success"
    canc = body.cancel_url or f"{settings.frontend_url}/app/settings?tab=billing&status=canceled"
    return create_checkout_url(db, ws, body.plan, succ, canc)


@router.post("/billing/stripe-webhook")
async def stripe_webhook(
    request: Request,
    stripe_signature: str | None = Header(default=None),
    db: Session = Depends(get_db),
):
    payload = await request.body()
    if not settings.stripe_secret_key or not settings.stripe_webhook_secret:
        raise HTTPException(400, "Stripe not configured")
    import stripe

    stripe.api_key = settings.stripe_secret_key
    try:
        ev = stripe.Webhook.construct_event(payload, stripe_signature, settings.stripe_webhook_secret)
    except Exception as exc:
        raise HTTPException(400, f"Invalid Stripe signature: {exc}") from exc

    if ev["type"] == "checkout.session.completed":
        obj = ev["data"]["object"]
        meta = obj.get("metadata") or {}
        ws = db.query(Workspace).filter(Workspace.id == meta.get("workspace_id")).first()
        if ws and meta.get("plan") in PLANS:
            ws.stripe_customer_id = obj.get("customer") or ws.stripe_customer_id
            apply_plan_to_workspace(db, ws, meta["plan"], stripe_sub_id=obj.get("subscription"))
    return {"received": True}
