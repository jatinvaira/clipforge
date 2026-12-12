# ClipForge Studio: Multi-Tenant AI Video & Clipping SaaS

**Turn any raw video, livestream, podcast, lecture, or product demo into multi-format clips with smart layouts, word-synced captions, AI thumbnails, team approvals, and scheduled publishing across YouTube, TikTok, Instagram Reels, LinkedIn, and X.**

ClipForge started as a single-user local GTA 6 clipper and has evolved into **ClipForge Studio** — a hostable, multi-tenant, multi-use-case SaaS platform built on **FastAPI**, **PostgreSQL / SQLAlchemy + Alembic**, **Celery + Redis**, **S3 / Cloudflare R2 / MinIO**, **FFmpeg**, **faster-whisper**, **Google Gemini / Claude**, and a **Next.js 15 + GSAP + Lenis** web studio.

---

## Table of Contents
1. [System Architecture & Design](#system-architecture--design)
2. [Data Model & Multi-Tenancy](#data-model--multi-tenancy)
3. [Media & AI Processing Pipeline](#media--ai-processing-pipeline)
4. [REST API v1 & RBAC Matrix](#rest-api-v1--rbac-matrix)
5. [Security Architecture](#security-architecture)
6. [Frontend Architecture (`frontend/`)](#frontend-architecture-frontend)
7. [Project Layout](#project-layout)
8. [Quick Start (Local Development)](#quick-start-local-development)
9. [Production Hosting (Docker Compose)](#production-hosting-docker-compose)
10. [Testing & Verification](#testing--verification)
11. [Compliance, Secrets & Licence](#compliance-secrets--licence)

---

## System Architecture & Design

ClipForge Studio separates stateless HTTP serving, distributed media/AI compute, relational state, and object storage so each tier scales independently:

```mermaid
flowchart LR
    U["Creator / Team / Client Browser"] -->|"HTTPS · Next.js 15 + GSAP + Lenis"| WEB["Web Frontend (:3000)"]
    WEB -->|"/api/v1/* & SSE Events"| API["FastAPI API Server (:8800)"]
    EXT["Automation / Zapier / n8n"] -->|"X-API-Key"| API

    API -->|"SQLAlchemy 2.0"| DB[("PostgreSQL 16 / SQLite")]
    API -->|"Signed Uploads & Media"| OBJ[("S3 / Cloudflare R2 / MinIO")]
    API -->|"Enqueue Tasks & Pub/Sub"| REDIS[("Redis 7")]

    REDIS -->|"Celery / Local Pool"| WRK["Media & AI Workers"]
    WRK -->|"FFmpeg + OpenCV + faster-whisper"| OBJ
    WRK -->|"Gemini / Anthropic (BYOK or Credits)"| AI["LLM & Image Models"]
    WRK -->|"YouTube / TikTok / IG / LinkedIn / X"| SOC["Social Publishing APIs"]
    WRK -->|"HMAC-Signed Webhooks"| EXT
    WRK -->|"Job & Clip Updates"| REDIS
    API -->|"Stripe Checkout & Webhooks"| STRIPE["Stripe Billing"]
```

### Core Design Choices
* **Stateless Web & API Tier:** FastAPI ([server.py](file:///mnt/primary/projects/gta6clips/clipforge/server.py)) authenticates requests via JWT (`Bearer`), workspace API keys (`X-API-Key`), or query tokens (for SSE `EventSource`), enforces RBAC, and streams live updates without holding job state in memory.
* **Dual-Mode Worker Execution:** [worker.py](file:///mnt/primary/projects/gta6clips/clipforge/saas/worker.py) dispatches heavy ingestion, transcription, FFmpeg rendering, thumbnail generation, and social publishing to **Celery + Redis** when `CLIPFORGE_WORKER_MODE=celery`, or an in-process `ThreadPoolExecutor` locally for zero-dependency development and CI.
* **Pluggable Object Storage + Signed Streaming:** [storage.py](file:///mnt/primary/projects/gta6clips/clipforge/saas/storage.py) supports **S3 / Cloudflare R2 / MinIO** (`boto3` pre-signed URLs) and **Local Storage** served through `/api/v1/media/{key}` with HMAC-expiring signatures and HTTP `Range` byte streaming for browser video scrubbing.
* **Niche-Agnostic Content Profiles:** [presets.py](file:///mnt/primary/projects/gta6clips/clipforge/saas/presets.py) replaces single-game assumptions with workspace-customizable `ContentProfile` records covering keywords, signal weights, aspect ratio, layout mode, caption style, and AI prompt templates.

---

## Data Model & Multi-Tenancy

Every workspace-scoped table carries `workspace_id` and is guarded by `require_workspace_access(...)` in [auth.py](file:///mnt/primary/projects/gta6clips/clipforge/saas/auth.py). Schema migrations are managed by Alembic ([alembic/](file:///mnt/primary/projects/gta6clips/alembic)).

```mermaid
erDiagram
    User ||--o{ WorkspaceMember : "belongs to"
    Workspace ||--o{ WorkspaceMember : "has members"
    Workspace ||--o{ WorkspaceInvite : "invites"
    Workspace ||--o{ ContentProfile : "customizes"
    Workspace ||--o{ SocialAccount : "connects"
    Workspace ||--o{ ApiKey : "owns"
    Workspace ||--o{ Source : "ingests"
    Workspace ||--o{ Job : "runs"
    Workspace ||--o{ Clip : "stores"
    Workspace ||--o{ UsageEvent : "meters"
    Workspace ||--o{ WebhookEndpoint : "notifies"
    Workspace ||--o{ AuditLog : "audits"
    Source ||--o{ Job : "spawns"
    Source ||--o{ Clip : "produces"
    Clip ||--o{ ClipComment : "receives"
    Clip ||--o{ PublishRecord : "publishes via"
    SocialAccount ||--o{ PublishRecord : "targets"
```

### Billing Plans & Quota Enforcement
Defined in [billing.py](file:///mnt/primary/projects/gta6clips/clipforge/saas/billing.py):

| Plan | Monthly Price | AI Credits | Render Minutes | Storage | Team Seats | Live Streams | Social Channels |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Starter Free** (`free`) | \$0 | 100 | 30 min | 5 GB | 2 | 1 | 1 |
| **Creator** (`creator`) | \$29 | 1,500 | 300 min | 50 GB | 3 | 3 | 5 |
| **Pro Studio** (`pro`) | \$79 | 6,000 | 1,200 min | 250 GB | 10 | 10 | 15 |
| **Agency Scale** (`agency`) | \$199 | 20,000 | 4,000 min | 1 TB | 50 | 30 | 100 |

---

## Media & AI Processing Pipeline

```mermaid
flowchart TD
    IN["Direct Upload / SSRF-Checked URL / Live Stream"] --> PROBE["ffprobe Metadata & Duration Guard"]
    PROBE --> LAY["Layout Inference (OpenCV Haar / Dual-Speaker / Face Regions)"]
    LAY --> MODE{"Analysis Mode"}
    MODE -->|"signal"| SIG["Audio dB + Energy Jumps + Heatmap + Keywords"]
    MODE -->|"semantic"| SEM["Full Whisper ASR + LLM Topic Windowing / Custom Prompt"]
    MODE -->|"hybrid"| HYB["Signal Peaks + Semantic Prompt + Optional AI Hype Agent"]
    SIG & SEM & HYB --> REND["FFmpeg Multi-Layout & ASS Word-Synced Render"]
    REND --> EXP["Outputs: clip.mp4 + clean.mp4 + preview.jpg + .srt / .vtt"]
    EXP --> GEN["On-Demand AI Studio: SEO + Safety Judge + 3 A/B Hooks + Art-Director Thumbnail"]
    GEN --> PUB["Review / Guest Approval -> Immediate or Scheduled Multi-Platform Publish"]
```

### Starter Content Profiles (7 System Presets + Custom)
* **Gaming & Esports** (`gaming-highlights`): `9:16`, `gaming_facecam`, `bold_yellow`, `hybrid`
* **Podcasts & Interviews** (`podcast-interviews`): `9:16`, `podcast_split`, `podcast_box`, `semantic`
* **Education & Tutorials** (`education-courses`): `9:16`, `screen_pip`, `minimal_clean`, `semantic`
* **SaaS, Tech & Product Demos** (`tech-saas-demos`): `16:9`, `landscape`, `minimal_clean`, `semantic`
* **News, Finance & Commentary** (`news-commentary`): `9:16`, `talking_head`, `neon_pop`, `hybrid`
* **Sports, IRL & Fitness** (`sports-fitness`): `9:16`, `blur_fill`, `karaoke_glow`, `signal`
* **E-Commerce & UGC Ads** (`ecommerce-ugc`): `4:5`, `talking_head`, `bold_yellow`, `semantic`

### Supported Studio Formats & Styles
* **Aspect Ratios:** `9:16` (`1080x1920`), `1:1` (`1080x1080`), `4:5` (`1080x1350`), `16:9` (`1920x1080`)
* **Layout Modes:** `gaming_facecam`, `talking_head`, `podcast_split`, `screen_pip`, `blur_fill`, `landscape`
* **Caption Presets:** `bold_yellow`, `neon_pop`, `minimal_clean`, `podcast_box`, `karaoke_glow`
* **Interactive Studio Re-Render:** Trim `start_sec` / `end_sec`, edit transcript text, switch layout/aspect/captions, and export **MP4**, **Clean MP4** (no burned captions), **SRT**, and **VTT**.

---

## REST API v1 & RBAC Matrix

All SaaS endpoints live under `/api/v1` (interactive OpenAPI docs at `/docs`).

### Workspace Role Permissions
Hierarchy enforced by [auth.py](file:///mnt/primary/projects/gta6clips/clipforge/saas/auth.py): `viewer < reviewer < editor < admin < owner`.

| Role | View Clips, Analytics & Calendar | Star, Approve & Comment | Upload, Jobs, Profiles, Studio Re-Render & Publish | Members, Invites, OAuth, API Keys & Webhooks | Billing Checkout |
|---|:---:|:---:|:---:|:---:|:---:|
| **Viewer** | Yes | — | — | — | — |
| **Reviewer** | Yes | Yes | — | — | — |
| **Editor** | Yes | Yes | Yes | — | — |
| **Admin** | Yes | Yes | Yes | Yes | — |
| **Owner** | Yes | Yes | Yes | Yes | Yes |

### Endpoint Groups
* **Auth (`/api/v1/auth/*`):** `POST /signup`, `POST /login`, `GET /me`.
* **Workspaces, Team & Billing (`/api/v1/workspaces/*`):** Workspace creation, members & invites (`POST /invites/{invite_token}/accept`), API keys & BYOK secrets, webhooks, analytics, audit logs, `GET /billing/plans`, `POST /billing/checkout`, `POST /billing/stripe-webhook`.
* **Content Profiles (`/api/v1/profiles/presets`, `/api/v1/workspaces/{ws_id}/profiles/*`):** Browse system presets, clone to workspace, CRUD custom profiles.
* **Sources, Jobs & SSE (`/api/v1/workspaces/{ws_id}/uploads`, `/sources/*`, `/jobs/*`, `/events`):** Multipart file upload, SSRF-checked VOD URL jobs, livestream watchlist, job cancellation, and SSE stream.
* **Clips Studio & Guest Review (`/api/v1/workspaces/{ws_id}/clips/*`, `/review/{share_token}/*`, `/media/{key}`):** Filter/search clips, edit metadata, `POST /rerender`, `POST /generate`, `POST /hooks`, `POST /thumbnail`, comments, shareable guest links, SRT/VTT/Clean exports, signed Range media streaming.
* **Social & Calendar (`/api/v1/workspaces/{ws_id}/social/*`, `/calendar`):** Platform OAuth start/callback + sandbox connect (`youtube`, `tiktok`, `instagram`, `linkedin`, `x`), immediate & scheduled clip publishing, and calendar listing.

---

## Security Architecture

* **Authentication & Passwords:** Scrypt (`N=16384, r=8, p=1`) with random 16-byte salts and constant-time digest verification; HS256 JWTs and SHA-256 hashed workspace API keys (`cf_live_...`).
* **Encrypted Credentials:** OAuth tokens and workspace BYOK AI keys are encrypted at rest with Fernet (`CLIPFORGE_ENCRYPTION_KEY`) and never returned in API listings.
* **SSRF & Filter-Injection Guards:** [ssrf.py](file:///mnt/primary/projects/gta6clips/clipforge/saas/ssrf.py) rejects non-HTTP(S) schemes, internal/`.local`/`.internal` hostnames, private/loopback/link-local/metadata IPs (`169.254.169.254`, `127.0.0.1`, `10.0.0.0/8`), and strips ASS subtitle control characters (`{`, `}`, `\`, newlines).
* **Signed Media & Webhooks:** Local media URLs use expiring HMAC-SHA256 tokens; outbound webhooks include `X-ClipForge-Signature: sha256=...`.

---

## Frontend Architecture (`frontend/`)

Built with **Next.js 15 (App Router, standalone output)**, **React 19**, **TypeScript**, **Tailwind CSS v4**, **GSAP + ScrollTrigger**, and **Lenis**:

* **Marketing Landing Page (`/` — [LandingExperience.tsx](file:///mnt/primary/projects/gta6clips/frontend/src/components/LandingExperience.tsx)):** Lenis smooth scrolling synced to `gsap.ticker` and `ScrollTrigger`, staggered hero entrance, interactive 5-niche Hero Studio Morph Preview, scroll-scrubbed 5-stage pipeline timeline, Content Profile showcase, interactive Weekly ROI Calculator, Monthly/Annual pricing toggle, and FAQ accordion.
* **Auth & Onboarding (`/login`, `/signup`, `/invite/[token]`):** Account creation, `?preset=` niche handoff into studio ingest, and one-click workspace invite acceptance.
* **Studio Workspace (`/app/*` — [AppShell.tsx](file:///mnt/primary/projects/gta6clips/frontend/src/components/AppShell.tsx)):**
  * `/app`: Clips Studio grid + modal editor (HTML5 player, Shorts/Reels UI safe-zone toggle, trim controls, layout/aspect/caption switcher, transcript editor, re-render, A/B hooks, thumbnail brief, SRT/VTT Blob download, team comments, publish/schedule).
  * `/app/sources`: Drag-and-drop upload with XHR progress bar, VOD URL + custom prompt import, livestream watchlist, and live SSE job queue.
  * `/app/profiles`, `/app/calendar`, `/app/analytics`, `/app/settings`: Profile & prompt editor, multi-platform publish calendar, usage/funnel analytics, RBAC team invites, social OAuth/sandbox connect, API keys/BYOK, webhooks, and billing.
* **Client Review Portal (`/review/[token]`):** Unauthenticated guest review page for watching clips, posting timestamped notes, and approving cuts.

---

## Project Layout

```text
clipforge/
  server.py                  FastAPI app, CORS, lifespan DB init & scheduler startup
  analyze.py                 Signal scoring, multi-language Whisper ASR, semantic clipping, SRT/VTT
  layout.py                  Face-cam, talking-head & dual-speaker podcast region detection
  render.py                  FFmpeg 6-layout / 4-aspect renderer & 5 ASS caption styles
  ai.py, agent.py            Multi-provider AI client, A/B hooks, hype scorer, safety judge
  seo.py, thumbnails.py      Profile-driven SEO metadata & two-step Art-Director thumbnails
  saas/
    settings.py              Environment-driven SaaS settings
    db.py, models.py         SQLAlchemy 2.0 ORM models & database session helpers
    auth.py, crypto.py       Scrypt passwords, JWT, RBAC, Fernet encryption, signed media tokens
    ssrf.py, storage.py      SSRF/ASS guards & pluggable Local / S3-R2-MinIO storage
    presets.py               7 seeded universal Content Profiles
    billing.py               Plan limits, usage metering, Stripe integration
    publishers.py            Web OAuth & publishing adapters (YouTube, TikTok, IG, LinkedIn, X)
    webhooks.py, events.py   Signed outbound webhooks & workspace SSE event bus
    worker.py                Celery + Redis distributed tasks (with local thread-pool fallback)
    routes/                  REST v1 routers (auth, workspaces, profiles, sources_jobs, clips, social)
frontend/                    Next.js 15 + React 19 + TypeScript + Tailwind + GSAP + Lenis
alembic/                     PostgreSQL / SQLite database migrations
tests/                       22 automated pytest tests (auth, RBAC, SSRF, ffmpeg E2E, billing)
Dockerfile, Dockerfile.worker, frontend/Dockerfile, docker-compose.yml
DEPLOYMENT.md, SECURITY.md, NOTICE.md, .env.example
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
*(Or run `./run.sh` to bootstrap `.venv` and start Uvicorn on `127.0.0.1:8800`.)*

### 2. Frontend (Landing Page + Studio UI)
```bash
cd frontend
npm install
npm run dev
```
Open <http://localhost:3000>. Next.js proxies `/api/*` requests to `http://127.0.0.1:8800`.

---

## Production Hosting (Docker Compose)

See [DEPLOYMENT.md](DEPLOYMENT.md) and [.env.example](.env.example) for full hosting configuration:

```bash
cp .env.example .env
# Set strong CLIPFORGE_JWT_SECRET, POSTGRES_PASSWORD, APP_BASE_URL, OAuth & Stripe keys
docker compose up --build -d
```

This boots `postgres`, `redis`, `minio` (or point to AWS S3 / Cloudflare R2), `api` (FastAPI + `alembic upgrade head`), `worker` (Celery), and `web` (Next.js standalone server).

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

## Compliance, Secrets & Licence
* `secrets/` (except `README.md` and `keys.env.example`), `.env`, `*.env`, `data/`, and `clips/` are git-ignored.
* Before onboarding public users, replace dev secrets, enforce HTTPS/CORS, complete Google OAuth Verification + YouTube API Services Compliance Audit (plus TikTok / Meta app reviews), and verify Stripe webhook signing.
* See [SECURITY.md](SECURITY.md) and [NOTICE.md](NOTICE.md) for security policy and third-party notices.
* Released under the [MIT licence](LICENSE).
