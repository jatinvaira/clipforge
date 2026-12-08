"""Shared pytest fixtures: isolated SQLite DB, temp storage, TestClient, and synthetic ffmpeg sample media."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def app_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CLIPFORGE_DISABLE_SCHEDULER", "true")
    monkeypatch.setenv("CLIPFORGE_JWT_SECRET", "test-secret-key-for-pytest-suite-only-32bytes")
    for env_k in ("GEMINI_API_KEY", "AISTUDIOKEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(env_k, "")

    db_file = tmp_path / "test_saas.db"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)

    from clipforge.saas import db, settings as settings_mod, storage as storage_mod

    settings_mod.settings.database_url = f"sqlite:///{db_file}"
    settings_mod.settings.storage_backend = "local"
    settings_mod.settings.storage_local_root = storage_dir
    settings_mod.settings.allow_private_urls = False
    settings_mod.settings.jwt_secret = "test-secret-key-for-pytest-suite-only-32bytes"

    local_store = storage_mod.LocalStorage(storage_dir)
    monkeypatch.setattr(storage_mod, "storage", local_store)

    from clipforge.saas import worker as worker_mod
    from clipforge.saas.routes import clips as clips_route, sources_jobs as sj_route

    monkeypatch.setattr(worker_mod, "storage", local_store)
    monkeypatch.setattr(clips_route, "storage", local_store)
    monkeypatch.setattr(sj_route, "storage", local_store)

    db.configure_database(f"sqlite:///{db_file}")
    db.init_db()

    from clipforge.server import app

    with TestClient(app) as client:
        yield client


def make_sample_mp4(dest: Path, duration: int = 18) -> Path:
    """Create a tiny synthetic 1280x720 MP4 with audio tone for real ffmpeg pipeline tests."""
    from clipforge.config import FFMPEG

    cmd = [
        FFMPEG,
        "-y",
        "-v",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc=duration={duration}:size=1280x720:rate=24",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency=440:duration={duration}",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-shortest",
        str(dest),
    ]
    subprocess.run(cmd, check=True)
    return dest


def signup_user(client: TestClient, email: str, name: str = "Tester", ws_name: str = "") -> dict:
    r = client.post(
        "/api/v1/auth/signup",
        json={"email": email, "password": "password123", "full_name": name, "workspace_name": ws_name},
    )
    assert r.status_code == 200, r.text
    return r.json()
