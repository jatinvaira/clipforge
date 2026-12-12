# ClipForge Studio: Multi-Tenant AI Video & Clipping SaaS

**Turn any raw video, livestream, podcast, lecture, or product demo into multi-format clips with smart layouts, word-synced captions, AI thumbnails, team approvals, and scheduled publishing across YouTube, TikTok, Instagram Reels, LinkedIn, and X.**

ClipForge started as a single-user local GTA 6 clipper and has evolved into **ClipForge Studio** — a hostable, multi-tenant, multi-use-case SaaS platform built on **FastAPI**, **PostgreSQL / SQLAlchemy + Alembic**, **Celery + Redis**, **S3 / Cloudflare R2 / MinIO**, **FFmpeg**, **faster-whisper**, **Google Gemini / Claude**, and a **Next.js 15 + GSAP + Lenis** web studio.

---

## Key Capabilities

### Universal Multi-Use-Case Engine (7 Starter Content Profiles + Custom)
* **Starter Content Profiles:** *Gaming & Esports*, *Podcasts & Interviews*, *Education & Tutorials*, *SaaS, Tech & Product Demos*, *News, Finance & Commentary*, *Sports, IRL & Fitness*, and *E-Commerce & UGC Ads*.
* **Hybrid AI Moment Detection:** Combines acoustic loudness & energy jumps, YouTube heatmaps, profile keywords, multi-language Whisper transcription (`en`, `es`, `fr`, `de`, `hi`, `ja`, `auto`), and **LLM semantic topic windowing** with optional natural-language clip prompts (*"Find every moment discussing pricing"*).
* **6 Smart Studio Layouts & 4 Aspect Ratios:**
  * Layouts: `gaming_facecam`, `talking_head`, `podcast_split` (2-speaker vertical split), `screen_pip`, `blur_fill`, and `landscape`.
  * Aspect ratios: `9:16`, `1:1`, `4:5`, and `16:9`.
* **5 Animated Caption Presets & Studio Re-Render:** `bold_yellow`, `neon_pop`, `minimal_clean`, `podcast_box`, and `karaoke_glow`. Trim start/end timestamps, edit transcript text, switch layouts/aspect ratios, and re-render on demand. Export **MP4**, **Clean MP4** (no burned captions), **SRT**, and **VTT**.
* **AI Metadata, A/B Hooks & Thumbnails:** Generates SEO titles/descriptions/tags, brand-safety & relevance verdicts, 3 A/B title/hook angles, and two-step Gemini Art-Director thumbnails (with automatic template/frame fallbacks when no AI key is configured).

### Multi-Tenant SaaS & Collaboration
* **Workspaces & RBAC:** Multi-user workspaces with `owner`, `admin`, `editor`, `reviewer`, and `viewer` roles, shareable workspace invite links (`/invite/[token]`), and audit logs.
* **Guest Client Review Portal (`/review/[token]`):** Zero-login shareable review pages where external clients can watch clips, leave timestamped comments, and approve cuts in one click.
* **Multi-Platform OAuth & Content Calendar:** Web OAuth 2.0 flows (with Fernet-encrypted credentials and sandbox testing adapters) for YouTube Shorts, TikTok, Instagram Reels, LinkedIn, and X, plus scheduled calendar publishing.
* **Billing, Quotas & Automation:** Plan tiers (`free`, `creator`, `pro`, `agency`), AI credit & render-minute metering, Stripe Checkout + webhook integration, encrypted BYOK AI secrets, `cf_live_*` REST API keys, and HMAC-signed outbound webhooks.
* **Hardened Security:** SSRF-validated external URLs (blocking private/loopback/metadata IPs), ASS subtitle filter sanitization, and HMAC-signed media URLs with HTTP `Range` streaming.

### Modern Web Experience (`frontend/`)
* **GSAP + Lenis Marketing Landing Page (`/`):** Scroll-triggered pipeline walkthrough, interactive 5-niche Hero Studio Morph Preview, ROI output calculator, pricing toggle, and FAQ.
* **Studio App (`/app/*`):** Clips Studio & Interactive Editor, Direct Upload + URL + Live Stream Ingest (with real-time SSE job progress), Content Profile Studio, Publish Calendar, Analytics, and Team/Integrations/API/Billing settings.

---

## Project Architecture

```text
clipforge/
  server.py              FastAPI SaaS API & CORS/lifespan setup
  analyze.py             Signal scoring, multi-language Whisper ASR, semantic clipping, SRT/VTT
  layout.py              Face-cam, talking-head & dual-speaker podcast region detection
  render.py              FFmpeg 6-layout / 4-aspect renderer & 5 ASS caption styles
  ai.py, agent.py        Multi-provider AI client, A/B hooks, hype scorer, safety judge
  seo.py, thumbnails.py  Profile-driven SEO metadata & two-step Art-Director thumbnails
  saas/
    settings.py          Environment-driven SaaS configuration
    db.py, models.py     SQLAlchemy 2.0 multi-tenant ORM schema + Alembic migrations
    auth.py, crypto.py   Scrypt passwords, JWT, RBAC, Fernet encryption, signed media URLs
    ssrf.py, storage.py  SSRF/ASS guards & pluggable Local / S3-R2-MinIO object storage
    presets.py           7 seeded universal Content Profiles
    billing.py           Plan limits, metered usage ledger, Stripe integration
    publishers.py        Web OAuth & publishing adapters (YouTube, TikTok, IG, LinkedIn, X)
    webhooks.py, events.py  Signed outbound webhooks & workspace SSE event bus
    worker.py            Celery + Redis distributed tasks (with local thread-pool fallback)
    routes/              REST v1 routers (auth, workspaces, profiles, sources_jobs, clips, social)
frontend/                Next.js 15 + React 19 + TypeScript + Tailwind + GSAP + Lenis
alembic/                 PostgreSQL / SQLite database migrations
tests/                   22 automated pytest tests (auth, RBAC, SSRF, ffmpeg E2E, billing)
docker-compose.yml       Full production stack (Postgres, Redis, MinIO, API, Worker, Web)
```

---

## Quick Start (Local Development)

### Prerequisites
* Python `3.10+` (`3.12` recommended), `uv` or `venv`
* Node.js `20+` & `npm`
* `ffmpeg` & `ffprobe` (with `libass` / `libx264`)

### 1. Backend API
```bash
cp .env.example .env
python3 -m venv .venv && source .venv/bin/activate   # or use uv
pip install -r requirements.txt
alembic upgrade head
uvicorn clipforge.server:app --host 127.0.0.1 --port 8800 --reload
```

### 2. Frontend (Landing Page + Studio UI)
```bash
cd frontend
npm install
npm run dev
```
Open <http://localhost:3000>. The landing page runs at `/`, and the workspace studio runs at `/app`.

---

## Production Hosting (Docker Compose)

See [DEPLOYMENT.md](DEPLOYMENT.md) and [.env.example](.env.example) for full hosting configuration:

```bash
cp .env.example .env
# Edit .env with strong CLIPFORGE_JWT_SECRET, POSTGRES_PASSWORD, OAuth & Stripe keys
docker compose up --build -d
```

This starts `postgres`, `redis`, `minio` (or swap to AWS S3 / Cloudflare R2), `api` (FastAPI + Alembic migrations), `worker` (Celery), and `web` (Next.js standalone).

---

## Testing & Verification

```bash
# Backend compile + full test suite (auth/RBAC, SSRF, signed media, ffmpeg layouts, E2E, billing)
python -m compileall -q clipforge
pytest -v tests/

# Frontend typecheck & production build
cd frontend && npx tsc --noEmit && npm run build
```

---

## Keeping Secrets Safe & Compliance
* `secrets/` (except `README.md` and `keys.env.example`), `.env`, `*.env`, `data/`, and `clips/` are git-ignored.
* Never deploy with default `CLIPFORGE_JWT_SECRET`; configure production HTTPS, verified OAuth apps (Google/YouTube API Services audit, TikTok, Meta), and Stripe webhook signing before onboarding external users.
* See [SECURITY.md](SECURITY.md) and [NOTICE.md](NOTICE.md) for security policy and third-party notices.

## Licence
Released under the [MIT licence](LICENSE).
