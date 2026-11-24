"""Universal built-in Content Profile presets replacing hardcoded GTA 6 assumptions."""
from __future__ import annotations

from sqlalchemy.orm import Session

from .models import ContentProfile

SYSTEM_PROFILES: list[dict] = [
    {
        "slug": "gaming-highlights",
        "name": "Gaming & Esports",
        "category": "gaming",
        "description": "High-energy gameplay moments, clutches, fails, reactions, and live stream hype with top-game / bottom-facecam layout.",
        "language": "en",
        "keywords_json": [
            "clutch", "no way", "oh my god", "omg", "insane", "crazy", "wtf",
            "let's go", "unbelievable", "gg", "headshot", "ace", "boss", "record",
        ],
        "weights_json": {"loudness": 0.35, "jump": 0.25, "heatmap": 0.25, "keywords": 0.15},
        "clip_settings_json": {
            "min_seconds": 15, "target_seconds": 30, "max_seconds": 55, "max_per_source": 8,
            "min_score": 0.22, "aspect_ratio": "9:16", "layout_mode": "gaming_facecam",
            "caption_style": "bold_yellow", "captions": True, "analysis_mode": "hybrid",
        },
        "seo_prompt_template": "Write punchy YouTube Shorts / Reels / TikTok metadata for a viral gaming clip. Emphasize skill, reaction, or comedy without clickbait lies.",
        "hype_prompt_template": "Rate gaming stream moments 0-10 for hype, comedy, clutch skill, or shock value (10=viral reaction/clutch, 0=dead air).",
        "judge_prompt_template": "Evaluate if this gaming clip has a strong standalone hook, clear entertainment value, and brand-safe language.",
        "thumbnail_prompt_template": (
            "ROLE: GAMING THUMBNAIL ART DIRECTOR\n"
            "Analyze the 3 gameplay frames and caption to craft one high-contrast, cinematic gaming thumbnail brief.\n"
            "Keep recognizable characters, HUD cues, and action focal points faithful. Use a 2-4 word curiosity headline only if it adds punch.\n"
            "{format_spec}"
        ),
        "brand_kit_json": {
            "primary_color": "#FF3D7F", "accent_color": "#00E5FF", "font_family": "DejaVu Sans",
            "base_tags": ["gaming", "gaming clips", "shorts", "highlights", "twitch clips"],
            "base_hashtags": ["#Gaming", "#Shorts", "#Highlights"],
            "fallback_headline": "INSANE PLAY", "youtube_category_id": "20",
        },
    },
    {
        "slug": "podcast-interviews",
        "name": "Podcasts & Interviews",
        "category": "podcast",
        "description": "Topic-driven insight clips, hot takes, debates, and Q&A moments with active-speaker & 2-speaker split layouts.",
        "language": "en",
        "keywords_json": [
            "secret", "mistake", "truth", "never", "actually", "billion", "lesson",
            "advice", "controversial", "story", "why", "most people", "changed my life",
        ],
        "weights_json": {"loudness": 0.15, "jump": 0.15, "heatmap": 0.30, "keywords": 0.40},
        "clip_settings_json": {
            "min_seconds": 25, "target_seconds": 48, "max_seconds": 85, "max_per_source": 10,
            "min_score": 0.18, "aspect_ratio": "9:16", "layout_mode": "podcast_split",
            "caption_style": "podcast_box", "captions": True, "analysis_mode": "semantic",
        },
        "seo_prompt_template": "Write insightful, curiosity-driven short-form copy for a podcast/interview clip. Lead with the core contrarian takeaway or quote.",
        "hype_prompt_template": "Rate podcast moments 0-10 for intellectual hook, emotional resonance, storytelling, or quotable hot takes.",
        "judge_prompt_template": "Check whether this podcast excerpt delivers a complete, standalone thought without needing prior episode context.",
        "thumbnail_prompt_template": (
            "ROLE: PODCAST & CREATOR THUMBNAIL DIRECTOR\n"
            "Design a crisp editorial portrait thumbnail focusing on the speaker's expression, studio mood, and a bold 2-4 word quote hook.\n"
            "{format_spec}"
        ),
        "brand_kit_json": {
            "primary_color": "#7C5CFF", "accent_color": "#FFD166", "font_family": "DejaVu Sans",
            "base_tags": ["podcast", "podcast clips", "interview", "mindset", "shorts"],
            "base_hashtags": ["#Podcast", "#Clips", "#Shorts"],
            "fallback_headline": "THE TRUTH", "youtube_category_id": "22",
        },
    },
    {
        "slug": "education-courses",
        "name": "Education & Tutorials",
        "category": "education",
        "description": "Extract clear step-by-step explanations, frameworks, code walkthroughs, and aha-moments from lectures and tutorials.",
        "language": "en",
        "keywords_json": [
            "step one", "important", "example", "how to", "framework", "remember",
            "pro tip", "shortcut", "common mistake", "formula", "architecture", "summary",
        ],
        "weights_json": {"loudness": 0.10, "jump": 0.10, "heatmap": 0.35, "keywords": 0.45},
        "clip_settings_json": {
            "min_seconds": 20, "target_seconds": 45, "max_seconds": 75, "max_per_source": 8,
            "min_score": 0.18, "aspect_ratio": "9:16", "layout_mode": "screen_pip",
            "caption_style": "minimal_clean", "captions": True, "analysis_mode": "semantic",
        },
        "seo_prompt_template": "Write clear, searchable educational metadata highlighting what the viewer will learn in under 60 seconds.",
        "hype_prompt_template": "Rate educational segments 0-10 for clarity, actionable value, and 'aha moment' teachability.",
        "judge_prompt_template": "Verify that the clip teaches one self-contained concept clearly with accurate terminology.",
        "thumbnail_prompt_template": (
            "ROLE: EDUCATIONAL THUMBNAIL DESIGNER\n"
            "Create a clean, modern thumbnail spotlighting the visual diagram/screen subject and a clear 2-4 word learning hook.\n"
            "{format_spec}"
        ),
        "brand_kit_json": {
            "primary_color": "#10B981", "accent_color": "#FFFFFF", "font_family": "DejaVu Sans",
            "base_tags": ["tutorial", "learn", "education", "howto", "tips"],
            "base_hashtags": ["#LearnOnShorts", "#Tutorial", "#Tips"],
            "fallback_headline": "PRO TIP", "youtube_category_id": "27",
        },
    },
    {
        "slug": "tech-saas-demos",
        "name": "SaaS, Tech & Product Demos",
        "category": "tech_demo",
        "description": "Turn webinars, launch keynotes, and product walkthroughs into crisp feature spotlights and customer proof clips.",
        "language": "en",
        "keywords_json": [
            "launch", "introducing", "feature", "workflow", "automate", "faster",
            "benchmark", "ai", "demo", "live", "customers", "save hours", "pricing",
        ],
        "weights_json": {"loudness": 0.15, "jump": 0.15, "heatmap": 0.30, "keywords": 0.40},
        "clip_settings_json": {
            "min_seconds": 18, "target_seconds": 35, "max_seconds": 60, "max_per_source": 8,
            "min_score": 0.18, "aspect_ratio": "16:9", "layout_mode": "landscape",
            "caption_style": "minimal_clean", "captions": True, "analysis_mode": "semantic",
        },
        "seo_prompt_template": "Write conversion-focused product & tech metadata for LinkedIn, X, and YouTube highlighting the problem solved and result.",
        "hype_prompt_template": "Rate product demo moments 0-10 for 'wow' factor, clarity of benefit, and visual demonstration strength.",
        "judge_prompt_template": "Assess if the clip clearly showcases a compelling product capability or insight for B2B/tech buyers.",
        "thumbnail_prompt_template": (
            "ROLE: TECH BRAND THUMBNAIL DIRECTOR\n"
            "Craft a sleek SaaS-grade thumbnail with sharp UI/hardware focal framing, crisp lighting, and minimal 2-3 word headline.\n"
            "{format_spec}"
        ),
        "brand_kit_json": {
            "primary_color": "#3B82F6", "accent_color": "#38BDF8", "font_family": "DejaVu Sans",
            "base_tags": ["tech", "saas", "ai tools", "product demo", "productivity"],
            "base_hashtags": ["#Tech", "#SaaS", "#AI"],
            "fallback_headline": "WATCH THIS", "youtube_category_id": "28",
        },
    },
    {
        "slug": "news-commentary",
        "name": "News, Finance & Commentary",
        "category": "news_commentary",
        "description": "Breaking reactions, market breakdowns, and commentary segments framed with bold neon captions and high-retention hooks.",
        "language": "en",
        "keywords_json": [
            "breaking", "just happened", "market", "crash", "announcement", "confirmed",
            "report", "shocking", "billions", "law", "regulation", "update",
        ],
        "weights_json": {"loudness": 0.25, "jump": 0.20, "heatmap": 0.25, "keywords": 0.30},
        "clip_settings_json": {
            "min_seconds": 20, "target_seconds": 40, "max_seconds": 60, "max_per_source": 8,
            "min_score": 0.20, "aspect_ratio": "9:16", "layout_mode": "talking_head",
            "caption_style": "neon_pop", "captions": True, "analysis_mode": "hybrid",
        },
        "seo_prompt_template": "Write urgent, accurate news/commentary metadata with strong searchable keywords and zero fabricated claims.",
        "hype_prompt_template": "Rate commentary clips 0-10 for timeliness, clarity of thesis, and audience engagement.",
        "judge_prompt_template": "Check factual framing, standalone clarity, and compliance with platform advertiser-friendly guidelines.",
        "thumbnail_prompt_template": (
            "ROLE: NEWS & COMMENTARY THUMBNAIL DIRECTOR\n"
            "Create a high-urgency editorial thumbnail with expressive subject framing, crisp contrast, and a 2-3 word hook.\n"
            "{format_spec}"
        ),
        "brand_kit_json": {
            "primary_color": "#F59E0B", "accent_color": "#EF4444", "font_family": "DejaVu Sans",
            "base_tags": ["news", "commentary", "finance", "analysis", "shorts"],
            "base_hashtags": ["#News", "#Analysis", "#Shorts"],
            "fallback_headline": "BIG UPDATE", "youtube_category_id": "25",
        },
    },
    {
        "slug": "sports-fitness",
        "name": "Sports, IRL & Fitness",
        "category": "sports_fitness",
        "description": "High-action sports plays, PR lifts, IRL vlogs, and crowd reactions with dynamic full-bleed vertical framing.",
        "language": "en",
        "keywords_json": [
            "goal", "score", "unbelievable", "pr", "win", "championship", "crowd",
            "comeback", "fast", "knockout", "buzzer", "insane",
        ],
        "weights_json": {"loudness": 0.40, "jump": 0.30, "heatmap": 0.20, "keywords": 0.10},
        "clip_settings_json": {
            "min_seconds": 12, "target_seconds": 25, "max_seconds": 45, "max_per_source": 10,
            "min_score": 0.22, "aspect_ratio": "9:16", "layout_mode": "blur_fill",
            "caption_style": "karaoke_glow", "captions": True, "analysis_mode": "signal",
        },
        "seo_prompt_template": "Write high-energy sports/IRL short-form metadata focusing on the athletic moment or crowd reaction.",
        "hype_prompt_template": "Rate sports/IRL moments 0-10 for athletic peak, crowd energy, and visual spectacle.",
        "judge_prompt_template": "Verify strong visual energy and clean pacing suitable for Reels, TikTok, and Shorts.",
        "thumbnail_prompt_template": (
            "ROLE: SPORTS ACTION THUMBNAIL DIRECTOR\n"
            "Freeze the peak athletic motion with dramatic lighting, motion depth, and minimal bold typography.\n"
            "{format_spec}"
        ),
        "brand_kit_json": {
            "primary_color": "#EF4444", "accent_color": "#FBBF24", "font_family": "DejaVu Sans",
            "base_tags": ["sports", "highlights", "fitness", "viral", "shorts"],
            "base_hashtags": ["#Sports", "#Highlights", "#Viral"],
            "fallback_headline": "CLUTCH", "youtube_category_id": "17",
        },
    },
    {
        "slug": "ecommerce-ugc",
        "name": "E-Commerce & UGC Ads",
        "category": "ecommerce",
        "description": "Convert long product reviews, unboxings, and creator UGC into high-converting vertical ad hooks and social proof clips.",
        "language": "en",
        "keywords_json": [
            "honest review", "worth it", "favorite", "before and after", "problem",
            "game changer", "quality", "price", "unboxing", "recommend", "obsessed",
        ],
        "weights_json": {"loudness": 0.15, "jump": 0.15, "heatmap": 0.25, "keywords": 0.45},
        "clip_settings_json": {
            "min_seconds": 15, "target_seconds": 30, "max_seconds": 45, "max_per_source": 8,
            "min_score": 0.18, "aspect_ratio": "4:5", "layout_mode": "talking_head",
            "caption_style": "bold_yellow", "captions": True, "analysis_mode": "semantic",
        },
        "seo_prompt_template": "Write high-converting UGC product social copy emphasizing authentic benefit, hook, and CTA.",
        "hype_prompt_template": "Rate UGC segments 0-10 for product clarity, emotional authenticity, and ad-hook strength.",
        "judge_prompt_template": "Confirm the clip highlights a genuine product benefit or transformation clearly in the first 3 seconds.",
        "thumbnail_prompt_template": (
            "ROLE: E-COMMERCE CREATIVE DIRECTOR\n"
            "Design a crisp, aspirational product-focused thumbnail showing the item in action with clean, trustworthy headline text.\n"
            "{format_spec}"
        ),
        "brand_kit_json": {
            "primary_color": "#EC4899", "accent_color": "#FFFFFF", "font_family": "DejaVu Sans",
            "base_tags": ["review", "unboxing", "must have", "ugc", "product"],
            "base_hashtags": ["#Review", "#MustHave", "#UGC"],
            "fallback_headline": "WORTH IT?", "youtube_category_id": "26",
        },
    },
]


def seed_system_profiles(db: Session) -> None:
    """Insert or keep built-in system Content Profiles idempotently."""
    existing = {
        p.slug: p
        for p in db.query(ContentProfile).filter(ContentProfile.is_system.is_(True)).all()
    }
    changed = False
    for spec in SYSTEM_PROFILES:
        if spec["slug"] in existing:
            continue
        db.add(ContentProfile(workspace_id=None, is_system=True, **spec))
        changed = True
    if changed:
        db.commit()


def profile_to_cfg(profile: ContentProfile) -> dict:
    """Convert a ContentProfile ORM row into the runtime config dict expected by pipeline modules."""
    cs = dict(profile.clip_settings_json or {})
    bk = dict(profile.brand_kit_json or {})
    w = dict(profile.weights_json or {})
    return {
        "profile_id": profile.id,
        "profile_name": profile.name,
        "category": profile.category,
        "language": profile.language or "en",
        "clip": {
            "min_seconds": int(cs.get("min_seconds", 15)),
            "target_seconds": int(cs.get("target_seconds", 30)),
            "max_seconds": int(cs.get("max_seconds", 55)),
            "max_per_source": int(cs.get("max_per_source", 8)),
            "min_score": float(cs.get("min_score", 0.2)),
            "captions": bool(cs.get("captions", True)),
            "aspect_ratio": cs.get("aspect_ratio", "9:16"),
            "layout_mode": cs.get("layout_mode", "blur_fill"),
            "caption_style": cs.get("caption_style", "bold_yellow"),
            "analysis_mode": cs.get("analysis_mode", "hybrid"),
            "remove_silences": bool(cs.get("remove_silences", False)),
            "profanity_filter": bool(cs.get("profanity_filter", False)),
        },
        "asr": {"model": cs.get("asr_model", "base")},
        "weights": {
            "loudness": float(w.get("loudness", 0.30)),
            "jump": float(w.get("jump", 0.25)),
            "heatmap": float(w.get("heatmap", 0.25)),
            "keywords": float(w.get("keywords", 0.20)),
        },
        "keywords": list(profile.keywords_json or []),
        "seo": {
            "provider": "auto",
            "model": "claude-haiku-4-5",
            "base_tags": list(bk.get("base_tags", [])),
            "base_hashtags": list(bk.get("base_hashtags", ["#Shorts"])),
            "credit_source": True,
            "prompt_template": profile.seo_prompt_template or "",
            "brand_voice": bk.get("brand_voice", ""),
            "fallback_headline": bk.get("fallback_headline", profile.name.upper()[:18]),
        },
        "youtube": {
            "privacy": "private",
            "category_id": str(bk.get("youtube_category_id", "22")),
            "made_for_kids": False,
        },
        "thumbnail": {
            "enabled": True,
            "provider": "auto",
            "model": "gemini-2.5-flash-image",
            "corner_crop": 0.92,
            "prompt_template": profile.thumbnail_prompt_template or "",
            "fallback_headline": bk.get("fallback_headline", profile.name.upper()[:18]),
        },
        "ai": {
            "backend": "aistudio",
            "gemini_text_model": "gemini-2.5-flash",
            "judge_prompt_template": profile.judge_prompt_template or "",
        },
        "agent": {
            "model": "gemini-2.5-flash",
            "min_hype": 7,
            "only_starred": False,
            "max_candidates": 6,
            "caption_chars": 240,
            "prompt_template": profile.hype_prompt_template or "",
        },
        "brand_kit": bk,
    }
