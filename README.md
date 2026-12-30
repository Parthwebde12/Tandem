<div align="center">

<img src="assets/logo.svg" alt="Tandem" width="180" />

<a href="https://github.com/Parthwebde12/Tandem">
  <img src="https://readme-typing-svg.demolab.com?font=Inter&weight=500&size=16&duration=3000&pause=1000&color=6366F1&center=true&vCenter=true&width=520&lines=Team-scoped+work+coordination;Safe+concurrent+updates;Real-time+Socket.IO+events" alt="Tandem" />
</a>

<img src="https://skillicons.dev/icons?i=react,ts,fastapi,postgres,tailwind,docker,py&theme=dark" alt="Tech stack" height="36" />

[Live Demo](https://tandem-gules-chi.vercel.app) · [Repository](https://github.com/Parthwebde12/Tandem) · [Engineering Decisions](Engineering_decision.md) · [License](LICENSE)

</div>

---

## Overview

**Tandem** is a team-scoped operations workspace for coordinating incidents, customer issues, payments, and tasks. Every item has a clear owner, a required next action, and an immutable audit history—staying consistent even when multiple teammates act on the same item at once.

### Highlights

- **Team-scoped workspaces** with server-side RBAC (non-members receive `404`).
- **Safe concurrent updates** using atomic claiming, optimistic locking (`version`), and idempotency keys.
- **Immutable audit log** (`item_events`) enforced by a PostgreSQL trigger blocking updates and deletes.
- **Transactional outbox** worker (`FOR UPDATE SKIP LOCKED`) delivering reliable notifications with retries.
- **Real-time updates** via JWT-authenticated Socket.IO team rooms (`team:<team_id>`).

<p align="center">
  <img src="assets/dashboard.png" alt="Tandem Dashboard" width="48%" />
  <img src="assets/work-items.png" alt="Tandem Work Items" width="48%" />
</p>

---

## Architecture

```mermaid
flowchart LR
    UI["React + TS (Vercel)"] -->|"REST /api (JWT)"| API["FastAPI (Render)"]
    UI <-->|"Socket.IO /socket.io"| SIO["python-socketio ASGIApp"]
    SIO --- API
    API -->|"Single tx"| DB[("PostgreSQL")]
    API -->|"Post-commit"| SIO
    SIO -->|"Team rooms"| UI
    Worker["Outbox Worker"] -->|"SKIP LOCKED"| DB
```

---

## Tech Stack

- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, `socket.io-client`
- **Backend:** FastAPI, `python-socketio` (ASGI), SQLAlchemy, Alembic, Pydantic Settings, Uvicorn
- **Database:** PostgreSQL (via `psycopg`)
- **Infra / Deployment:** Docker Compose (local DB), Vercel (frontend), Render (backend)

---

## Project Structure

```text
opsdesk/
├── backend/
│   ├── alembic/              # Database migrations
│   ├── app/
│   │   ├── core/             # Config and JWT security helpers
│   │   ├── routers/          # Auth and work-item API endpoints
│   │   ├── services/         # Domain logic
│   │   ├── main.py           # FastAPI app + Socket.IO ASGI entrypoint (socket_app)
│   │   ├── realtime.py       # Socket.IO server, JWT auth, team room broadcasts
│   │   ├── models.py         # SQLAlchemy models
│   │   ├── seed.py           # Seed script for local data
│   │   └── worker.py         # Transactional outbox notification worker
│   ├── tests/                # Pytest test suite (API, permissions, realtime, signup)
│   └── .env.example          # Sample backend environment variables
├── frontend/
│   ├── src/
│   │   ├── api/              # REST client (VITE_API_BASE_URL, retries, idempotency keys)
│   │   ├── auth/             # Auth context and hooks
│   │   ├── realtime/         # SocketProvider (VITE_SOCKET_URL, reconnection, dedupe)
│   │   ├── components/       # Shared UI components
│   │   ├── features/         # Feature modules
│   │   └── pages/            # Route pages
│   ├── vercel.json           # Vercel SPA + /api rewrite rules
│   └── vite.config.ts        # Vite dev server with /api and /socket.io proxies
├── docs/                     # Spec, invariants, workflow, and WebSocket constitution
└── docker-compose.yml        # Local PostgreSQL container
```

---

## Local Development Setup

### Prerequisites

- **Python 3.11+**
- **Node.js 20+** and `npm`
- **Docker** (for local PostgreSQL) or an existing PostgreSQL instance

### 1. Start PostgreSQL

From the repository root:

```bash
docker compose up -d
```

By default, local Postgres is expected at:

```text
postgresql+psycopg://opsdesk:opsdesk@localhost:5433/opsdesk
```

### 2. Backend Setup

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

- **PowerShell (Windows):**
  ```powershell
  .\.venv\Scripts\Activate.ps1
  ```
- **macOS / Linux:**
  ```bash
  source .venv/bin/activate
  ```

Install dependencies, configure `.env`, run migrations, and optionally seed data:

```bash
pip install -r requirements.txt
cp .env.example .env
# Edit .env and set JWT_SECRET (e.g. a long random string)
alembic upgrade head
python -m app.seed
```

Start the API + Socket.IO server using **`app.main:socket_app`** (not `app.main:app`):

```bash
uvicorn app.main:socket_app --reload --port 8000
```

*(Optional)* Start the outbox notification worker in a separate terminal:

```bash
python -m app.worker
```

### 3. Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server runs at `http://localhost:5173` and automatically proxies:

- `/api` → `http://localhost:8000` (with `/api` prefix stripped)
- `/socket.io` → `http://localhost:8000` (with WebSocket upgrade enabled)

No frontend `.env` file is required for local development.

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | Yes | — | PostgreSQL connection URL (e.g. `postgresql+psycopg://opsdesk:opsdesk@localhost:5433/opsdesk`) |
| `JWT_SECRET` | Yes | — | Secret key used to sign/verify JWT access tokens |
| `ACCESS_TOKEN_MINUTES` | No | `60` | Access token lifetime in minutes |
| `CORS_ORIGINS` | Prod | `""` | Comma-separated allowed origins (no trailing slashes), e.g. `https://tandem-gules-chi.vercel.app` |
| `OPEN_SIGNUP` | No | `false` | Demo mode: allow anyone to sign up and pick a team/role. Keep `false` in real deployments |

### Frontend (Vercel / Vite)

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `VITE_API_BASE_URL` | No | `/api` | Backend REST base URL. Leave unset when using Vercel's `/api` rewrite or Vite's local proxy |
| `VITE_SOCKET_URL` | Prod | same origin | Deployed backend origin for Socket.IO (e.g. `https://opsdesk-6ite.onrender.com`). Leave unset in local dev to use Vite's `/socket.io` proxy |

---

## Production Deployment (Vercel + Render)

### Render (Backend)

1. Set the **Start Command** to serve the combined FastAPI + Socket.IO ASGI app:
   ```bash
   uvicorn app.main:socket_app --host 0.0.0.0 --port $PORT
   ```
   > **Important:** Serving `app.main:app` instead of `app.main:socket_app` will return `404 {"detail":"Not Found"}` for `/socket.io/` requests.
2. Configure environment variables:
   - `DATABASE_URL`
   - `JWT_SECRET`
   - `ACCESS_TOKEN_MINUTES=60`
   - `CORS_ORIGINS=https://tandem-gules-chi.vercel.app` *(exact origin, no trailing slash)*
   - `OPEN_SIGNUP=false` (or `true` for public demo)

### Vercel (Frontend)

1. Set the **Root Directory** to `frontend`.
2. Add the environment variable:
   - `VITE_SOCKET_URL=https://opsdesk-6ite.onrender.com`
3. Redeploy the frontend so Vite bakes `VITE_SOCKET_URL` into the production bundle.

Vercel's [vercel.json](frontend/vercel.json) proxies `/api/:path*` to the Render backend and serves `index.html` for SPA routes, while Socket.IO connects directly to `VITE_SOCKET_URL` using `polling` + `websocket` transports.

---

## Testing

### Backend

```bash
cd backend
pytest -q
```

To run only the real-time Socket.IO tests:

```bash
pytest tests/test_realtime.py -q
```

### Frontend

```bash
cd frontend
npm run build
npm run lint
```

### Verify Production Socket.IO Handshake

```bash
curl -i "https://opsdesk-6ite.onrender.com/socket.io/?EIO=4&transport=polling" \
  -H "Origin: https://tandem-gules-chi.vercel.app"
```

Expected response: HTTP `200 OK` with `access-control-allow-origin: https://tandem-gules-chi.vercel.app` and a Socket.IO handshake payload starting with `0{"sid":...`.

---

## Key Engineering Decisions

- **Atomic claiming:** Conditional `UPDATE` with Postgres row locking; losers get `409`.
- **Optimistic locking:** `version` checks reject stale writes with `409`.
- **Idempotency keys:** Saved in the same transaction to prevent duplicate actions.
- **Append-only audit:** DB trigger blocks updates and deletes on `item_events`.
- **Transactional outbox:** `FOR UPDATE SKIP LOCKED` worker with retries and unique `(event, user)` notifications.
- **Server-side RBAC:** JWT carries user ID only; non-members get `404`.
- **Real-time sync:** Post-commit Socket.IO broadcasts to JWT-authenticated team rooms.

Full details in [Engineering_decision.md](Engineering_decision.md).

---

## Troubleshooting

- **`/socket.io/` returns HTML (`index.html`) on Vercel:** Confirm `VITE_SOCKET_URL` is set in Vercel and trigger a **redeploy** so the build picks it up.
- **`/socket.io/` returns `404 {"detail":"Not Found"}` on Render:** Confirm Render's Start Command uses `app.main:socket_app`, not `app.main:app`.
- **CORS error in browser console:** Ensure `CORS_ORIGINS` on Render includes the exact frontend origin (e.g. `https://tandem-gules-chi.vercel.app`) with **no trailing slash**.
- **Socket disconnects immediately:** The server requires a valid JWT for an active user passed via `auth: { token }` or the `Authorization: Bearer <token>` header.

---

## License

[Apache License 2.0](LICENSE) · Made by **Parth Wakodikar**.
