<div align="center">

<img src="assets/logo.svg" alt="Tandem" width="180" />

<a href="https://github.com/Parthwebde12/opsdesk_">
  <img src="https://readme-typing-svg.demolab.com?font=Inter&weight=500&size=16&duration=3000&pause=1000&color=6366F1&center=true&vCenter=true&width=520&lines=Team-scoped+work+coordination;Safe+concurrent+updates;Real-time+Socket.IO+events" alt="Tandem" />
</a>

<img src="https://skillicons.dev/icons?i=react,ts,fastapi,postgres,tailwind,docker,py&theme=dark" alt="Tech stack" height="36" />

[Live Demo](https://tandem-gules-chi.vercel.app) · [Repository](https://github.com/Parthwebde12/Tandem) · [License](LICENSE)

</div>

---

## Overview

**Tandem** is a team-scoped operations workspace for coordinating incidents, customer issues, payments, and tasks. Every item has a clear owner, a required next action, and an immutable audit history—staying consistent even when multiple teammates act on the same item at once.

## Architecture

```mermaid
flowchart LR
    UI["React + TS"] -->|"REST /api (JWT)"| API["FastAPI"]
    API -->|"Single tx"| DB[("PostgreSQL")]
    API -->|"Post-commit"| SIO["Socket.IO"]
    SIO -->|"Team rooms"| UI
    Worker["Outbox Worker"] -->|"SKIP LOCKED"| DB
```

## Key Engineering Decisions

- **Atomic claiming:** Conditional `UPDATE` with Postgres row locking; losers get `409`.
- **Optimistic locking:** `version` checks reject stale writes with `409`.
- **Idempotency keys:** Saved in the same transaction to prevent duplicate actions.
- **Append-only audit:** DB trigger blocks updates and deletes on `item_events`.
- **Transactional outbox:** `FOR UPDATE SKIP LOCKED` worker with retries and unique `(event, user)` notifications.
- **Server-side RBAC:** JWT carries user ID only; non-members get `404`.
- **Real-time sync:** Post-commit Socket.IO broadcasts to JWT-authenticated team rooms.

Full details in [Engineering_decision.md](Engineering_decision.md).

## License

[Apache License 2.0](LICENSE) · Made by **Parth Wakodikar**.
