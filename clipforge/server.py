"""ClipForge Studio SaaS API server."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .saas.db import init_db
from .saas.routes import auth, clips, profiles, social, sources_jobs, workspaces
from .saas.settings import settings
from .saas.worker import start_scheduler_thread

WEB = Path(__file__).parent / "web"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    if os.environ.get("CLIPFORGE_DISABLE_SCHEDULER", "").lower() != "true":
        start_scheduler_thread()
    yield


app = FastAPI(title="ClipForge Studio SaaS", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(workspaces.router)
app.include_router(profiles.router)
app.include_router(sources_jobs.router)
app.include_router(clips.router)
app.include_router(social.router)


@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "service": "clipforge-saas",
        "storage_backend": settings.storage_backend,
        "worker_mode": settings.worker_mode,
    }


@app.get("/")
def root():
    idx = WEB / "index.html"
    if idx.exists():
        return FileResponse(idx)
    return JSONResponse({"service": "ClipForge Studio API", "docs": "/docs", "health": "/api/v1/health"})
