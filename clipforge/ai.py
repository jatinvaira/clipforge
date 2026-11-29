"""Multi-provider AI helpers (Gemini, Anthropic, OpenAI) with dynamic profile prompts and usage callbacks."""
from __future__ import annotations

import base64
import json
import os
import re
import urllib.error
import urllib.request
from typing import Callable

BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def key(override: str | None = None) -> str | None:
    return (
        override
        or os.environ.get("AISTUDIOKEY")
        or os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
    )


def _url(model: str, cfg: dict | None = None) -> str:
    a = (cfg or {}).get("ai", {})
    if a.get("backend") == "vertex":
        loc, proj = a.get("vertex_location", "global"), a.get("vertex_project", "")
        host = "aiplatform.googleapis.com" if loc == "global" else f"{loc}-aiplatform.googleapis.com"
        return f"https://{host}/v1/projects/{proj}/locations/{loc}/publishers/google/models/{model}:generateContent"
    return f"{BASE}/{model}:generateContent"


def _post(
    model: str,
    body: dict,
    timeout: int = 120,
    tag: str = "misc",
    cfg: dict | None = None,
    api_key: str | None = None,
    usage_cb: Callable[[str, dict, str], None] | None = None,
) -> dict:
    k = key(api_key)
    if not k:
        raise RuntimeError("No Gemini API key configured")
    if usage_cb is None:
        from . import usage
        usage.check()
    url = _url(model, cfg)
    if "aiplatform" in url:
        for c in body["contents"]:
            c.setdefault("role", "user")
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": k},
    )
    r = json.load(urllib.request.urlopen(req, timeout=timeout))
    meta = r.get("usageMetadata") or {}
    if usage_cb is not None:
        usage_cb(model, meta, tag)
    else:
        from . import usage
        usage.record(model, meta, tag)
    return r


def _img(b: bytes) -> dict:
    return {"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(b).decode()}}


def text_json(
    model: str,
    prompt: str,
    images: list[bytes] | None = None,
    tag: str = "misc",
    think: str | None = None,
    cfg: dict | None = None,
    api_key: str | None = None,
    usage_cb: Callable[[str, dict, str], None] | None = None,
):
    parts = [{"text": prompt}] + [_img(b) for b in (images or [])]
    gc: dict = {"responseMimeType": "application/json"}
    if think:
        gc["thinkingConfig"] = {"thinkingLevel": think}
    try:
        r = _post(model, {"contents": [{"parts": parts}], "generationConfig": gc}, tag=tag, cfg=cfg, api_key=api_key, usage_cb=usage_cb)
    except urllib.error.HTTPError as e:
        if not think or e.code != 400:
            raise
        gc.pop("thinkingConfig", None)
        r = _post(model, {"contents": [{"parts": parts}], "generationConfig": gc}, tag=tag, cfg=cfg, api_key=api_key, usage_cb=usage_cb)
    raw = r["candidates"][0]["content"]["parts"][0]["text"]
    return json.loads(raw)


def judge(
    model: str,
    transcript: str,
    source_title: str,
    cfg: dict | None = None,
    api_key: str | None = None,
    usage_cb: Callable[[str, dict, str], None] | None = None,
) -> dict | None:
    """Evaluate clip quality, relevance to workspace profile, and brand safety."""
    if not key(api_key):
        return None
    profile_name = (cfg or {}).get("profile_name", "General Video")
    criteria = (cfg or {}).get("ai", {}).get("judge_prompt_template") or (
        f"Evaluate whether this clip fits a '{profile_name}' channel, has a strong hook, and is brand-safe."
    )
    p = (
        f"You curate clips for a '{profile_name}' content profile.\n"
        f"Criteria: {criteria}\n"
        f"Source video: {source_title}\n"
        f"Clip transcript: {(transcript or '')[:1500] or '(no speech)'}\n"
        'Return ONLY JSON: {"relevant": true/false, "viral_score": 0-10, "safe": true/false, "reason": "<=18 words"}'
    )
    try:
        return text_json(model, p, tag="judge", think="minimal", cfg=cfg, api_key=api_key, usage_cb=usage_cb)
    except Exception:
        return None


def _fallback_hooks(profile_name: str, transcript: str, source_title: str) -> list[dict]:
    snippet = re.split(r"[.!?\n]", (transcript or "").strip())[0][:55].strip() or source_title[:55] or "Key Highlight"
    return [
        {"angle": "Curiosity", "title": f"Why Nobody Saw This Coming: {snippet[:40]}", "thumb_text": "WAIT FOR IT"},
        {"angle": "Direct Value", "title": f"{profile_name}: {snippet[:52]}", "thumb_text": "KEY MOMENT"},
        {"angle": "Story Hook", "title": f"The Exact Moment Everything Changed ({snippet[:32]})", "thumb_text": "TURNING POINT"},
    ]


def generate_hooks(
    model: str,
    transcript: str,
    source_title: str,
    cfg: dict | None = None,
    api_key: str | None = None,
    usage_cb: Callable[[str, dict, str], None] | None = None,
) -> list[dict]:
    """Generate 3 A/B title & hook variations (curiosity, contrarian, story)."""
    profile_name = (cfg or {}).get("profile_name", "Creator")
    if not key(api_key):
        return _fallback_hooks(profile_name, transcript, source_title)
    p = (
        f"Profile: {profile_name}\nSource: {source_title}\nTranscript: {(transcript or '')[:1200]}\n"
        "Generate 3 distinct short-form title + thumbnail text options for A/B testing.\n"
        'Return ONLY JSON array: [{"angle":"Curiosity|Contrarian|Story","title":"<=70 chars","thumb_text":"2-4 CAPS words"}]'
    )
    try:
        res = text_json(model, p, tag="hooks", think="minimal", cfg=cfg, api_key=api_key, usage_cb=usage_cb)
        return res[:3] if isinstance(res, list) and res else _fallback_hooks(profile_name, transcript, source_title)
    except Exception:
        return _fallback_hooks(profile_name, transcript, source_title)


def semantic_windows(
    model: str,
    transcript_lines: list[dict],
    cfg: dict,
    custom_prompt: str = "",
    api_key: str | None = None,
    usage_cb: Callable[[str, dict, str], None] | None = None,
) -> list[dict]:
    """Ask an LLM to pick complete topic/story windows directly from timestamped transcript lines."""
    if not key(api_key) or not transcript_lines:
        return []
    cc = cfg["clip"]
    packed = "\n".join(f"[{ln['start']:.1f}-{ln['end']:.1f}] {ln['text'][:160]}" for ln in transcript_lines[:220])
    goal = custom_prompt.strip() or cfg.get("agent", {}).get("prompt_template") or f"Pick the strongest standalone moments for {cfg.get('profile_name', 'this channel')}."
    p = (
        f"You are an expert video editor for '{cfg.get('profile_name', 'Creators')}'.\n"
        f"Goal: {goal}\n"
        f"Pick up to {cc['max_per_source']} non-overlapping clips, each {cc['min_seconds']}s to {cc['max_seconds']}s long.\n"
        "Return ONLY JSON array: [{\"start\": float_sec, \"end\": float_sec, \"score\": 0.0-1.0, \"label\": \"short topic title\"}]\n"
        f"Transcript:\n{packed}"
    )
    try:
        res = text_json(model, p, tag="semantic", think="minimal", cfg=cfg, api_key=api_key, usage_cb=usage_cb)
        return res if isinstance(res, list) else []
    except Exception:
        return []


def image(
    model: str,
    prompt: str,
    refs: list[bytes] | None = None,
    aspect: str = "9:16",
    tag: str = "thumbnail",
    cfg: dict | None = None,
    api_key: str | None = None,
    usage_cb: Callable[[str, dict, str], None] | None = None,
) -> bytes:
    """Return image bytes from a Gemini image model."""
    parts = [{"text": prompt}] + [_img(b) for b in (refs or [])]
    r = _post(
        model,
        {
            "contents": [{"parts": parts}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": {"aspectRatio": aspect}},
        },
        tag=tag,
        cfg=cfg,
        api_key=api_key,
        usage_cb=usage_cb,
    )
    for part in r["candidates"][0]["content"]["parts"]:
        d = part.get("inlineData") or part.get("inline_data")
        if d:
            return base64.b64decode(d["data"])
    raise RuntimeError("no image returned")
