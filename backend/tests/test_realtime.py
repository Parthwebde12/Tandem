import asyncio
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from app import realtime
from app.core.security import create_access_token
from app.db import SessionLocal
from app.main import app
from app.models import TeamRole, User, WorkItemState
from tests.helpers import make_item, make_team, make_user


def test_extract_token_sources():
    assert realtime._extract_token({}, {"token": "abc"}) == "abc"
    assert realtime._extract_token({}, {"token": "Bearer abc"}) == "abc"
    assert realtime._extract_token({"HTTP_AUTHORIZATION": "Bearer xyz"}, None) == "xyz"
    assert realtime._extract_token({}, None) is None
    assert realtime._extract_token({}, {"token": "   "}) is None


def test_connect_rejects_missing_and_invalid_tokens():
    assert asyncio.run(realtime.connect("sid-1", {}, None)) is False
    assert asyncio.run(realtime.connect("sid-2", {}, {"token": "not-a-jwt"})) is False


def test_connect_rejects_inactive_user(db_clean):
    team_id = make_team("Ops")
    member = make_user(team_id, TeamRole.MEMBER, "Inactive Alice")
    with SessionLocal() as db:
        user = db.get(User, member["id"])
        user.is_active = False
        db.commit()

    token = create_access_token(member["id"])
    assert asyncio.run(realtime.connect("sid-3", {}, {"token": token})) is False


def test_connect_joins_only_member_team_rooms(db_clean, monkeypatch):
    team_a = make_team("Team A")
    team_b = make_team("Team B")
    member = make_user(team_a, TeamRole.MEMBER, "Alice")
    token = create_access_token(member["id"])

    enter_room = AsyncMock()
    save_session = AsyncMock()
    monkeypatch.setattr(realtime.sio, "enter_room", enter_room)
    monkeypatch.setattr(realtime.sio, "save_session", save_session)

    accepted = asyncio.run(realtime.connect("sid-4", {}, {"token": token}))
    assert accepted is True
    enter_room.assert_awaited_once_with("sid-4", f"team:{team_a}")
    assert f"team:{team_b}" not in str(enter_room.await_args_list)
    save_session.assert_awaited_once_with(
        "sid-4",
        {"user_id": str(member["id"]), "team_ids": [str(team_a)]},
    )


def test_task_and_approval_events_emitted_post_commit(db_clean, monkeypatch):
    emitted: list[tuple[str, dict, str]] = []

    def fake_emit(event: str, data: dict, room: str) -> None:
        emitted.append((event, data, room))

    monkeypatch.setattr(realtime, "emit_event", fake_emit)

    team_id = make_team("Ops")
    member = make_user(team_id, TeamRole.MEMBER, "Member One")
    manager = make_user(team_id, TeamRole.MANAGER, "Manager One")
    client = TestClient(app)

    # Create item with Idempotency-Key
    headers = {**member["headers"], "Idempotency-Key": "create-key-1"}
    resp = client.post(
        f"/teams/{team_id}/items",
        json={
            "title": "Approve deploy",
            "description": "Production rollout",
            "next_action": "Review checklist",
            "type": "task",
            "priority": "high",
            "requires_approval": True,
        },
        headers=headers,
    )
    assert resp.status_code == 201
    item = resp.json()
    assert len(emitted) == 1
    ev_name, ev_data, ev_room = emitted[0]
    assert ev_name == "task.created"
    assert ev_room == f"team:{team_id}"
    assert ev_data["event_id"]
    assert ev_data["item_id"] == item["id"]
    assert ev_data["team_id"] == str(team_id)

    # Idempotent replay must NOT emit a duplicate event
    replay = client.post(
        f"/teams/{team_id}/items",
        json={
            "title": "Approve deploy",
            "description": "Production rollout",
            "next_action": "Review checklist",
            "type": "task",
            "priority": "high",
            "requires_approval": True,
        },
        headers=headers,
    )
    assert replay.status_code == 201
    assert replay.headers.get("Idempotent-Replay") == "true"
    assert len(emitted) == 1

    # Claim
    resp = client.post(f"/items/{item['id']}/claim", headers=member["headers"])
    assert resp.status_code == 200
    item = resp.json()
    assert emitted[-1][0] == "task.assigned"

    # Submit for approval
    resp = client.post(
        f"/items/{item['id']}/transition",
        json={"version": item["version"], "to_state": WorkItemState.PENDING_APPROVAL.value},
        headers=member["headers"],
    )
    assert resp.status_code == 200
    item = resp.json()
    assert emitted[-1][0] == "approval.submitted"

    # Reject
    resp = client.post(
        f"/items/{item['id']}/transition",
        json={
            "version": item["version"],
            "to_state": WorkItemState.IN_PROGRESS.value,
            "comment": "Needs rollback plan",
        },
        headers=manager["headers"],
    )
    assert resp.status_code == 200
    item = resp.json()
    assert emitted[-1][0] == "approval.rejected"

    # Resubmit and Approve
    resp = client.post(
        f"/items/{item['id']}/transition",
        json={"version": item["version"], "to_state": WorkItemState.PENDING_APPROVAL.value},
        headers=member["headers"],
    )
    assert resp.status_code == 200
    item = resp.json()

    resp = client.post(
        f"/items/{item['id']}/transition",
        json={"version": item["version"], "to_state": WorkItemState.RESOLVED.value},
        headers=manager["headers"],
    )
    assert resp.status_code == 200
    assert emitted[-1][0] == "approval.approved"
