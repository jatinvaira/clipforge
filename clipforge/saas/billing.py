"""Subscription plans, metered credit billing, quotas, and Stripe integration."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from .models import UsageEvent, Workspace
from .settings import settings

PLANS: dict[str, dict] = {
    "free": {
        "name": "Starter Free",
        "price_monthly_usd": 0,
        "credits": 100,
        "render_seconds_limit": 1800,
        "storage_bytes_limit": 5 * 1024 * 1024 * 1024,
        "max_members": 2,
        "max_live_streams": 1,
        "max_social_accounts": 1,
        "features": ["Direct upload & VOD URLs", "7 starter content profiles", "Word-synced captions", "MP4 export"],
    },
    "creator": {
        "name": "Creator",
        "price_monthly_usd": 29,
        "credits": 1500,
        "render_seconds_limit": 18000,
        "storage_bytes_limit": 50 * 1024 * 1024 * 1024,
        "max_members": 3,
        "max_live_streams": 3,
        "max_social_accounts": 5,
        "features": ["All 6 layouts & 4 aspect ratios", "AI thumbnails & A/B hooks", "Multi-platform scheduling", "1080p clean-feed & SRT export"],
    },
    "pro": {
        "name": "Pro Studio",
        "price_monthly_usd": 79,
        "credits": 6000,
        "render_seconds_limit": 72000,
        "storage_bytes_limit": 250 * 1024 * 1024 * 1024,
        "max_members": 10,
        "max_live_streams": 10,
        "max_social_accounts": 15,
        "features": ["Semantic & prompt-driven clipping", "Team review & client approval links", "Auto-post scheduler", "Priority workers"],
    },
    "agency": {
        "name": "Agency Scale",
        "price_monthly_usd": 199,
        "credits": 20000,
        "render_seconds_limit": 240000,
        "storage_bytes_limit": 1024 * 1024 * 1024 * 1024,
        "max_members": 50,
        "max_live_streams": 30,
        "max_social_accounts": 100,
        "features": ["Unlimited brand profiles", "REST API & signed webhooks", "Audit logs & RBAC", "Dedicated live-ingest capacity"],
    },
}


def check_workspace_quota(
    ws: Workspace,
    credits_needed: int = 0,
    render_sec: int = 0,
    extra_bytes: int = 0,
) -> None:
    if credits_needed > 0 and ws.credits_balance < credits_needed:
        raise HTTPException(
            status_code=402,
            detail=f"Insufficient AI credits ({ws.credits_balance} left, need {credits_needed}). Upgrade plan or top up credits.",
        )
    if render_sec > 0 and (ws.monthly_render_seconds_used + render_sec) > ws.monthly_render_seconds_limit:
        raise HTTPException(
            status_code=402,
            detail="Monthly render minute quota reached. Upgrade your plan to process more video.",
        )
    if extra_bytes > 0 and (ws.storage_bytes_used + extra_bytes) > ws.storage_bytes_limit:
        raise HTTPException(
            status_code=402,
            detail="Workspace storage limit reached. Delete old sources or upgrade your plan.",
        )


def charge_usage(
    db: Session,
    workspace_id: str,
    purpose: str,
    credits: int = 0,
    render_sec: int = 0,
    storage_bytes_delta: int = 0,
    user_id: str | None = None,
    job_id: str | None = None,
    clip_id: str | None = None,
    model: str = "",
    tokens_in: int = 0,
    tokens_out: int = 0,
    estimated_usd: float = 0.0,
) -> UsageEvent:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if ws:
        if credits:
            ws.credits_balance = max(0, ws.credits_balance - credits)
        if render_sec:
            ws.monthly_render_seconds_used += render_sec
        if storage_bytes_delta:
            ws.storage_bytes_used = max(0, ws.storage_bytes_used + storage_bytes_delta)
    ev = UsageEvent(
        workspace_id=workspace_id,
        user_id=user_id,
        job_id=job_id,
        clip_id=clip_id,
        purpose=purpose,
        model=model,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        credits_charged=credits,
        estimated_usd=round(estimated_usd, 6),
    )
    db.add(ev)
    db.commit()
    return ev


def apply_plan_to_workspace(db: Session, ws: Workspace, plan_key: str, stripe_sub_id: str | None = None) -> Workspace:
    spec = PLANS.get(plan_key)
    if not spec:
        raise HTTPException(status_code=400, detail=f"Unknown plan '{plan_key}'")
    ws.plan = plan_key
    ws.credits_balance = max(ws.credits_balance, spec["credits"])
    ws.monthly_render_seconds_limit = spec["render_seconds_limit"]
    ws.storage_bytes_limit = spec["storage_bytes_limit"]
    if stripe_sub_id is not None:
        ws.stripe_subscription_id = stripe_sub_id
    db.commit()
    db.refresh(ws)
    return ws


def create_checkout_url(db: Session, ws: Workspace, plan_key: str, success_url: str, cancel_url: str) -> dict:
    if plan_key not in PLANS or plan_key == "free":
        raise HTTPException(status_code=400, detail="Select a paid plan (creator, pro, or agency)")
    price_map = {
        "creator": settings.stripe_price_creator,
        "pro": settings.stripe_price_pro,
        "agency": settings.stripe_price_agency,
    }
    price_id = price_map.get(plan_key, "")
    if settings.stripe_secret_key and price_id:
        import stripe

        stripe.api_key = settings.stripe_secret_key
        session = stripe.checkout.Session.create(
            mode="subscription",
            line_items=[{"price": price_id, "quantity": 1}],
            success_url=success_url,
            cancel_url=cancel_url,
            metadata={"workspace_id": ws.id, "plan": plan_key},
            customer=ws.stripe_customer_id or None,
        )
        return {"mode": "stripe", "checkout_url": session.url, "session_id": session.id}

    # Sandbox fallback when Stripe keys aren't configured in dev/test
    apply_plan_to_workspace(db, ws, plan_key)
    return {"mode": "sandbox", "checkout_url": success_url, "plan": plan_key}
