"""Niche-agnostic hype / insight rating agent for candidate clip windows."""
from __future__ import annotations

import re

from . import ai, usage


def rate(wins: list[dict], cfg: dict, api_key: str | None = None, usage_cb=None) -> int | None:
    """Annotate candidate windows with hype score, label, and star flag using the active ContentProfile."""
    a = cfg["agent"]
    cand = sorted(wins, key=lambda w: -w["score"])[: a["max_candidates"]]
    if not cand:
        return 0
    profile_name = cfg.get("profile_name", "Creator")
    directive = a.get("prompt_template") or (
        f"Rate {profile_name} moments 0-10 (10=must-watch hook, funny, shocking, or high-value; 0=dead air or filler)."
    )
    prompt = (
        f"{directive}\n"
        'Lines are id|signal_0_to_9|caption. Reply ONLY JSON [{"i":id,"s":score,"l":"3-6 word label"}].\n'
    )
    lines = []
    for n, w in enumerate(cand):
        text = re.sub(r"\s+", " ", w.get("transcript", "")).strip()[: a["caption_chars"]] or "(no speech)"
        lines.append(f"{n}|{int(min(9, w.get('signal', 0.5) * 9))}|{text}")
    try:
        res = ai.text_json(
            a["model"],
            prompt + "\n".join(lines),
            tag="agent",
            think="minimal",
            cfg=cfg,
            api_key=api_key,
            usage_cb=usage_cb,
        )
    except usage.BudgetExceeded:
        return None
    except Exception:
        return None
    for r in res if isinstance(res, list) else []:
        try:
            w = cand[int(r["i"])]
            w["hype"] = float(r["s"])
            w["label"] = str(r.get("l", ""))[:60]
            w["star"] = w["hype"] >= a["min_hype"]
        except Exception:
            continue
    return sum(1 for w in cand if w.get("star"))
