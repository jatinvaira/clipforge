"""Authentication routes: signup, login, and current-user profile."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..auth import AuthContext, authenticate_user, create_user_and_workspace, get_auth_context
from ..crypto import create_access_token
from ..db import get_db
from ..models import Workspace, WorkspaceMember

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class SignupIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    full_name: str = ""
    workspace_name: str = ""


class LoginIn(BaseModel):
    email: str
    password: str


def _user_payload(db: Session, user) -> dict:
    mems = db.query(WorkspaceMember).filter(WorkspaceMember.user_id == user.id).all()
    ws_ids = [m.workspace_id for m in mems]
    role_map = {m.workspace_id: m.role for m in mems}
    wss = db.query(Workspace).filter(Workspace.id.in_(ws_ids)).all() if ws_ids else []
    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "avatar_url": user.avatar_url,
        },
        "workspaces": [
            {
                "id": w.id,
                "name": w.name,
                "slug": w.slug,
                "plan": w.plan,
                "role": role_map.get(w.id, "viewer"),
                "credits_balance": w.credits_balance,
                "monthly_render_seconds_used": w.monthly_render_seconds_used,
                "monthly_render_seconds_limit": w.monthly_render_seconds_limit,
                "storage_bytes_used": w.storage_bytes_used,
                "storage_bytes_limit": w.storage_bytes_limit,
            }
            for w in wss
        ],
    }


@router.post("/signup")
def signup(body: SignupIn, db: Session = Depends(get_db)):
    if "@" not in body.email:
        raise HTTPException(400, "Valid email required")
    user, _ws, token = create_user_and_workspace(db, body.email, body.password, body.full_name, body.workspace_name)
    return {"access_token": token, "token_type": "bearer", **_user_payload(db, user)}


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = authenticate_user(db, body.email, body.password)
    token = create_access_token(user.id, user.email)
    return {"access_token": token, "token_type": "bearer", **_user_payload(db, user)}


@router.get("/me")
def me(auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    if auth.via_api_key or auth.user is None:
        ws = db.query(Workspace).filter(Workspace.id == auth.workspace_id).first()
        return {"user": None, "via_api_key": True, "workspaces": [{"id": ws.id, "name": ws.name, "role": auth.role}] if ws else []}
    return _user_payload(db, auth.user)
