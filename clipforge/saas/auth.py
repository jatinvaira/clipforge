"""Authentication, workspace RBAC dependencies, and audit logging."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Query, status
from sqlalchemy.orm import Session

from .crypto import create_access_token, decode_access_token, hash_password, hash_token, verify_password
from .db import get_db
from .models import ApiKey, AuditLog, User, Workspace, WorkspaceMember
from .ssrf import safe_slug

ROLE_ORDER = {
    "viewer": 1,
    "reviewer": 2,
    "editor": 3,
    "admin": 4,
    "owner": 5,
}


@dataclass
class AuthContext:
    user: User | None
    workspace_id: str | None = None
    role: str = "viewer"
    via_api_key: bool = False


def unique_workspace_slug(db: Session, base: str) -> str:
    slug = safe_slug(base, max_len=60)
    cand = slug
    i = 2
    while db.query(Workspace.id).filter(Workspace.slug == cand).first() is not None:
        cand = f"{slug}-{i}"
        i += 1
    return cand


def create_user_and_workspace(
    db: Session,
    email: str,
    password: str,
    full_name: str = "",
    workspace_name: str = "",
) -> tuple[User, Workspace, str]:
    clean_email = email.strip().lower()
    if db.query(User.id).filter(User.email == clean_email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(
        email=clean_email,
        password_hash=hash_password(password),
        full_name=full_name.strip() or clean_email.split("@")[0],
    )
    db.add(user)
    db.flush()

    ws_title = workspace_name.strip() or f"{user.full_name}'s Studio"
    ws = Workspace(
        name=ws_title,
        slug=unique_workspace_slug(db, ws_title),
        owner_id=user.id,
        plan="free",
        credits_balance=100,
        monthly_render_seconds_limit=1800,
        storage_bytes_limit=5 * 1024 * 1024 * 1024,
    )
    db.add(ws)
    db.flush()

    member = WorkspaceMember(workspace_id=ws.id, user_id=user.id, role="owner")
    db.add(member)
    db.commit()
    db.refresh(user)
    db.refresh(ws)
    token = create_access_token(user.id, user.email)
    return user, ws, token


def authenticate_user(db: Session, email: str, password: str) -> User:
    clean_email = email.strip().lower()
    user = db.query(User).filter(User.email == clean_email, User.is_active.is_(True)).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return user


def get_auth_context(
    db: Session = Depends(get_db),
    authorization: Optional[str] = Header(default=None),
    x_api_key: Optional[str] = Header(default=None),
    token: Optional[str] = Query(default=None),
) -> AuthContext:
    raw_jwt = None
    if authorization and authorization.lower().startswith("bearer "):
        raw_jwt = authorization.split(" ", 1)[1].strip()
    elif token:
        raw_jwt = token.strip()

    if raw_jwt:
        try:
            payload = decode_access_token(raw_jwt)
        except Exception as exc:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token") from exc
        user = db.query(User).filter(User.id == payload.get("sub"), User.is_active.is_(True)).first()
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        return AuthContext(user=user)

    if x_api_key:
        ak = (
            db.query(ApiKey)
            .filter(ApiKey.provider == "clipforge", ApiKey.key_hash == hash_token(x_api_key.strip()))
            .first()
        )
        if not ak:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
        return AuthContext(user=None, workspace_id=ak.workspace_id, role="admin", via_api_key=True)

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")


def require_workspace_access(
    workspace_id: str,
    auth: AuthContext,
    db: Session,
    min_role: str = "viewer",
) -> tuple[Workspace, str]:
    ws = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    if auth.via_api_key:
        if auth.workspace_id != workspace_id:
            raise HTTPException(status_code=403, detail="API key does not belong to this workspace")
        role = auth.role
    else:
        assert auth.user is not None
        mem = (
            db.query(WorkspaceMember)
            .filter(WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == auth.user.id)
            .first()
        )
        if not mem:
            raise HTTPException(status_code=403, detail="You do not have access to this workspace")
        role = mem.role

    if ROLE_ORDER.get(role, 0) < ROLE_ORDER.get(min_role, 99):
        raise HTTPException(status_code=403, detail=f"Requires '{min_role}' role or higher")
    return ws, role


def record_audit(
    db: Session,
    workspace_id: str,
    actor_id: str | None,
    action: str,
    resource_type: str,
    resource_id: str = "",
    details: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            workspace_id=workspace_id,
            actor_id=actor_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            details_json=details or {},
        )
    )
    db.commit()
