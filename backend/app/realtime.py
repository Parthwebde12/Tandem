"""Socket.IO server setup, JWT authentication, and team-based room enforcement."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import socketio
from sqlalchemy import select

from app.core.config import settings
from app.core.security import decode_access_token
from app.db import SessionLocal
from app.models import Membership, User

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


def team_room(team_id: UUID | str) -> str:
    """Return the canonical Socket.IO room name for a team."""
    return f"team:{team_id}"


def _extract_token(environ: dict[str, Any], auth: dict[str, Any] | None) -> str | None:
    raw: str | None = None
    if isinstance(auth, dict) and isinstance(auth.get("token"), str):
        raw = auth["token"].strip()
    if not raw:
        header = environ.get("HTTP_AUTHORIZATION")
        if isinstance(header, str):
            raw = header.strip()
    if not raw:
        return None
    if raw.lower().startswith("bearer "):
        raw = raw[7:].strip()
    return raw or None


def _authenticate_and_get_teams(token: str) -> tuple[UUID, list[UUID]] | None:
    """Validate JWT, verify active user, and load their team memberships."""
    user_id = decode_access_token(token)
    if user_id is None:
        return None
    with SessionLocal() as db:
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            return None
        team_ids = list(
            db.scalars(
                select(Membership.team_id).where(Membership.user_id == user.id)
            )
        )
        return user.id, team_ids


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


def emit_work_item_event(
    event_type: str,
    *,
    team_id: UUID | str,
    item_id: UUID | str,
    version: int,
    actor_id: UUID | str,
    payload: dict[str, Any] | None = None,
) -> None:
    """Emit a versioned task/approval event to the item's team room."""
    envelope: dict[str, Any] = {
        "event_id": str(uuid4()),
        "event_type": event_type,
        "team_id": str(team_id),
        "item_id": str(item_id),
        "version": version,
        "actor_id": str(actor_id),
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload or {},
    }
    emit_event(event_type, envelope, room=team_room(team_id))


@sio.event
async def connect(sid: str, environ: dict[str, Any], auth: dict[str, Any] | None = None):
    token = _extract_token(environ, auth)
    if not token:
        log.debug("socket rejected (missing token): %s", sid)
        return False

    result = _authenticate_and_get_teams(token)
    if result is None:
        log.debug("socket rejected (invalid token or inactive user): %s", sid)
        return False

    user_id, team_ids = result
    for team_id in team_ids:
        await sio.enter_room(sid, team_room(team_id))

    await sio.save_session(
        sid,
        {"user_id": str(user_id), "team_ids": [str(tid) for tid in team_ids]},
    )
    log.debug("socket connected: sid=%s user_id=%s teams=%d", sid, user_id, len(team_ids))
    return True


@sio.event
async def disconnect(sid: str):
    try:
        session = await sio.get_session(sid)
        user_id = session.get("user_id") if isinstance(session, dict) else None
    except KeyError:
        user_id = None
    log.debug("socket disconnected: sid=%s user_id=%s", sid, user_id)
