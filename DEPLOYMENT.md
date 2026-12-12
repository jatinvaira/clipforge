# Deploying ClipForge Studio SaaS

## 1. Local Full-Stack Development (No Docker Required)

Backend API (port `8800`):
```bash
cp .env.example .env
.venv/bin/alembic upgrade head
.venv/bin/uvicorn clipforge.server:app --host 127.0.0.1 --port 8800 --reload
```

Frontend (port `3000`):
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

## 2. Production Hosting (Docker Compose: Postgres + Redis + MinIO/S3 + API + Celery Worker + Next.js)

1. Copy `.env.example` to `.env` and set strong `CLIPFORGE_JWT_SECRET`, `CLIPFORGE_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, and your `APP_BASE_URL` / `FRONTEND_URL`.
2. Configure `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` (Web Application OAuth with redirect URI `${APP_BASE_URL}/api/v1/social/oauth/youtube/callback`) and Stripe keys (`STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `STRIPE_PRICE_*`).
3. Boot the stack:
```bash
docker compose up --build -d
```
4. For external S3 / Cloudflare R2 instead of MinIO, set `S3_ENDPOINT_URL`, `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`.
5. Place TLS reverse proxy (Caddy / Nginx / Cloudflare) in front of ports `3000` (web) and `8800` (API, or route `/api/*` directly to `:8800`).
