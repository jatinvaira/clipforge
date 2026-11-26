"""Workspace-scoped real-time SSE event bus (Redis pub/sub in production, asyncio locally)."""
from __future__ import annotations

import asyncio
import json
import threading
from collections import defaultdict
from collections.abc import AsyncIterator
from typing import Any

from .settings import settings

_lock = threading.Lock()
_subscribers: dict[str, set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]]] = defaultdict(set)


def publish_event(workspace_id: str, event_type: str, data: dict[str, Any]) -> None:
    """Broadcast a JSON event to all active workspace listeners (safe from sync worker threads)."""
    payload = json.dumps({"type": event_type, "workspace_id": workspace_id, "data": data})
    if settings.redis_url and settings.worker_mode == "celery":
        try:
            import redis

            r = redis.Redis.from_url(settings.redis_url)
            r.publish(f"clipforge:ws:{workspace_id}", payload)
        except Exception:
            pass

    with _lock:
        targets = list(_subscribers.get(workspace_id, ()))
    for loop, q in targets:
        try:
            loop.call_soon_threadsafe(q.put_nowait, payload)
        except Exception:
            pass


async def subscribe_workspace(workspace_id: str) -> AsyncIterator[str]:
    """Yield SSE-formatted lines for one workspace."""
    loop = asyncio.get_running_loop()
    q: asyncio.Queue[str] = asyncio.Queue(maxsize=200)
    entry = (loop, q)
    with _lock:
        _subscribers[workspace_id].add(entry)
    try:
        yield f"event: connected\ndata: {json.dumps({'workspace_id': workspace_id})}\n\n"
        while True:
            try:
                msg = await asyncio.wait_for(q.get(), timeout=20.0)
                yield f"data: {msg}\n\n"
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"
    finally:
        with _lock:
            _subscribers[workspace_id].discard(entry)
