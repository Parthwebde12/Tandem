# WebSockets (Socket.IO) Feature Constitution

> Spec-Driven Development (SDD) constitution governing the design, implementation, and verification of real-time Socket.IO updates in **Tandem**.

---

## 1. Purpose & Scope

Add secure, real-time Socket.IO updates to Tandem so team members see task and approval changes immediately without manual refreshes or polling delays.

**In scope**
- Socket.IO ASGI integration with the existing FastAPI backend.
- JWT-authenticated connections reusing existing auth logic.
- Server-enforced team-based rooms (`team:{team_id}`).
- Post-commit broadcasting of task events (`created`, `assigned`, `updated`, `status_changed`) and approval events (`submitted`, `approved`, `rejected`).
- Shared React Socket.IO provider with reconnection, cleanup, and event deduplication.
- Automated tests and verification across backend and frontend.

**Out of scope**
- Changing existing REST API contracts, database schema, or permission rules.
- Replacing the PostgreSQL outbox/notification persistence pipeline.
- Unrelated refactoring or unnecessary dependencies.
- Multi-instance Redis/broker adapters (can be added later without changing event contracts).

---

## 2. Core Principles

1. **Database Is the Source of Truth**: WebSockets are a low-latency delivery channel, never the authoritative state store. Clients reconcile against REST / TanStack React Query caches on reconnect or conflict.
2. **Post-Commit Only**: An event MUST NEVER be emitted before the database transaction commits. Failed, rolled-back, or idempotent-replayed requests emit zero events.
3. **Zero Trust at the Socket Boundary**: Authenticate every connection with the existing JWT (`decode_access_token`) and active-user check. Reject missing, expired, invalid, or inactive-user tokens.
4. **Strict Team Isolation**: Room membership is derived exclusively from the database `memberships` table on connect. Clients may never join arbitrary `team:*` rooms. Missing/unauthorized access never leaks item or team existence.
5. **Minimal Footprint**: Reuse existing config (`settings.cors_origins`), security helpers, FastAPI models, and React Query architecture. Add only `python-socketio` (backend) and `socket.io-client` (frontend).
6. **Backward Compatibility**: All existing REST endpoints, `pytest` tests, and FastAPI OpenAPI behavior continue to work identically.

---

## 3. Event Contract

Every emitted event uses a single, versioned envelope:

```json
{
  "event_id": "<uuid4>",
  "event_type": "<domain.action>",
  "team_id": "<uuid>",
  "item_id": "<uuid>",
  "version": 3,
  "actor_id": "<uuid>",
  "timestamp": "<ISO-8601 UTC>",
  "payload": {}
}
```

### Allowed Events
| Event Type | Trigger | Room |
|---|---|---|
| `task.created` | `create_item` | `team:{team_id}` |
| `task.assigned` | `assign`, `claim`, `release` | `team:{team_id}` |
| `task.updated` | `update_fields`, `add_comment` | `team:{team_id}` |
| `task.status_changed` | `resolve`, `close`, `reopen` | `team:{team_id}` |
| `approval.submitted` | `submit_for_approval` | `team:{team_id}` |
| `approval.approved` | `approve` | `team:{team_id}` |
| `approval.rejected` | `reject` | `team:{team_id}` |

---

## 4. Reliability & Client Rules

1. **Single Shared Connection**: Exactly one Socket.IO client instance per authenticated browser session, owned by `SocketProvider`.
2. **Clean Lifecycle**: Connect only when a valid token exists. On logout or unmount, disconnect and detach all listeners.
3. **Reconnection Safety**: Use built-in reconnection with backoff. On reconnect, invalidate active React Query keys to recover any events missed while offline.
4. **Idempotent Client Handling**: Deduplicate incoming events using a bounded `Set` of recent `event_id` values so duplicate deliveries never trigger redundant cache invalidations or UI flicker.
5. **Graceful Degradation**: If the WebSocket connection drops, REST mutations and queries continue to function normally.

---

## 5. SDD Phase Gates

Work proceeds strictly one phase at a time. Each phase must meet its exit criteria before advancing:

1. **Phase 1 — Backend Socket.IO Setup**: `python-socketio` added, `backend/app/realtime.py` created, ASGI app mounted in `backend/app/main.py` without breaking existing `app` imports or tests.
2. **Phase 2 — Auth & Team Rooms**: `connect` validates JWT + active user, loads `Membership` rows, and joins only `team:{team_id}` rooms.
3. **Phase 3 — Post-Commit Broadcasting**: Task and approval events emitted after `db.commit()` (never on rollback or idempotent replay).
4. **Phase 4 — Frontend Integration**: `socket.io-client` installed, Vite `/socket.io` WS proxy configured, `SocketProvider` wired with reconnection, cleanup, deduplication, and React Query invalidation.
5. **Phase 5 — Verification**: `backend/tests/test_realtime.py` added; full `pytest` suite and frontend `npm run build` / `npm run lint` pass.

---

## 6. Definition of Done

- All 8 user requirements verified against code and tests.
- No regressions in existing backend tests or frontend build/lint.
- No unintended changes outside the WebSockets feature scope.
- Clear summary of modified files and verification output.
