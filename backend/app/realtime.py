"""Socket.IO server setup and thread-safe event emission helpers.

Authentication and team-based room enforcement are added in Phase 2.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import socketio

from app.core.config import settings

log = logging.getLogger("opsdesk.realtime")


def _parse_cors_origins(raw: str) -> list[str]:
    return [origin.strip().rstrip("/") for origin in raw.split(",") if origin.strip()]


cors_origins = _parse_cors_origins(settings.cors_origins)

sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins=cors_origins or "*",
    logger=False,
    engineio_logger=False,
)

_event_loop: asyncio.AbstractEventLoop | None = None


def set_event_loop(loop: asyncio.AbstractEventLoop | None) -> None:
    """Record the main ASGI event loop so sync routes can schedule emits."""
    global _event_loop
    _event_loop = loop


def emit_event(event: str, data: dict[str, Any], room: str) -> None:
    """Schedule a Socket.IO emit from synchronous FastAPI route handlers.

    Safe no-op when no event loop is running (e.g. unit tests calling REST routes).
    """
    if _event_loop is None or _event_loop.is_closed():
        return
    try:
        asyncio.run_coroutine_threadsafe(
            sio.emit(event, data, room=room),
            _event_loop,
        )
    except RuntimeError as exc:
        log.warning("failed to schedule realtime event %s: %s", event, exc)


@sio.event
async def connect(sid: str, environ: dict[str, Any], auth: dict[str, Any] | None = None):
    log.debug("socket connected: %s", sid)


@sio.event
async def disconnect(sid: str):
    log.debug("socket disconnected: %s", sid)
