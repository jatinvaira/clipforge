"""Multi-use-case Content Profile routes (system presets + workspace custom profiles)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..auth import AuthContext, get_auth_context, require_workspace_access
from ..db import get_db
from ..models import ContentProfile
from ..ssrf import safe_slug

router = APIRouter(prefix="/api/v1", tags=["profiles"])


class ProfileIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: str = "custom"
    description: str = ""
    language: str = "en"
    keywords: list[str] = Field(default_factory=list)
    weights: dict = Field(default_factory=lambda: {"loudness": 0.25, "jump": 0.25, "heatmap": 0.25, "keywords": 0.25})
    clip_settings: dict = Field(
        default_factory=lambda: {
            "min_seconds": 15,
            "target_seconds": 35,
            "max_seconds": 60,
            "max_per_source": 8,
            "min_score": 0.2,
            "aspect_ratio": "9:16",
            "layout_mode": "blur_fill",
            "caption_style": "bold_yellow",
            "captions": True,
            "analysis_mode": "hybrid",
        }
    )
    seo_prompt_template: str = ""
    hype_prompt_template: str = ""
    judge_prompt_template: str = ""
    thumbnail_prompt_template: str = ""
    brand_kit: dict = Field(default_factory=dict)


def _serialize_profile(p: ContentProfile) -> dict:
    return {
        "id": p.id,
        "workspace_id": p.workspace_id,
        "slug": p.slug,
        "name": p.name,
        "category": p.category,
        "description": p.description,
        "language": p.language,
        "is_system": p.is_system,
        "keywords": p.keywords_json,
        "weights": p.weights_json,
        "clip_settings": p.clip_settings_json,
        "seo_prompt_template": p.seo_prompt_template,
        "hype_prompt_template": p.hype_prompt_template,
        "judge_prompt_template": p.judge_prompt_template,
        "thumbnail_prompt_template": p.thumbnail_prompt_template,
        "brand_kit": p.brand_kit_json,
    }


@router.get("/profiles/presets")
def list_system_presets(db: Session = Depends(get_db)):
    rows = db.query(ContentProfile).filter(ContentProfile.is_system.is_(True)).order_by(ContentProfile.name).all()
    return [_serialize_profile(r) for r in rows]


@router.get("/workspaces/{ws_id}/profiles")
def list_workspace_profiles(ws_id: str, auth: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)):
    require_workspace_access(ws_id, auth, db, "viewer")
    rows = (
        db.query(ContentProfile)
        .filter(or_(ContentProfile.workspace_id == ws_id, ContentProfile.is_system.is_(True)))
        .order_by(ContentProfile.is_system.desc(), ContentProfile.name)
        .all()
    )
    return [_serialize_profile(r) for r in rows]


@router.post("/workspaces/{ws_id}/profiles")
def create_workspace_profile(
    ws_id: str,
    body: ProfileIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    prof = ContentProfile(
        workspace_id=ws_id,
        slug=safe_slug(body.name),
        name=body.name.strip(),
        category=body.category,
        description=body.description,
        language=body.language,
        is_system=False,
        keywords_json=body.keywords,
        weights_json=body.weights,
        clip_settings_json=body.clip_settings,
        seo_prompt_template=body.seo_prompt_template,
        hype_prompt_template=body.hype_prompt_template,
        judge_prompt_template=body.judge_prompt_template,
        thumbnail_prompt_template=body.thumbnail_prompt_template,
        brand_kit_json=body.brand_kit,
    )
    db.add(prof)
    db.commit()
    db.refresh(prof)
    return _serialize_profile(prof)


@router.put("/workspaces/{ws_id}/profiles/{profile_id}")
def update_workspace_profile(
    ws_id: str,
    profile_id: str,
    body: ProfileIn,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    prof = (
        db.query(ContentProfile)
        .filter(ContentProfile.id == profile_id, ContentProfile.workspace_id == ws_id, ContentProfile.is_system.is_(False))
        .first()
    )
    if not prof:
        raise HTTPException(404, "Editable workspace profile not found")
    prof.name = body.name.strip()
    prof.category = body.category
    prof.description = body.description
    prof.language = body.language
    prof.keywords_json = body.keywords
    prof.weights_json = body.weights
    prof.clip_settings_json = body.clip_settings
    prof.seo_prompt_template = body.seo_prompt_template
    prof.hype_prompt_template = body.hype_prompt_template
    prof.judge_prompt_template = body.judge_prompt_template
    prof.thumbnail_prompt_template = body.thumbnail_prompt_template
    prof.brand_kit_json = body.brand_kit
    db.commit()
    db.refresh(prof)
    return _serialize_profile(prof)


@router.post("/workspaces/{ws_id}/profiles/{profile_id}/clone")
def clone_profile(
    ws_id: str,
    profile_id: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "editor")
    src = (
        db.query(ContentProfile)
        .filter(ContentProfile.id == profile_id, or_(ContentProfile.workspace_id == ws_id, ContentProfile.is_system.is_(True)))
        .first()
    )
    if not src:
        raise HTTPException(404, "Profile not found")
    clone = ContentProfile(
        workspace_id=ws_id,
        slug=f"{src.slug}-custom",
        name=f"{src.name} (Custom)",
        category=src.category,
        description=src.description,
        language=src.language,
        is_system=False,
        keywords_json=list(src.keywords_json or []),
        weights_json=dict(src.weights_json or {}),
        clip_settings_json=dict(src.clip_settings_json or {}),
        seo_prompt_template=src.seo_prompt_template,
        hype_prompt_template=src.hype_prompt_template,
        judge_prompt_template=src.judge_prompt_template,
        thumbnail_prompt_template=src.thumbnail_prompt_template,
        brand_kit_json=dict(src.brand_kit_json or {}),
    )
    db.add(clone)
    db.commit()
    db.refresh(clone)
    return _serialize_profile(clone)


@router.delete("/workspaces/{ws_id}/profiles/{profile_id}")
def delete_workspace_profile(
    ws_id: str,
    profile_id: str,
    auth: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
):
    require_workspace_access(ws_id, auth, db, "admin")
    prof = (
        db.query(ContentProfile)
        .filter(ContentProfile.id == profile_id, ContentProfile.workspace_id == ws_id, ContentProfile.is_system.is_(False))
        .first()
    )
    if not prof:
        raise HTTPException(404, "Custom profile not found")
    db.delete(prof)
    db.commit()
    return {"deleted": True}
