# TaskFlow Pro — Architecture & 8-Phase Implementation Plan

> This blueprint follows every rule in `AGENTS.md`: **React + Vite (JavaScript)** on the frontend, **Python 3.12 + Flask** on the backend, **PostgreSQL (Neon)** in production, **in-memory SQLite** for tests, **no `eventlet` or `gevent`**, and **one Docker web service on Render** where Flask serves the built React app.
> Phases **1–5** form a complete, working, deployed app on their own—without needing any code from Phases **6–8**.

---

## Key Concepts Explained Simply

Before looking at the tables, here are a few full-stack terms used in this plan:

- **Flask App Factory (`create_app()`)**: Instead of creating one global `app` variable at import time, we write a function `create_app(config_name)` that builds and configures the Flask app. That lets us easily create one app with *in-memory SQLite* for tests and another with *Neon PostgreSQL* in production.
- **Blueprints**: Folders/modules that split Flask routes by feature (`auth`, `boards`, `tasks`, etc.) so everything doesn't live in one giant `app.py` file.
- **HttpOnly Cookies + CSRF Protection**:
  - A normal JWT saved in `localStorage` can be stolen if an attacker injects JavaScript (XSS). An **`HttpOnly` cookie** cannot be read by JavaScript at all—the browser attaches it automatically to requests.
  - Because the browser attaches cookies automatically, another malicious website could trick your browser into sending a request (**CSRF**). To stop that, Flask-JWT-Extended sets a *second* readable cookie (`csrf_access_token`) and requires our React app (via Axios) to copy it into an `X-CSRF-TOKEN` request header on `POST`/`PATCH`/`DELETE`. Another website cannot read our cookies, so it cannot fake that header!
- **Vite Dev Proxy (Same-Origin Trick)**: During development, React runs on `http://localhost:5173` and Flask runs on `http://localhost:5000`. By setting a proxy in `vite.config.js` (forwarding `/api` and `/socket.io` to port `5000`), the browser thinks both are on the same website—just like in production on Render! That keeps cookies simple (`SameSite=Lax`).
- **Optimistic Locking (`version` column)**: If two teammates open the same task at the same time and both try to save changes, the first save increments `version` from `1` to `2`. When the second teammate sends `version: 1`, the server detects the mismatch and returns `409 Conflict` instead of silently overwriting the first person's edit.
- **Socket.IO Rooms (`async_mode="threading"`)**: A room is a channel on the server (for example, `board:12`). Only authenticated users who are members of Board 12 are allowed into room `board:12`. Using `threading` mode + `simple-websocket` with one Gunicorn worker (`--workers 1 --threads 8`) handles both HTTP and WebSockets in one Render container without `eventlet`, `gevent`, or Redis.

---

## 1. Folder Structure

Files marked `[Ph X]` are introduced in that phase so Phases 1–5 stay lean and clean.

```text
taskflow-pro/
├── AGENTS.md
├── docs/
│   └── PLAN.md                       # [Ph 1] Approved 8-phase architecture & build plan
├── .gitignore                        # [Ph 1] Ignores .env, __pycache__, node_modules, dist, *.db
├── .gitattributes                    # [Ph 1] Enforces LF line endings on *.sh for Windows 11 -> Docker
├── .env.example                      # [Ph 1] Placeholder env vars only (never real secrets)
├── Dockerfile                        # [Ph 5] Multi-stage: Node builds React, Python 3.12 runs Flask + Gunicorn
├── .dockerignore                     # [Ph 5] Excludes node_modules, .git, .env, tests, __pycache__
├── render-start.sh                   # [Ph 5] LF line endings: runs `flask db upgrade` then Gunicorn
├── .github/
│   └── workflows/
│       └── ci.yml                    # [Ph 8] Runs backend pytest and frontend Vite build check
│
├── backend/
│   ├── requirements.txt              # [Ph 1] Pinned Python dependencies (psycopg[binary], Flask, etc.)
│   ├── run.py                        # [Ph 1] Local dev entry point (`create_app()` / `socketio.run` in Ph 6)
│   ├── wsgi.py                       # [Ph 1] Production Gunicorn entry point (`app = create_app()`)
│   ├── migrations/                   # [Ph 1] Flask-Migrate / Alembic database migrations
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── __init__.py               # [Ph 1] `create_app()`, registers extensions, blueprints, error handlers, SPA static route [Ph 5]
│   │   ├── config.py                 # [Ph 1] Dev, Testing (sqlite:///:memory:), Production (Neon + pool_pre_ping)
│   │   ├── extensions.py             # [Ph 1] db, migrate, jwt [Ph 2], limiter [Ph 2], cors, socketio [Ph 6]
│   │   ├── models/
│   │   │   ├── __init__.py           # [Ph 1] Exports all models for Alembic discovery
│   │   │   ├── user.py               # [Ph 1] User (+ TokenBlocklist in Ph 2)
│   │   │   ├── board.py              # [Ph 1] Board + BoardMember
│   │   │   ├── task.py               # [Ph 1] Task
│   │   │   ├── comment.py            # [Ph 1] Comment (`comments`)
│   │   │   └── activity.py           # [Ph 1] Activity (`activities`)
│   │   ├── routes/
│   │   │   ├── __init__.py           # [Ph 1] Blueprint registration helper
│   │   │   ├── health.py             # [Ph 1] GET /api/health
│   │   │   ├── auth.py               # [Ph 2] /api/auth/*
│   │   │   ├── boards.py             # [Ph 3] /api/boards/* + /members/*
│   │   │   ├── tasks.py              # [Ph 3] /api/boards/:id/tasks/* (+ /move in Ph 6)
│   │   │   ├── comments.py           # [Ph 7] /api/boards/:id/tasks/:taskId/comments/*
│   │   │   ├── activity.py           # [Ph 7] /api/boards/:id/tasks/:taskId/activity
│   │   │   └── analytics.py          # [Ph 7] /api/boards/:id/analytics
│   │   ├── services/                 # Business logic kept separate from HTTP routes
│   │   │   ├── auth_service.py       # [Ph 2] Password hashing, registration, login, token revocation
│   │   │   ├── permission_service.py # [Ph 3] `require_board_role(board_id, roles)`
│   │   │   ├── task_service.py       # [Ph 3] Task CRUD, optimistic `version` check, `position` reorder [Ph 6]
│   │   │   ├── activity_service.py   # [Ph 7] Records structured task history events
│   │   │   └── analytics_service.py  # [Ph 7] SQL aggregations for dashboard
│   │   ├── sockets/                  # [Ph 6] Real-time layer
│   │   │   ├── __init__.py           # [Ph 6] Registers Socket.IO events
│   │   │   ├── auth.py               # [Ph 6] Handshake HttpOnly JWT + Origin check + personal room `user:<id>`
│   │   │   └── board_events.py       # [Ph 6] `join_board`, `leave_board`, server broadcast helpers
│   │   └── utils/
│   │       ├── errors.py             # [Ph 1] Custom ApiError & global JSON error handlers (no stack traces)
│   │       └── validators.py         # [Ph 2] Email, password, enum, string length, date, tag validators
│   └── tests/
│       ├── conftest.py               # [Ph 1] App fixture (SQLite :memory: + PRAGMA foreign_keys=ON), client, auth helpers
│       ├── test_health.py            # [Ph 1]
│       ├── test_models.py            # [Ph 1] Schema, constraints, FKs, cascade deletes
│       ├── test_auth.py              # [Ph 2] Register, login, cookies, CSRF, rate limit, logout blocklist
│       ├── test_boards.py            # [Ph 3] Board CRUD, member email invite, owner/editor/viewer RBAC
│       ├── test_tasks.py             # [Ph 3] Task CRUD, assignee check, version 409 conflict, position
│       ├── test_sockets.py           # [Ph 6] Auth handshake, room join permission, broadcast verification
│       ├── test_extras.py            # [Ph 7] Comments, activity log, search/filter/sort/pagination, analytics
│       └── test_security.py          # [Ph 8] IDOR, cross-board tampering, SQLi/XSS payload safety, headers
│
└── frontend/
    ├── index.html                    # [Ph 1]
    ├── package.json                  # [Ph 1] React, Vite, Tailwind, Router, Axios; @dnd-kit & socket.io-client [Ph 6]; Recharts [Ph 7]
    ├── vite.config.js                # [Ph 1] Proxies /api and /socket.io (ws: true) to Flask localhost:5000
    ├── tailwind.config.js            # [Ph 1] Class-based darkMode ready for Ph 7
    └── src/
        ├── main.jsx                  # [Ph 1]
        ├── App.jsx                   # [Ph 1] Router + Providers
        ├── index.css                 # [Ph 1] Tailwind imports
        ├── api/
        │   ├── client.js             # [Ph 1] Axios instance (`withCredentials: true`, CSRF header interceptor, 401 handler)
        │   ├── authApi.js            # [Ph 2]
        │   ├── boardsApi.js          # [Ph 3]
        │   ├── tasksApi.js           # [Ph 3]
        │   └── extrasApi.js          # [Ph 7] Comments, activity, analytics
        ├── context/
        │   ├── AuthContext.jsx       # [Ph 2] Current user state, login, register, logout
        │   ├── ToastContext.jsx      # [Ph 4] Toast queue for feedback & errors
        │   ├── SocketContext.jsx     # [Ph 6] Single Socket.IO client instance & connection status
        │   └── ThemeContext.jsx      # [Ph 7] Light/Dark mode persisted in localStorage
        ├── components/
        │   ├── layout/
        │   │   ├── Navbar.jsx        # [Ph 4] Responsive top bar, user menu, theme toggle [Ph 7]
        │   │   └── ProtectedRoute.jsx# [Ph 2] Redirects unauthenticated users to /login
        │   ├── common/
        │   │   ├── LoadingSpinner.jsx# [Ph 4]
        │   │   ├── EmptyState.jsx    # [Ph 4]
        │   │   ├── ErrorBanner.jsx   # [Ph 4]
        │   │   ├── ConfirmModal.jsx  # [Ph 4]
        │   │   └── ToastContainer.jsx# [Ph 4]
        │   ├── boards/
        │   │   ├── BoardCard.jsx     # [Ph 4]
        │   │   ├── CreateBoardModal.jsx # [Ph 4]
        │   │   ├── RenameBoardModal.jsx # [Ph 4]
        │   │   └── MembersModal.jsx  # [Ph 4] Owner adds by email, changes roles, removes members
        │   ├── tasks/
        │   │   ├── KanbanBoard.jsx   # [Ph 4] Static columns -> [Ph 6] @dnd-kit DndContext
        │   │   ├── KanbanColumn.jsx  # [Ph 4] Column header + count -> [Ph 6] droppable zone
        │   │   ├── TaskCard.jsx      # [Ph 4] Priority badge, tags, assignee, due date, accessible status <select> -> [Ph 6] useSortable
        │   │   ├── TaskFormModal.jsx # [Ph 4] Create & edit task (sends `version` on update)
        │   │   ├── TaskDetailDrawer.jsx # [Ph 7] Full task details + Comments + ActivityLog
        │   │   ├── TaskComments.jsx  # [Ph 7]
        │   │   ├── TaskActivityLog.jsx # [Ph 7]
        │   │   ├── TaskListView.jsx  # [Ph 7] Search, filters, sort, pagination table/cards
        │   │   └── TaskFiltersBar.jsx# [Ph 7]
        │   └── analytics/
        │       └── BoardDashboard.jsx# [Ph 7] KPI cards + Recharts status/priority charts
        └── pages/
            ├── LoginPage.jsx         # [Ph 2]
            ├── RegisterPage.jsx      # [Ph 2]
            ├── BoardsPage.jsx        # [Ph 4] List/create/rename/delete boards
            ├── BoardWorkspacePage.jsx# [Ph 4] Kanban view -> [Ph 6] Socket room -> [Ph 7] tabs: Kanban | List | Dashboard
            └── NotFoundPage.jsx      # [Ph 4]
```

---

## 2. Database Tables, Relationships, and Indexes

> **SQLite vs PostgreSQL (Neon) Compatibility**:
> - In `tasks.tags` and `activities.details`, we use SQLAlchemy `JSON` (instead of Postgres-only `ARRAY`) so the exact same models run on **both** Neon PostgreSQL and in-memory SQLite tests.
> - In SQLite tests, `PRAGMA foreign_keys=ON` runs on every connection so `ON DELETE CASCADE` behaves identically to Postgres.
> - All timestamps are stored as UTC `DateTime(timezone=True)`.

### Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ BOARDS : "owns (owner_id)"
    USERS ||--o{ BOARD_MEMBERS : "participates"
    BOARDS ||--o{ BOARD_MEMBERS : "has members"
    BOARDS ||--o{ TASKS : "contains"
    USERS ||--o{ TASKS : "assigned_to (assignee_id)"
    USERS ||--o{ TASKS : "creates (created_by)"
    TASKS ||--o{ COMMENTS : "has"
    USERS ||--o{ COMMENTS : "authors"
    TASKS ||--o{ ACTIVITIES : "tracks"
    BOARDS ||--o{ ACTIVITIES : "scopes"
    USERS ||--o{ ACTIVITIES : "performs"
```

### Table Definitions & Indexes

#### 1. `users`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK`, autoincrement | User ID |
| `email` | `String(255)` | `NOT NULL`, `UNIQUE` | Normalized lowercase/trimmed |
| `name` | `String(100)` | `NOT NULL` | Display name |
| `password_hash` | `String(255)` | `NOT NULL` | `werkzeug.security` hash; never returned in API |
| `created_at` | `DateTime(tz)` | `NOT NULL`, default UTC now | |
| `updated_at` | `DateTime(tz)` | `NOT NULL`, default UTC now | |

- **Indexes**: `ix_users_email` (`UNIQUE (email)` — fast login and email-based member invite lookup).

#### 2. `boards`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `name` | `String(120)` | `NOT NULL` | Board title |
| `owner_id` | `Integer` | `NOT NULL`, `FK -> users.id` (`ON DELETE CASCADE`) | Creator/owner |
| `created_at` | `DateTime(tz)` | `NOT NULL` | |
| `updated_at` | `DateTime(tz)` | `NOT NULL` | |

- **Indexes**: `ix_boards_owner_id` (`(owner_id)`).

#### 3. `board_members`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `board_id` | `Integer` | `NOT NULL`, `FK -> boards.id` (`ON DELETE CASCADE`) | |
| `user_id` | `Integer` | `NOT NULL`, `FK -> users.id` (`ON DELETE CASCADE`) | |
| `role` | `String(16)` | `NOT NULL`, `CHECK (role IN ('owner','editor','viewer'))` | Server-enforced RBAC role |
| `added_by` | `Integer` | `NULLABLE`, `FK -> users.id` (`ON DELETE SET NULL`) | |
| `created_at` | `DateTime(tz)` | `NOT NULL` | |

- **Constraints & Indexes**:
  - `uq_board_members_board_user` (`UNIQUE (board_id, user_id)` — prevents duplicate memberships and serves fast `(board_id, user_id)` permission lookups).
  - `ix_board_members_user_id` (`(user_id)` — fast "get all boards I belong to" query).

#### 4. `tasks`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `board_id` | `Integer` | `NOT NULL`, `FK -> boards.id` (`ON DELETE CASCADE`) | |
| `title` | `String(200)` | `NOT NULL` | |
| `description` | `Text` | `NOT NULL`, default `""` | |
| `status` | `String(20)` | `NOT NULL`, default `'todo'`, `CHECK (IN ('todo','in_progress','review','done'))` | Kanban column |
| `priority` | `String(16)` | `NOT NULL`, default `'medium'`, `CHECK (IN ('low','medium','high','urgent'))` | |
| `due_date` | `DateTime(tz)` | `NULLABLE` | Optional deadline |
| `assignee_id` | `Integer` | `NULLABLE`, `FK -> users.id` (`ON DELETE SET NULL`) | Must be a member of `board_id` |
| `created_by` | `Integer` | `NULLABLE`, `FK -> users.id` (`ON DELETE SET NULL`) | |
| `tags` | `JSON` | `NOT NULL`, default `[]` | List of short strings, e.g. `["api","bug"]` |
| `position` | `Integer` | `NOT NULL`, default `0`, `CHECK (position >= 0)` | 0-indexed order within `(board_id, status)` |
| `version` | `Integer` | `NOT NULL`, default `1`, `CHECK (version >= 1)` | Incremented on every edit/move for optimistic locking |
| `created_at` | `DateTime(tz)` | `NOT NULL` | |
| `updated_at` | `DateTime(tz)` | `NOT NULL` | |

- **Indexes**:
  - `ix_tasks_board_status_pos` (`(board_id, status, position)` — fast sorted Kanban board loads).
  - `ix_tasks_board_priority` (`(board_id, priority)` — list filter & analytics grouping).
  - `ix_tasks_board_assignee` (`(board_id, assignee_id)` — filter by assignee).
  - `ix_tasks_board_due_date` (`(board_id, due_date)` — overdue filter & analytics).

#### 5. `comments`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `task_id` | `Integer` | `NOT NULL`, `FK -> tasks.id` (`ON DELETE CASCADE`) | |
| `author_id` | `Integer` | `NULLABLE`, `FK -> users.id` (`ON DELETE SET NULL`) | |
| `body` | `Text` | `NOT NULL` | 1–2000 chars |
| `created_at` | `DateTime(tz)` | `NOT NULL` | |
| `updated_at` | `DateTime(tz)` | `NOT NULL` | |

- **Indexes**: `ix_comments_task_created` (`(task_id, created_at)` — chronological comment thread), `ix_comments_author_id` (`(author_id)`).

#### 6. `activities`
| Column | Type | Constraints | Notes |
|---|---|---|---|
| `id` | `Integer` | `PK` | |
| `board_id` | `Integer` | `NOT NULL`, `FK -> boards.id` (`ON DELETE CASCADE`) | |
| `task_id` | `Integer` | `NOT NULL`, `FK -> tasks.id` (`ON DELETE CASCADE`) | Scoped per task |
| `actor_id` | `Integer` | `NULLABLE`, `FK -> users.id` (`ON DELETE SET NULL`) | Who made the change |
| `action` | `String(40)` | `NOT NULL` | `task_created`, `status_changed`, `priority_changed`, `assigned`, `edited`, `comment_added`, etc. |
| `details` | `JSON` | `NOT NULL`, default `{}` | E.g. `{"field":"status","from":"todo","to":"review"}` |
| `created_at` | `DateTime(tz)` | `NOT NULL` | |

- **Indexes**: `ix_activities_task_created` (`(task_id, created_at)`), `ix_activities_board_created` (`(board_id, created_at)`), `ix_activities_actor_id` (`(actor_id)`).

*(Phase 2 will also add a `token_blocklist` table migration for server-side JWT revocation on logout.)*

---

## 3. REST API Specification

All endpoints live under `/api`. Errors follow one consistent shape with **no stack traces**:
```json
{ "error": { "code": "VALIDATION_ERROR", "message": "Human-readable explanation" } }
```
Mutating cookie-authenticated endpoints (`POST`, `PATCH`, `DELETE`) require the `X-CSRF-TOKEN` header matching the `csrf_access_token` cookie.

### Health & Auth *(Phases 1–2)*

| Method | URL | Request (Body / Query) | Response (Success) | Allowed Roles | Error Codes |
|---|---|---|---|---|---|
| `GET` | `/api/health` | — | `200` `{"status":"ok"}` | Public | — |
| `POST` | `/api/auth/register` | `{ email, name, password }` | `201` `{ user }` + sets 24h HttpOnly JWT & CSRF cookies | Public (rate limited: 5/min) | `400` validation, `409` email exists, `429` rate limit |
| `POST` | `/api/auth/login` | `{ email, password }` | `200` `{ user }` + sets 24h HttpOnly JWT & CSRF cookies | Public (rate limited: 5/min) | `400` validation, `401` invalid credentials, `429` rate limit |
| `POST` | `/api/auth/logout` | Access cookie + `X-CSRF-TOKEN` | `200` `{ message: "Logged out successfully." }` + clears cookies & blocklists `jti` | Authenticated | `401` unauthenticated |
| `GET` | `/api/auth/me` | Access cookie | `200` `{ user: { id, email, name, created_at, updated_at } }` | Authenticated | `401` unauthenticated |

### Boards & Members *(Phase 3)*

| Method | URL | Request (Body / Query) | Response (Success) | Allowed Roles | Error Codes |
|---|---|---|---|---|---|
| `GET` | `/api/boards` | — | `200` `{ boards: [{ id, name, owner_id, my_role, member_count, task_count, updated_at }] }` | Authenticated (own memberships only) | `401` |
| `POST` | `/api/boards` | `{ name }` | `201` `{ board }` (creator added as `owner`) | Authenticated | `400` validation, `401` |
| `GET` | `/api/boards/:boardId` | — | `200` `{ board, my_role, members }` | `owner`, `editor`, `viewer` | `401`, `404` (non-member) |
| `PATCH` | `/api/boards/:boardId` | `{ name }` | `200` `{ board }` | `owner` | `400`, `401`, `403`, `404` |
| `DELETE` | `/api/boards/:boardId` | — | `200` `{ message: "Board deleted." }` | `owner` | `401`, `403`, `404` |
| `GET` | `/api/boards/:boardId/members` | — | `200` `{ members: [{ user_id, name, email, role, created_at }] }` | `owner`, `editor`, `viewer` | `401`, `404` |
| `POST` | `/api/boards/:boardId/members` | `{ email, role }` (`owner` \| `editor` \| `viewer`) | `201` `{ member }` | `owner` | `400` invalid role, `401`, `403`, `404` user/board not found, `409` already member |
| `PATCH` | `/api/boards/:boardId/members/:userId` | `{ role }` (`owner` \| `editor` \| `viewer`) | `200` `{ member }` | `owner` | `400` cannot downgrade last owner, `401`, `403`, `404` |
| `DELETE` | `/api/boards/:boardId/members/:userId` | — | `200` `{ message: "Member removed." }` | `owner` (only owner removes members; last owner protected) | `400`, `401`, `403`, `404` |

### Tasks *(Phase 3, extended in Phase 6 & Phase 7)*

| Method | URL | Request (Body / Query) | Response (Success) | Allowed Roles | Error Codes |
|---|---|---|---|---|---|
| `GET` | `/api/boards/:boardId/tasks` | *Ph 3:* optional `status`. *Ph 7:* `?q=&status=&priority=&assignee_id=&overdue=&sort_by=&sort_dir=&page=1&per_page=100` | `200` `{ items: [Task], pagination: { page, per_page, total, total_pages } }` | `owner`, `editor`, `viewer` | `400` invalid filter/sort, `401`, `403`, `404` |
| `POST` | `/api/boards/:boardId/tasks` | `{ title, description?, status?, priority?, due_date?, assignee_id?, tags? }` | `201` `{ task }` (`version: 1`, appended `position`) | `owner`, `editor` | `400` invalid fields or assignee not on board, `401`, `403`, `404` |
| `GET` | `/api/boards/:boardId/tasks/:taskId` | — | `200` `{ task }` | `owner`, `editor`, `viewer` | `401`, `403`, `404` |
| `PATCH` | `/api/boards/:boardId/tasks/:taskId` | `{ version, title?, description?, status?, priority?, due_date?, assignee_id?, tags? }` | `200` `{ task }` (`version` incremented) | `owner`, `editor` | `400`, `401`, `403`, `404`, `409` version conflict |
| `PATCH` | `/api/boards/:boardId/tasks/:taskId/move` *(Ph 6)* | `{ status, position, version }` | `200` `{ task, affected_positions }` | `owner`, `editor` | `400`, `401`, `403`, `404`, `409` version conflict |
| `DELETE` | `/api/boards/:boardId/tasks/:taskId` | — | `200` `{ message: "Task deleted", id }` | `owner`, `editor` | `401`, `403`, `404` |

### Comments, Activity Log & Dashboard Analytics *(Phase 7)*

| Method | URL | Request (Body / Query) | Response (Success) | Allowed Roles | Error Codes |
|---|---|---|---|---|---|
| `GET` | `/api/boards/:boardId/tasks/:taskId/comments` | — | `200` `{ comments: [{ id, task_id, author, body, created_at }] }` | `owner`, `editor`, `viewer` | `401`, `403`, `404` |
| `POST` | `/api/boards/:boardId/tasks/:taskId/comments` | `{ body }` | `201` `{ comment }` | `owner`, `editor` | `400` empty/too long, `401`, `403`, `404` |
| `DELETE` | `/api/boards/:boardId/tasks/:taskId/comments/:commentId` | — | `200` `{ message: "Comment deleted", id }` | `owner`, or `editor` who authored comment | `401`, `403`, `404` |
| `GET` | `/api/boards/:boardId/tasks/:taskId/activity` | `?page=1&per_page=30` | `200` `{ items: [{ id, action, actor, details, created_at }], pagination }` | `owner`, `editor`, `viewer` | `401`, `403`, `404` |
| `GET` | `/api/boards/:boardId/analytics` | — | `200` `{ total_tasks, completed_tasks, completion_percentage, overdue_count, by_status, by_priority }` | `owner`, `editor`, `viewer` | `401`, `403`, `404` |

---

## 4. Socket.IO Events *(Phase 6 & Phase 7)*

**Architecture Note**: All task/board mutations happen over the validated **REST API** first. After the database commit succeeds, the server pushes updates to everyone in room `board:<board_id>`.

| Event Name | Direction | Payload | Permission Check |
|---|---|---|---|
| `connect` | Client → Server | Handshake carries `HttpOnly` JWT cookie (`withCredentials: true`) | Validate `Origin` header against `CORS_ORIGINS`; decode & verify JWT signature, expiry, and `token_blocklist`; verify user exists; join personal room `user:<user_id>`. Reject connection (`return False`) if invalid. |
| `disconnect` | Client → Server | — | Built-in cleanup; Flask-SocketIO removes SID from all rooms. |
| `join_board` | Client → Server | `{ board_id }` | Verify authenticated `sid` user + query `BoardMember(board_id, user_id)`. On success: `join_room(f"board:{board_id}")` and emit `board:joined`. Else emit `socket:error`. |
| `leave_board` | Client → Server | `{ board_id }` | Authenticated user leaves `board:<board_id>`. |
| `board:joined` | Server → Client | `{ board_id, role }` | Sent only to requesting `sid` after membership check passes. |
| `socket:error` | Server → Client | `{ code, message }` | Sent only to requesting `sid`. |
| `task:created` | Server → Room (`board:<id>`) | `{ task, actor_id }` | Triggered only after `POST /tasks` passes `owner`/`editor` check & DB commit. |
| `task:updated` | Server → Room (`board:<id>`) | `{ task, actor_id }` | Triggered only after `PATCH /tasks/:id` passes `owner`/`editor` + `version` check & commit. |
| `task:moved` | Server → Room (`board:<id>`) | `{ task, affected_positions, actor_id }` | Triggered only after `PATCH /tasks/:id/move` passes `owner`/`editor` + `version` check & commit. |
| `task:deleted` | Server → Room (`board:<id>`) | `{ board_id, task_id, actor_id }` | Triggered only after `DELETE /tasks/:id` passes `owner`/`editor` check & commit. |
| `board:updated` | Server → Room (`board:<id>`) | `{ board }` | Triggered only after `PATCH /boards/:id` passes `owner` check. |
| `board:deleted` | Server → Room (`board:<id>`) | `{ board_id }` | Triggered after `DELETE /boards/:id` (`owner`); server closes room. |
| `member:updated` | Server → Room (`board:<id>`) | `{ board_id, action, member }` | Triggered after `POST`/`PATCH`/`DELETE` on `/members` (`owner` only). |
| `board:access_revoked` | Server → Room (`user:<targetId>`) | `{ board_id }` | When a member is removed, server notifies them directly and ejects their SIDs from `board:<board_id>`. |
| `comment:created` *(Ph 7)* | Server → Room (`board:<id>`) | `{ task_id, comment }` | Triggered after `POST /comments` (`owner`/`editor`). |
| `comment:deleted` *(Ph 7)* | Server → Room (`board:<id>`) | `{ task_id, comment_id }` | Triggered after `DELETE /comments/:id` (`owner` or author). |

---

## 5. Pages and React Components

### Routes & Pages

| Route | Page Component | Purpose | Phase |
|---|---|---|---|
| `/login` | `LoginPage` | Email/password login form, validation errors, rate-limit feedback | Ph 2 |
| `/register` | `RegisterPage` | Name/email/password signup form | Ph 2 |
| `/` or `/boards` | `BoardsPage` | Responsive grid of user's boards with role badges (`owner`/`editor`/`viewer`), Create/Rename/Delete board modals, empty & loading states | Ph 4 |
| `/boards/:boardId` | `BoardWorkspacePage` | Board header (rename, members button, connection pill in Ph 6, view switcher in Ph 7), Kanban board (Ph 4/6), List view (Ph 7), Dashboard tab (Ph 7) | Ph 4–7 |
| `*` | `NotFoundPage` | Clean 404 screen with link back to `/boards` | Ph 4 |

### Responsive Design & UX States

- **At `360px`–`767px`**: Navbar collapses actions cleanly; Kanban shows horizontal snap-scroll columns or mobile status tabs so cards never squish; buttons & dropdowns maintain ≥44px tap targets.
- **At `768px+` (Tablet/Desktop)**: 2-to-4 column Kanban grid, wide filter bar, Recharts two-column dashboard layout.
- **Required UI States**: Loading skeletons/spinners, empty states, error banners with Retry + `409 Conflict` prompt, toast notifications, and accessible `<select aria-label="Task status">` dropdown on every `TaskCard`.

---

## 6. Security Risks & Mitigations

| Risk | How It Could Happen | How We Handle It |
|---|---|---|
| **XSS Token Theft** | Malicious script reads JWT from `localStorage`. | JWT stored only in `HttpOnly`, `SameSite=Lax`, `Secure` (prod) cookies; React auto-escapes JSX; response security headers. |
| **CSRF Attacks** | Third-party site triggers `POST`/`PATCH`/`DELETE` using victim's cookies. | `JWT_COOKIE_CSRF_PROTECT = True` double-submit cookie + Axios `X-CSRF-TOKEN` header + `SameSite=Lax` + strict CORS origin allowlist. |
| **Brute-Force / Credential Stuffing** | Automated bots spam `/login` or `/register`. | `Flask-Limiter` per-IP limits on `/login` & `/register`; salted password hashing; generic login error message. |
| **Broken Access Control / IDOR** | User accesses `/api/boards/99` or a `viewer` hits `POST /tasks`. | Central `require_board_role(board_id, allowed_roles)` check on **every** REST route; queries scope `Task.board_id == board_id`. |
| **Cross-Site WebSocket Hijacking & Unauthorized Room Join** | Another site opens a WebSocket using cookies, or user joins a private board room. | Server verifies `Origin` header + `HttpOnly` JWT cookie + `token_blocklist` in `connect`; `join_board` queries `BoardMember` before `join_room()`. |
| **Stale Socket Session After Member Removal** | Owner removes a member while their browser tab is still open. | Server emits `board:access_revoked` to `user:<id>` and ejects that user's active socket sessions from `board:<id>`. |
| **Lost Updates / Race Conditions** | Two editors modify or drag the same task simultaneously. | Task `version` column checked on every `PATCH` and `/move` (`409 Conflict` if stale); `position` shifts run inside a single DB transaction. |
| **SQL Injection & Data/Stack Trace Leaks** | Raw SQL concatenation, invalid inputs, debug tracebacks, or returning `password_hash`. | SQLAlchemy ORM parameterized queries only; strict validators; explicit `to_dict()` field whitelists; global JSON error handlers (`DEBUG=False` in prod). |
| **Secret Exposure** | Committing `.env`, Neon URL, or `JWT_SECRET_KEY`. | `.env` in `.gitignore`, `.env.example` placeholders only; production config raises `RuntimeError` if required env vars are missing. |

---

## 7. 8-Phase Build Order

1. **Phase 1 — Foundation**: Repo files (`.gitignore`, `.gitattributes`, `.env.example`), Flask app factory (`create_app()`), config (`DATABASE_URL` normalization + `pool_pre_ping`), extensions, Blueprints, `GET /api/health` returning `{"status":"ok"}`, all 6 core SQLAlchemy models + first Alembic migration, `run.py` + `wsgi.py`, React + Vite + Tailwind + Axios with `/api` & `/socket.io` (`ws: true`) proxy, `pytest` + Vite build verification.
2. **Phase 2 — Auth**: `TokenBlocklist` migration, Werkzeug password hashing (min 8 chars, letters + numbers), `/api/auth/register`, `/login`, `/logout`, `/me`, single 24-hour HttpOnly JWT access cookie (`max_age=86400` matching `JWT_ACCESS_TOKEN_EXPIRES`) with no refresh token, CSRF protection, `Flask-Limiter`, `AuthContext`, `LoginPage`, `RegisterPage`, `ProtectedRoute`.
3. **Phase 3 — Boards & Tasks API**: `permission_service.py` (`owner`/`editor`/`viewer`; non-members receive `404`, viewers writing receive `403`), Boards CRUD, member invites by email + role updates/removals (owner-only removal, last owner protected), Tasks CRUD, move/reorder, filtering/sorting/pagination, `version` optimistic locking (`409` with latest task) and board-member `assignee_id` checks.
4. **Phase 4 — Responsive React UI**: `ToastContext`, loading skeletons/empty/error states, `BoardsPage`, `BoardWorkspacePage` 4-column responsive Kanban (`360px` horizontal swipe to desktop grid), accessible `<select>` status dropdown, full-screen mobile `TaskFormPanel` (`409` recovery), `MembersModal`, `NotFoundPage`.
5. **Phase 5 — First Production Deployment**: Flask SPA serving `frontend/dist`, multi-stage `Dockerfile`, `.dockerignore`, LF `render-start.sh`, single Render instance (1 Gunicorn worker, threaded, no Redis) + Neon PostgreSQL deployment. **Phases 1–5 work completely without Phases 6–8.**
6. **Phase 6 — Drag-and-Drop & Real-Time**: `@dnd-kit` drag-and-drop (across and within columns) + `PATCH .../move` endpoint, `Flask-SocketIO` (`async_mode="threading"`) + `simple-websocket`, `board:<id>` rooms, live sync across tabs (REST for writes, Socket.IO for rooms and broadcasts), socket tests.
7. **Phase 7 — Optional Extras**: Comments CRUD, per-task activity log, list view with search/filters/sort/pagination, analytics endpoint + Recharts dashboard, dark mode toggle.
8. **Phase 8 — Testing, Security & CI**: Backend security & regression `pytest` suite, security headers audit, GitHub Actions CI running `pytest` and the frontend Vite build check (skipping Vitest and React Testing Library).

---

## 8. Confirmed Decisions

- **JWT Session**: Single 24-hour `HttpOnly` access cookie (`JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)` and `max_age=86400` on `set_access_cookies`), no refresh token.
- **Real-Time Architecture**: REST API for all writes; Socket.IO strictly for joining/leaving `board:<id>` rooms and server broadcasts.
- **Database IDs & Ordering**: Auto-incrementing integer primary keys; same-column and cross-column task reordering via `position`.
- **Member Removal & Passwords**: Only board `owner`s remove members (last owner protected); passwords require at least 8 characters with letters and numbers.
- **Deployment & Testing**: One Render instance with one threaded Gunicorn worker (no Redis); Phase 8 uses `pytest` + Vite build check (skipping Vitest).
