# TaskFlow Pro

A full-stack, real-time collaborative Kanban task management application built with **React + Vite + Tailwind CSS** and **Python + Flask + Socket.IO + PostgreSQL (Neon)**.

- **Live App**: _[Add your Render URL here, e.g. https://taskflow-pro.onrender.com]_
- **API Reference**: [docs/API.md](docs/API.md)
- **Architecture & Phase Plan**: [docs/PLAN.md](docs/PLAN.md)

---

## Features

- **Cookie-Based Auth + Security**: Registration, login, logout (with server-side `token_blocklist`), current user profile, Werkzeug password hashing, `HttpOnly` + `SameSite=Lax` JWT cookies, double-submit `X-CSRF-TOKEN` protection, and `Flask-Limiter` rate limiting (`5/min` on login and register).
- **Boards & Role-Based Access Control (RBAC)**: Create, rename, and delete boards; invite registered users by email; assign `owner`, `editor`, or `viewer` roles with last-owner protection. Non-members receive `404` to hide board IDs, and `viewer` write attempts receive `403`.
- **Tasks & Optimistic Concurrency**: Tasks with `title`, `description`, `status` (`todo`, `in_progress`, `review`, `done`), `priority` (`low`, `medium`, `high`, `urgent`), `due_date`, `assignee_id` (validated against board members), `tags`, `position`, and `version` (`409 Conflict` with latest task on stale updates).
- **Kanban Drag-and-Drop + Accessible Dropdown**: `@dnd-kit` drag-and-drop (pointer, touch, and keyboard) with optimistic updates and automatic rollback on failure, alongside an accessible status `<select>` dropdown on every card.
- **Real-Time Sync**: `Flask-SocketIO` (`async_mode="threading"` + `simple-websocket`) with cookie-authenticated handshakes, `APP_ORIGIN` restriction, per-board rooms (`board:<id>`), immediate socket eviction when a member is removed, duplicate/older-version filtering, **Live / Reconnecting** indicator, and automatic board reload after reconnect.
- **Comments & Activity Log**: Task detail drawer with live comment threads (author or board owner delete only) and per-task activity history.
- **List View & Server-Computed Dashboard**: Search, filter (`status`, `priority`, `assignee_id`, `overdue`), sort, and paginate tasks; Recharts dashboard displaying server-calculated counts by status, counts by priority, overdue count, completion percentage, and assigned tasks.
- **Responsive UI & Dark Mode**: Built mobile-first from `360px` (horizontal column swipe, collapsed navigation, full-screen task drawer, zero sideways page scroll) to desktop, with persistent light/dark mode, loading skeletons, empty states, error banners, and toasts.

---

## Architecture Diagram

```mermaid
flowchart LR
    Browser["React + Vite SPA\n(@dnd-kit, Recharts, socket.io-client)"]
    Proxy["Render HTTPS Proxy\n(TLS Termination)"]
    Gunicorn["Gunicorn (1 worker, 100 threads)\n+ Flask App Factory + ProxyFix"]
    API["REST Blueprints\n(Auth, Boards, Tasks, Comments, Activity, Analytics)"]
    Socket["Flask-SocketIO\n(threading + simple-websocket, board:<id> rooms)"]
    DB[("Neon PostgreSQL\n(in-memory SQLite in pytest)")]

    Browser -- "HTTPS /api/* + HttpOnly JWT + X-CSRF-TOKEN" --> Proxy
    Browser -- "WSS /socket.io/*" --> Proxy
    Proxy --> Gunicorn
    Gunicorn --> API
    Gunicorn --> Socket
    Gunicorn -- "Static SPA fallback (frontend/dist)" --> Browser
    API -- "SQLAlchemy + psycopg 3" --> DB
    API -- "Post-commit emit" --> Socket
    Socket -- "Membership check" --> DB
```

---

## Database Schema

```mermaid
erDiagram
    USERS ||--o{ TOKEN_BLOCKLIST : "revokes"
    USERS ||--o{ BOARDS : "owns (owner_id)"
    USERS ||--o{ BOARD_MEMBERS : "joins"
    BOARDS ||--o{ BOARD_MEMBERS : "has"
    BOARDS ||--o{ TASKS : "contains"
    USERS ||--o{ TASKS : "assigned / creates"
    TASKS ||--o{ COMMENTS : "has"
    USERS ||--o{ COMMENTS : "authors"
    TASKS ||--o{ ACTIVITIES : "logs"
    BOARDS ||--o{ ACTIVITIES : "scopes"
    USERS ||--o{ ACTIVITIES : "performs"
```

---

## Screenshots

| Kanban Board (Light & Dark) | Analytics Dashboard & Mobile View |
|---|---|
| _[Add Kanban screenshot here]_ | _[Add Dashboard / 360px Mobile screenshot here]_ |

---

## Local Setup (Windows PowerShell)

### 1. Environment Variables
Create a local `.env` file from `.env.example` (never commit `.env`):

```powershell
Copy-Item .env.example .env
```

| Variable | Required in Prod | Description |
|---|---|---|
| `FLASK_ENV` | Yes (`production`) | `development`, `testing`, or `production` |
| `SECRET_KEY` | Yes | Long random string for Flask signing |
| `JWT_SECRET_KEY` | Yes | Long random string for JWT cookie signing (≥32 bytes) |
| `DATABASE_URL` | Yes | PostgreSQL connection string (`postgresql://` auto-converts to `postgresql+psycopg://`); defaults to local SQLite in dev |
| `APP_ORIGIN` | Yes | Allowed origin for CORS and Socket.IO (e.g. `http://localhost:5173` locally, `https://your-app.onrender.com` on Render) |

### 2. Backend Setup & Database Migration

```powershell
python -m venv backend\.venv
.\backend\.venv\Scripts\pip.exe install -r backend\requirements.txt

cd backend
$env:FLASK_APP = "wsgi:app"
.\.venv\Scripts\flask.exe db upgrade
.\.venv\Scripts\python.exe run.py
```

### 3. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` (Vite proxies `/api` and `/socket.io` with `ws: true` to Flask on port `5000`).

---

## Running Tests & Build Checks

- **Backend tests (`pytest` with in-memory SQLite):**
  ```powershell
  cd backend
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Frontend production build:**
  ```powershell
  cd frontend
  npm run build
  ```

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) automatically runs `pytest`, the Vite frontend build, and a multi-stage Docker build on every push and pull request.

---

## Deployment (Docker on Render + Neon)

1. Provision a **Neon PostgreSQL** database and copy its connection string (`?sslmode=require`).
2. Create a **Web Service** on **Render** connected to this repository with **Docker** runtime (1 instance, Health Check Path `/api/health`).
3. Set `FLASK_ENV=production`, `SECRET_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL`, and `APP_ORIGIN` (`https://<your-service>.onrender.com`) in Render Environment Variables.
4. Render builds the multi-stage `Dockerfile` (Node 22 builds `frontend/dist`, Python 3.12 slim serves both the API and React SPA) and runs `start.sh`:
   - Applies `flask db upgrade` (aborts boot if migration fails)
   - Starts `gunicorn -w 1 --threads 100 -b 0.0.0.0:${PORT:-10000} wsgi:app`

---

## What I Learned

- **HttpOnly Cookies + CSRF Double-Submit**: Storing JWTs in `HttpOnly` cookies protects tokens from XSS, while pairing them with `csrf_access_token` and an `X-CSRF-TOKEN` header prevents cross-site request forgery—plus passing `max_age` explicitly keeps cookie lifetime matched to the 24-hour JWT expiry.
- **Server-Side RBAC & Information Hiding**: Centralizing membership checks in a reusable `@require_board_role` decorator returning `404` to non-members and `403` to `viewer`s stops board enumeration and cross-board task tampering (`IDOR`).
- **Optimistic Concurrency (`version`)**: Using an atomic SQL `UPDATE ... WHERE version = :client_version` catches simultaneous edits cleanly and returns `409 Conflict` with the latest task instead of silently overwriting teammates' work.
- **Real-Time Sync Without Redis**: Running `Flask-SocketIO` in `threading` mode with `simple-websocket` on one threaded Gunicorn worker keeps WebSocket rooms simple to deploy on Render, while emitting Socket.IO events only after database commits and tracking user socket IDs lets the server immediately evict removed or logged-out users.
- **SQLite vs. PostgreSQL Parity**: Enabling `PRAGMA foreign_keys=ON` in SQLite tests and avoiding Postgres-only column types ensures automated in-memory SQLite tests match production Neon PostgreSQL behavior.
