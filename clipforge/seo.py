"""Niche-agnostic SEO title, description, tags, and thumbnail headline generator."""
from __future__ import annotations

import collections
import json
import os
import re
import string

from . import ai, config

STOP = set(
    "the a an and or but if of to in on at for with is it this that was are be as i you we they he she my your "
    "so just like im its not do dont have has had what when how then than there their from about into".split()
)


def _tags_fit(tags: list[str], limit: int = 480) -> list[str]:
    out, total = [], 0
    for t in tags:
        t = str(t).strip()
        if not t or t.lower() in (x.lower() for x in out):
            continue
        if total + len(t) + 1 > limit:
            break
        out.append(t)
        total += len(t) + 1
    return out


def _credit(cfg: dict, src: dict) -> str:
    if cfg.get("seo", {}).get("credit_source") and src.get("url"):
        return f"\n\nSource: {src.get('title', '')} - {src.get('channel', '')}\n{src['url']}"
    return ""


def _template(cfg: dict, ctx: dict) -> tuple[str, str, list[str], str]:
    s = cfg["seo"]
    profile_name = cfg.get("profile_name") or "Highlight"
    fallback_thumb = s.get("fallback_headline") or profile_name.upper()[:18]
    text = ctx.get("transcript", "")
    words = [w for w in re.findall(r"[a-zA-Z']{4,}", text.lower()) if w not in STOP]
    top = [w for w, _ in collections.Counter(words).most_common(6)]
    first = re.split(r"(?<=[.!?])\s+", text.strip())[0] if text.strip() else ""
    first = re.split(r"[,.!?]", first)[0].strip()
    hook = first if len(first) > 12 else (ctx.get("label") or "Standout Moment")
    if len(hook) > 58:
        hook = hook[:58].rsplit(" ", 1)[0]
    title = string.capwords(hook)
    if len(title) < 28 and profile_name.lower() not in title.lower():
        title = f"{profile_name}: {title}"
    hashtags = " ".join(s.get("base_hashtags") or ["#Shorts"])
    desc = (
        f"{hook}.\n\n"
        f"{(text[:300].strip() or ctx.get('source', {}).get('title', ''))}\n\n"
        f"Subscribe for more {profile_name} clips and highlights.\n\n{hashtags}"
    )
    tags = list(s.get("base_tags") or []) + top
    thumb_words = " ".join(hook.split()[:3]).upper() or fallback_thumb
    return title[:100], desc, tags, thumb_words


def _llm_seo(cfg: dict, ctx: dict, api_key: str | None = None, usage_cb=None) -> tuple[str, str, list[str], str]:
    import anthropic

    s = cfg["seo"]
    profile_name = cfg.get("profile_name") or "Creator"
    directive = s.get("prompt_template") or f"Write engaging short-form metadata for a {profile_name} channel."
    voice = f"\nBrand voice: {s['brand_voice']}" if s.get("brand_voice") else ""
    hashtags = " ".join(s.get("base_hashtags") or ["#Shorts"])
    prompt = (
        f"{directive}{voice}\n"
        f"Profile: {profile_name}\n"
        f"Clip transcript: {(ctx.get('transcript') or '')[:1500] or '(no speech)'}\n"
        f"Source video: {ctx.get('source', {}).get('title', '')} by {ctx.get('source', {}).get('channel', '')}\n"
        f"Clip length: {ctx.get('duration', 30)}s\n"
        'Return ONLY JSON: {"title": "<=70 chars, compelling hook", '
        f'"description": "3-4 sentences with natural keywords, CTA, and hashtags ({hashtags})", '
        '"tags": ["12-18 relevant tags without #"], "thumb_text": "2-3 punchy words"}'
    )
    if os.environ.get("ANTHROPIC_API_KEY") and s.get("provider") in ("anthropic", "auto") and not api_key:
        r = anthropic.Anthropic().messages.create(
            model=s.get("model", "claude-haiku-4-5"),
            max_tokens=700,
            messages=[{"role": "user", "content": prompt}],
        )
        j = json.loads(re.search(r"\{.*\}", r.content[0].text, re.S).group(0))
    else:
        j = ai.text_json(
            cfg.get("ai", {}).get("gemini_text_model", "gemini-2.5-flash"),
            prompt,
            tag="seo",
            cfg=cfg,
            api_key=api_key,
            usage_cb=usage_cb,
        )
    return j["title"], j["description"], j.get("tags", []), j.get("thumb_text", s.get("fallback_headline", "HIGHLIGHT"))


def generate(ctx: dict, cfg: dict | None = None, api_key: str | None = None, usage_cb=None) -> dict:
    cfg = cfg or config.load()
    use_ai = cfg.get("seo", {}).get("provider") != "template" and (
        bool(os.environ.get("ANTHROPIC_API_KEY")) or bool(ai.key(api_key))
    )
    try:
        title, desc, tags, thumb = _llm_seo(cfg, ctx, api_key=api_key, usage_cb=usage_cb) if use_ai else _template(cfg, ctx)
    except Exception:
        title, desc, tags, thumb = _template(cfg, ctx)
    if "#shorts" not in desc.lower() and cfg.get("clip", {}).get("aspect_ratio", "9:16") == "9:16":
        desc += " #Shorts"
    return {
        "title": title[:100],
        "description": desc + _credit(cfg, ctx.get("source") or {}),
        "tags": _tags_fit(list(tags) + list(cfg.get("seo", {}).get("base_tags") or [])),
        "thumb_text": thumb,
    }


def generate_title(ctx: dict, cfg: dict | None = None, api_key: str | None = None, usage_cb=None) -> str:
    cfg = cfg or config.load()
    t = None
    profile_name = cfg.get("profile_name") or "Creator"
    if cfg.get("seo", {}).get("provider") != "template" and ai.key(api_key):
        try:
            p = (
                f"Write one punchy short-form video title (<=70 chars, strong curiosity/value hook, no clickbait lies) "
                f"for a '{profile_name}' channel based on this transcript: {(ctx.get('transcript') or '')[:600] or '(no speech)'}\n"
                'Return ONLY JSON {"title": "..."}'
            )
            t = ai.text_json(
                cfg.get("ai", {}).get("gemini_text_model", "gemini-2.5-flash"),
                p,
                tag="title",
                think="minimal",
                cfg=cfg,
                api_key=api_key,
                usage_cb=usage_cb,
            )["title"]
        except Exception:
            t = None
    return (t or _template(cfg, ctx)[0])[:100]
