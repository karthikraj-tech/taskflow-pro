# TaskFlow Pro — REST API Documentation (Phases 1–3)

All endpoints live under `/api`.

## Authentication, Cookies & CSRF

- **Auth mechanism**: JWT stored in an `HttpOnly` cookie (`access_token_cookie`, `SameSite=Lax`, `Secure=true` in production).
- **CSRF protection**: On login/register, Flask also sets a readable cookie `csrf_access_token`. Every state-changing request (`POST`, `PUT`, `PATCH`, `DELETE`) that uses cookie authentication **must** include the header:
  ```http
  X-CSRF-TOKEN: <value of csrf_access_token cookie>
  ```
- **Error format**: Every error response uses a consistent JSON shape without stack traces:
  ```json
  {
    "error": {
      "code": "VALIDATION_ERROR",
      "message": "Human-readable explanation"
    }
  }
  ```
- **Board authorization rules**:
  - Unauthenticated requests return `401 Unauthorized`.
  - Users who are **not members** of `:boardId` (or if `:boardId` does not exist) receive **`404 Not Found`** so board IDs are never leaked.
  - Cross-board task access (e.g. requesting Board B's `:taskId` under Board A's URL) also returns **`404 Not Found`**.
  - Board members whose role lacks permission (e.g. a `viewer` trying to create/edit/move/delete a task, or an `editor` trying to rename/delete a board or manage members) receive **`403 Forbidden`**.

---

## Health

### `GET /api/health`
- **Auth**: Public
- **Response (`200`)**:
  ```json
  { "status": "ok" }
  ```

---

## Authentication (`/api/auth`)

### `POST /api/auth/register` *(Rate limit: 5/min)*
- **Request**:
  ```json
  { "email": "alice@example.com", "name": "Alice", "password": "Password123" }
  ```
  *(Emails are trimmed & lowercased; passwords require ≥8 characters with at least one letter and one number.)*
- **Response (`201`)**: `{ "user": { id, email, name, created_at, updated_at } }` + sets `access_token_cookie` & `csrf_access_token`.
- **Errors**: `400 VALIDATION_ERROR`, `409 EMAIL_EXISTS`, `429 TOO_MANY_REQUESTS`.

### `POST /api/auth/login` *(Rate limit: 5/min)*
- **Request**: `{ "email": "alice@example.com", "password": "Password123" }`
- **Response (`200`)**: `{ "user": { ... } }` + sets auth & CSRF cookies.
- **Errors**: `400 VALIDATION_ERROR`, `401 INVALID_CREDENTIALS`, `429 TOO_MANY_REQUESTS`.

### `POST /api/auth/logout`
- **Headers**: `X-CSRF-TOKEN`
- **Response (`200`)**: `{ "message": "Logged out successfully." }` (revokes token `jti` in `token_blocklist` and clears cookies).
- **Errors**: `401 UNAUTHORIZED`, `401 CSRF_ERROR`.

### `GET /api/auth/me`
- **Response (`200`)**: `{ "user": { id, email, name, created_at, updated_at } }`
- **Errors**: `401 UNAUTHORIZED` / `TOKEN_EXPIRED` / `TOKEN_REVOKED`.

---

## Boards & Members (`/api/boards`)

### `GET /api/boards`
- **Allowed**: Any authenticated user (returns only boards they belong to).
- **Response (`200`)**:
  ```json
  {
    "boards": [
      {
        "id": 1,
        "name": "Week 2 Sprint",
        "owner_id": 1,
        "my_role": "owner",
        "member_count": 3,
        "task_count": 8,
        "created_at": "...",
        "updated_at": "..."
      }
    ]
  }
  ```

### `POST /api/boards`
- **Allowed**: Any authenticated user (creator becomes `owner`).
- **Headers**: `X-CSRF-TOKEN`
- **Request**: `{ "name": "Week 2 Sprint" }`
- **Response (`201`)**: `{ "board": { ... } }`
- **Errors**: `400 VALIDATION_ERROR`, `401`.

### `GET /api/boards/:boardId`
- **Allowed**: `owner`, `editor`, `viewer`
- **Response (`200`)**: `{ "board": { ... }, "my_role": "editor", "members": [ ... ] }`
- **Errors**: `401`, `404 BOARD_NOT_FOUND`.

### `PATCH /api/boards/:boardId`
- **Allowed**: `owner`
- **Headers**: `X-CSRF-TOKEN`
- **Request**: `{ "name": "Renamed Board" }`
- **Response (`200`)**: `{ "board": { ... } }`
- **Errors**: `400`, `401`, `403 FORBIDDEN`, `404 BOARD_NOT_FOUND`.

### `DELETE /api/boards/:boardId`
- **Allowed**: `owner`
- **Headers**: `X-CSRF-TOKEN`
- **Response (`200`)**: `{ "message": "Board deleted." }`
- **Errors**: `401`, `403 FORBIDDEN`, `404 BOARD_NOT_FOUND`.

### `GET /api/boards/:boardId/members`
- **Allowed**: `owner`, `editor`, `viewer`
- **Response (`200`)**:
  ```json
  {
    "members": [
      { "id": 1, "board_id": 1, "user_id": 1, "name": "Alice", "email": "alice@example.com", "role": "owner", "added_by": 1, "created_at": "..." }
    ]
  }
  ```

### `POST /api/boards/:boardId/members`
- **Allowed**: `owner`
- **Headers**: `X-CSRF-TOKEN`
- **Request**: `{ "email": "bob@example.com", "role": "editor" }` *(role: `owner` | `editor` | `viewer`, defaults to `viewer`)*
- **Response (`201`)**: `{ "member": { ... } }`
- **Errors**: `400 VALIDATION_ERROR`, `401`, `403 FORBIDDEN`, `404 BOARD_NOT_FOUND` / `USER_NOT_FOUND`, `409 ALREADY_MEMBER`.

### `PATCH /api/boards/:boardId/members/:userId`
- **Allowed**: `owner`
- **Headers**: `X-CSRF-TOKEN`
- **Request**: `{ "role": "viewer" }` *(last owner cannot be downgraded)*
- **Response (`200`)**: `{ "member": { ... } }`
- **Errors**: `400 LAST_OWNER_PROTECTED` / `VALIDATION_ERROR`, `401`, `403 FORBIDDEN`, `404 MEMBER_NOT_FOUND`.

### `DELETE /api/boards/:boardId/members/:userId`
- **Allowed**: `owner` *(last owner cannot be removed; removing a member unassigns their tasks on that board)*
- **Headers**: `X-CSRF-TOKEN`
- **Response (`200`)**: `{ "message": "Member removed." }`
- **Errors**: `400 LAST_OWNER_PROTECTED`, `401`, `403 FORBIDDEN`, `404 MEMBER_NOT_FOUND`.

---

## Tasks (`/api/boards/:boardId/tasks`)

### Task Fields & Enums
- `status`: `"todo"` | `"in_progress"` | `"review"` | `"done"`
- `priority`: `"low"` | `"medium"` | `"high"` | `"urgent"`
- `due_date`: ISO-8601 UTC string or `null`
- `assignee_id`: integer user ID (must be a member of `:boardId`) or `null`
- `tags`: list of up to 10 unique strings (1–30 chars each)
- `position`: 0-indexed integer within `(board_id, status)`
- `version`: positive integer incremented atomically on every update/move

### `GET /api/boards/:boardId/tasks`
- **Allowed**: `owner`, `editor`, `viewer`
- **Query Parameters**:
  - `q`: case-insensitive substring search across `title` and `description`
  - `status`: single or comma-separated statuses (e.g. `todo,in_progress`)
  - `priority`: single or comma-separated priorities (e.g. `high,urgent`)
  - `assignee_id`: integer user ID or `unassigned`
  - `overdue`: `true` (has `due_date < now` and `status != "done"`) or `false`
  - `sort_by`: `position` (default), `created_at`, `updated_at`, `due_date`, `priority`, `title`
  - `sort_dir`: `asc` (default) or `desc`
  - `page`: integer `>= 1` (default `1`)
  - `per_page`: integer `1..100` (default `50`)
- **Response (`200`)**:
  ```json
  {
    "items": [ { "id": 1, "board_id": 1, "title": "...", "status": "todo", "priority": "medium", "position": 0, "version": 1, "tags": [], "assignee": null } ],
    "pagination": { "page": 1, "per_page": 50, "total": 1, "total_pages": 1 }
  }
  ```

### `POST /api/boards/:boardId/tasks`
- **Allowed**: `owner`, `editor`
- **Headers**: `X-CSRF-TOKEN`
- **Request**: `{ "title": "Build API", "description": "...", "status": "todo", "priority": "high", "due_date": "2026-12-01T12:00:00Z", "assignee_id": 2, "tags": ["backend"] }`
- **Response (`201`)**: `{ "task": { ... } }`
- **Errors**: `400 VALIDATION_ERROR` / `INVALID_ASSIGNEE`, `401`, `403 FORBIDDEN`, `404 BOARD_NOT_FOUND`.

### `GET /api/boards/:boardId/tasks/:taskId`
- **Allowed**: `owner`, `editor`, `viewer`
- **Response (`200`)**: `{ "task": { ... } }`
- **Errors**: `401`, `404 BOARD_NOT_FOUND` / `TASK_NOT_FOUND` (including cross-board task IDs).

### `PATCH /api/boards/:boardId/tasks/:taskId`
- **Allowed**: `owner`, `editor`
- **Headers**: `X-CSRF-TOKEN`
- **Request**: Must include current `version` plus at least one editable field (`title`, `description`, `status`, `priority`, `due_date`, `assignee_id`, `tags`).
- **Response (`200`)**: `{ "task": { ... } }` (`version` incremented by `1`).
- **Conflict Response (`409 VERSION_CONFLICT`)**:
  ```json
  {
    "error": {
      "code": "VERSION_CONFLICT",
      "message": "Task was modified by another user. Refresh to see the latest version."
    },
    "task": { "id": 1, "version": 2, "...": "latest server state" }
  }
  ```

### `PATCH /api/boards/:boardId/tasks/:taskId/move`
- **Allowed**: `owner`, `editor`
- **Headers**: `X-CSRF-TOKEN`
- **Request**: `{ "status": "in_progress", "position": 0, "version": 2 }`
- **Response (`200`)**:
  ```json
  {
    "task": { "id": 1, "status": "in_progress", "position": 0, "version": 3 },
    "affected_positions": [ { "id": 1, "status": "in_progress", "position": 0 } ]
  }
  ```
- **Errors**: `400`, `401`, `403 FORBIDDEN`, `404`, `409 VERSION_CONFLICT` (includes latest `"task"`).

### `DELETE /api/boards/:boardId/tasks/:taskId`
- **Allowed**: `owner`, `editor`
- **Headers**: `X-CSRF-TOKEN`
- **Response (`200`)**: `{ "message": "Task deleted.", "id": 1 }`
- **Errors**: `401`, `403 FORBIDDEN`, `404`.

---

## Comments, Activity Log & Analytics *(Phase 7)*

### `GET /api/boards/:boardId/tasks/:taskId/comments`
- **Allowed**: `owner`, `editor`, `viewer`
- **Response (`200`)**: `{ "comments": [ { id, task_id, author_id, author, body, created_at, updated_at } ] }`
- **Errors**: `401`, `404`.

### `POST /api/boards/:boardId/tasks/:taskId/comments`
- **Allowed**: `owner`, `editor`
- **Headers**: `X-CSRF-TOKEN`
- **Request**: `{ "body": "Looks ready for review!" }` (1–2000 chars)
- **Response (`201`)**: `{ "comment": { ... } }` (also broadcasts `comment:created` to `board:<id>`).
- **Errors**: `400 VALIDATION_ERROR`, `401`, `403 FORBIDDEN`, `404`.

### `DELETE /api/boards/:boardId/tasks/:taskId/comments/:commentId`
- **Allowed**: `owner`, or `editor` who authored the comment
- **Headers**: `X-CSRF-TOKEN`
- **Response (`200`)**: `{ "message": "Comment deleted.", "id": 1 }` (also broadcasts `comment:deleted`).
- **Errors**: `401`, `403 FORBIDDEN`, `404 COMMENT_NOT_FOUND`.

### `GET /api/boards/:boardId/tasks/:taskId/activity`
- **Allowed**: `owner`, `editor`, `viewer`
- **Query Parameters**: `page` (default `1`), `per_page` (default `30`, max `100`)
- **Response (`200`)**: `{ "items": [ { id, board_id, task_id, actor_id, actor, action, details, created_at } ], "pagination": { ... } }`
- **Errors**: `400`, `401`, `404`.

### `GET /api/boards/:boardId/analytics`
- **Allowed**: `owner`, `editor`, `viewer`
- **Response (`200`)**:
  ```json
  {
    "total_tasks": 10,
    "completed_tasks": 4,
    "completion_percentage": 40.0,
    "overdue_count": 2,
    "by_status": { "todo": 3, "in_progress": 2, "review": 1, "done": 4 },
    "by_priority": { "low": 2, "medium": 4, "high": 3, "urgent": 1 },
    "my_assigned_count": 3,
    "my_assigned_tasks": [ ... ]
  }
  ```
