import math
import sqlalchemy as sa
from sqlalchemy import case, func, or_

from app.extensions import db
from app.models.board import BoardMember
from app.models.task import Task
from app.models.user import User, format_utc, utc_now
from app.services.activity_service import record_activity
from app.utils.errors import ApiError
from app.utils.validators import (
    TASK_PRIORITIES,
    TASK_STATUSES,
    validate_due_date,
    validate_positive_int,
    validate_tags,
    validate_task_description,
    validate_task_priority,
    validate_task_status,
    validate_task_title,
)

SORT_COLUMNS = ("position", "created_at", "updated_at", "due_date", "priority", "title")


def _escape_like(term: str) -> str:
    """Escape SQL LIKE wildcard characters so user search text matches literally."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _ensure_assignee_is_board_member(board_id: int, assignee_id) -> int | None:
    """Verify assignee_id (if provided) belongs to the target board."""
    if assignee_id is None:
        return None
    if isinstance(assignee_id, bool) or not isinstance(assignee_id, int) or assignee_id <= 0:
        raise ApiError("assignee_id must be a positive integer or null.", 400, "VALIDATION_ERROR")

    membership = BoardMember.query.filter_by(board_id=board_id, user_id=assignee_id).first()
    if not membership:
        raise ApiError(
            "Assignee must be a member of this board.",
            400,
            "INVALID_ASSIGNEE",
        )
    return assignee_id


def get_task_in_board_or_404(board_id: int, task_id: int) -> Task:
    """Fetch a task strictly scoped to board_id (returns 404 for cross-board IDs)."""
    task = Task.query.filter_by(id=task_id, board_id=board_id).first()
    if not task:
        raise ApiError("Task not found.", 404, "TASK_NOT_FOUND")
    return task


def _next_column_position(board_id: int, status: str) -> int:
    max_pos = (
        db.session.query(func.max(Task.position))
        .filter(Task.board_id == board_id, Task.status == status)
        .scalar()
    )
    return 0 if max_pos is None else max_pos + 1


def list_tasks(board_id: int, query_args) -> dict:
    """Query tasks in a board with filtering, sorting, and pagination."""
    query = Task.query.filter(Task.board_id == board_id)

    # Search filter (q)
    raw_q = query_args.get("q", "").strip()
    if raw_q:
        pattern = f"%{_escape_like(raw_q)}%"
        query = query.filter(
            or_(
                Task.title.ilike(pattern, escape="\\"),
                Task.description.ilike(pattern, escape="\\"),
            )
        )

    # Status filter (supports comma-separated values)
    raw_status = query_args.get("status", "").strip()
    if raw_status:
        statuses = [s.strip() for s in raw_status.split(",") if s.strip()]
        if not statuses or any(s not in TASK_STATUSES for s in statuses):
            raise ApiError(
                f"Invalid status filter. Allowed: {', '.join(TASK_STATUSES)}.",
                400,
                "VALIDATION_ERROR",
            )
        query = query.filter(Task.status.in_(statuses))

    # Priority filter (supports comma-separated values)
    raw_priority = query_args.get("priority", "").strip()
    if raw_priority:
        priorities = [p.strip() for p in raw_priority.split(",") if p.strip()]
        if not priorities or any(p not in TASK_PRIORITIES for p in priorities):
            raise ApiError(
                f"Invalid priority filter. Allowed: {', '.join(TASK_PRIORITIES)}.",
                400,
                "VALIDATION_ERROR",
            )
        query = query.filter(Task.priority.in_(priorities))

    # Assignee filter (user ID or "unassigned")
    raw_assignee = query_args.get("assignee_id", "").strip()
    if raw_assignee:
        if raw_assignee.lower() == "unassigned":
            query = query.filter(Task.assignee_id.is_(None))
        else:
            try:
                assignee_id = int(raw_assignee)
                if assignee_id <= 0:
                    raise ValueError
            except ValueError:
                raise ApiError(
                    "assignee_id filter must be a positive integer or 'unassigned'.",
                    400,
                    "VALIDATION_ERROR",
                )
            query = query.filter(Task.assignee_id == assignee_id)

    # Overdue filter ("true" or "false")
    raw_overdue = query_args.get("overdue", "").strip().lower()
    if raw_overdue:
        now = utc_now()
        if raw_overdue == "true":
            query = query.filter(
                Task.due_date.isnot(None),
                Task.due_date < now,
                Task.status != "done",
            )
        elif raw_overdue == "false":
            query = query.filter(
                or_(
                    Task.due_date.is_(None),
                    Task.due_date >= now,
                    Task.status == "done",
                )
            )
        else:
            raise ApiError("overdue filter must be 'true' or 'false'.", 400, "VALIDATION_ERROR")

    # Sorting
    sort_by = query_args.get("sort_by", "position").strip() or "position"
    sort_dir = query_args.get("sort_dir", "asc").strip().lower() or "asc"
    if sort_by not in SORT_COLUMNS:
        raise ApiError(
            f"sort_by must be one of: {', '.join(SORT_COLUMNS)}.",
            400,
            "VALIDATION_ERROR",
        )
    if sort_dir not in ("asc", "desc"):
        raise ApiError("sort_dir must be 'asc' or 'desc'.", 400, "VALIDATION_ERROR")

    is_desc = sort_dir == "desc"
    if sort_by == "priority":
        priority_rank = case(
            (Task.priority == "low", 1),
            (Task.priority == "medium", 2),
            (Task.priority == "high", 3),
            (Task.priority == "urgent", 4),
            else_=0,
        )
        primary_order = priority_rank.desc() if is_desc else priority_rank.asc()
    elif sort_by == "due_date":
        col = Task.due_date.desc() if is_desc else Task.due_date.asc()
        primary_order = col.nullslast()
    elif sort_by == "title":
        col = func.lower(Task.title)
        primary_order = col.desc() if is_desc else col.asc()
    else:
        col = getattr(Task, sort_by)
        primary_order = col.desc() if is_desc else col.asc()

    query = query.order_by(primary_order, Task.position.asc(), Task.id.asc())

    # Pagination
    try:
        page = int(query_args.get("page", 1))
        per_page = int(query_args.get("per_page", 50))
    except ValueError:
        raise ApiError("page and per_page must be integers.", 400, "VALIDATION_ERROR")

    if page < 1:
        raise ApiError("page must be >= 1.", 400, "VALIDATION_ERROR")
    if per_page < 1 or per_page > 100:
        raise ApiError("per_page must be between 1 and 100.", 400, "VALIDATION_ERROR")

    total = query.count()
    total_pages = math.ceil(total / per_page) if total > 0 else 1
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    return {
        "items": [task.to_dict() for task in items],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": total_pages,
        },
    }


def create_task(board_id: int, user_id: int, data: dict) -> dict:
    """Create a new task at the end of its status column and record activity."""
    title = validate_task_title(data.get("title"))
    description = validate_task_description(data.get("description"))
    status = validate_task_status(data.get("status", "todo"))
    priority = validate_task_priority(data.get("priority", "medium"))
    due_date = validate_due_date(data.get("due_date"))
    assignee_id = _ensure_assignee_is_board_member(board_id, data.get("assignee_id"))
    tags = validate_tags(data.get("tags"))

    position = _next_column_position(board_id, status)
    task = Task(
        board_id=board_id,
        title=title,
        description=description,
        status=status,
        priority=priority,
        due_date=due_date,
        assignee_id=assignee_id,
        created_by=user_id,
        tags=tags,
        position=position,
        version=1,
    )
    db.session.add(task)
    db.session.flush()
    record_activity(
        board_id=board_id,
        task_id=task.id,
        actor_id=user_id,
        action="task_created",
        details={"title": task.title, "status": task.status, "priority": task.priority},
    )
    db.session.commit()
    return task.to_dict()


def _raise_version_conflict(board_id: int, task_id: int) -> None:
    db.session.rollback()
    db.session.expire_all()
    latest = Task.query.filter_by(id=task_id, board_id=board_id).first()
    if not latest:
        raise ApiError("Task not found.", 404, "TASK_NOT_FOUND")
    raise ApiError(
        "Task was modified by another user. Refresh to see the latest version.",
        409,
        "VERSION_CONFLICT",
        extra={"task": latest.to_dict()},
    )


def update_task(
    board_id: int,
    task_id: int,
    data: dict,
    user_id: int | None = None,
) -> dict:
    """Update task fields with atomic optimistic version checking and activity logging."""
    client_version = validate_positive_int(data.get("version"), "version", min_value=1)
    task = get_task_in_board_or_404(board_id, task_id)

    old_snapshot = {
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "due_date": format_utc(task.due_date),
        "assignee_id": task.assignee_id,
        "tags": list(task.tags or []),
    }

    updates: dict = {}
    if "title" in data:
        updates["title"] = validate_task_title(data["title"])
    if "description" in data:
        updates["description"] = validate_task_description(data["description"])
    if "priority" in data:
        updates["priority"] = validate_task_priority(data["priority"])
    if "due_date" in data:
        updates["due_date"] = validate_due_date(data["due_date"])
    if "assignee_id" in data:
        updates["assignee_id"] = _ensure_assignee_is_board_member(board_id, data["assignee_id"])
    if "tags" in data:
        updates["tags"] = validate_tags(data["tags"])

    new_status = validate_task_status(data["status"]) if "status" in data else task.status
    status_changed = new_status != task.status
    if status_changed:
        updates["status"] = new_status
        updates["position"] = _next_column_position(board_id, new_status)

    if not updates:
        raise ApiError("No editable task fields were provided.", 400, "VALIDATION_ERROR")

    old_status = task.status
    old_position = task.position
    updates["updated_at"] = utc_now()

    stmt = (
        sa.update(Task)
        .where(
            Task.id == task_id,
            Task.board_id == board_id,
            Task.version == client_version,
        )
        .values(**updates, version=Task.version + 1)
    )
    result = db.session.execute(stmt)
    if result.rowcount == 0:
        _raise_version_conflict(board_id, task_id)

    if status_changed:
        db.session.execute(
            sa.update(Task)
            .where(
                Task.board_id == board_id,
                Task.status == old_status,
                Task.position > old_position,
            )
            .values(position=Task.position - 1)
        )

    if status_changed:
        record_activity(
            board_id,
            task_id,
            user_id,
            "status_changed",
            {"from": old_snapshot["status"], "to": new_status},
        )
    if "priority" in updates and updates["priority"] != old_snapshot["priority"]:
        record_activity(
            board_id,
            task_id,
            user_id,
            "priority_changed",
            {"from": old_snapshot["priority"], "to": updates["priority"]},
        )
    if "assignee_id" in updates and updates["assignee_id"] != old_snapshot["assignee_id"]:
        new_assignee_id = updates["assignee_id"]
        if new_assignee_id is None:
            record_activity(board_id, task_id, user_id, "unassigned", {})
        else:
            assignee_user = db.session.get(User, new_assignee_id)
            record_activity(
                board_id,
                task_id,
                user_id,
                "assigned",
                {
                    "assignee_id": new_assignee_id,
                    "assignee_name": assignee_user.name if assignee_user else None,
                },
            )
    if "due_date" in updates:
        new_due_iso = format_utc(updates["due_date"])
        if new_due_iso != old_snapshot["due_date"]:
            record_activity(
                board_id,
                task_id,
                user_id,
                "due_date_changed",
                {"from": old_snapshot["due_date"], "to": new_due_iso},
            )

    edited_fields = [
        f
        for f in ("title", "description", "tags")
        if f in updates and updates[f] != old_snapshot[f]
    ]
    if edited_fields:
        record_activity(board_id, task_id, user_id, "edited", {"fields": edited_fields})

    db.session.commit()
    db.session.expire_all()
    updated = get_task_in_board_or_404(board_id, task_id)
    return updated.to_dict()


def move_task(
    board_id: int,
    task_id: int,
    data: dict,
    user_id: int | None = None,
) -> dict:
    """Move a task within or across Kanban columns with atomic version checking."""
    client_version = validate_positive_int(data.get("version"), "version", min_value=1)
    new_status = validate_task_status(data.get("status"))
    requested_pos = validate_positive_int(data.get("position"), "position", min_value=0)

    task = get_task_in_board_or_404(board_id, task_id)
    old_status = task.status
    old_position = task.position

    if old_status == new_status:
        col_count = Task.query.filter_by(board_id=board_id, status=new_status).count()
        target_pos = min(requested_pos, max(0, col_count - 1))
    else:
        target_count = Task.query.filter_by(board_id=board_id, status=new_status).count()
        target_pos = min(requested_pos, target_count)

    # Atomic optimistic lock check and version bump before shifting siblings.
    stmt = (
        sa.update(Task)
        .where(
            Task.id == task_id,
            Task.board_id == board_id,
            Task.version == client_version,
        )
        .values(
            status=new_status,
            position=target_pos,
            version=Task.version + 1,
            updated_at=utc_now(),
        )
    )
    result = db.session.execute(stmt)
    if result.rowcount == 0:
        _raise_version_conflict(board_id, task_id)

    if old_status == new_status:
        if target_pos > old_position:
            db.session.execute(
                sa.update(Task)
                .where(
                    Task.board_id == board_id,
                    Task.status == old_status,
                    Task.id != task_id,
                    Task.position > old_position,
                    Task.position <= target_pos,
                )
                .values(position=Task.position - 1)
            )
        elif target_pos < old_position:
            db.session.execute(
                sa.update(Task)
                .where(
                    Task.board_id == board_id,
                    Task.status == old_status,
                    Task.id != task_id,
                    Task.position >= target_pos,
                    Task.position < old_position,
                )
                .values(position=Task.position + 1)
            )
    else:
        db.session.execute(
            sa.update(Task)
            .where(
                Task.board_id == board_id,
                Task.status == old_status,
                Task.position > old_position,
            )
            .values(position=Task.position - 1)
        )
        db.session.execute(
            sa.update(Task)
            .where(
                Task.board_id == board_id,
                Task.status == new_status,
                Task.id != task_id,
                Task.position >= target_pos,
            )
            .values(position=Task.position + 1)
        )

    if old_status != new_status:
        record_activity(
            board_id,
            task_id,
            user_id,
            "status_changed",
            {"from": old_status, "to": new_status, "position": target_pos},
        )
    elif old_position != target_pos:
        record_activity(
            board_id,
            task_id,
            user_id,
            "task_moved",
            {"status": new_status, "from_position": old_position, "to_position": target_pos},
        )

    db.session.commit()
    db.session.expire_all()
    moved_task = get_task_in_board_or_404(board_id, task_id)
    affected = (
        Task.query.filter(
            Task.board_id == board_id,
            Task.status.in_({old_status, new_status}),
        )
        .order_by(Task.status.asc(), Task.position.asc(), Task.id.asc())
        .all()
    )
    return {
        "task": moved_task.to_dict(),
        "affected_positions": [
            {"id": t.id, "status": t.status, "position": t.position} for t in affected
        ],
    }


def delete_task(board_id: int, task_id: int) -> None:
    """Delete a task and close the position gap in its column."""
    task = get_task_in_board_or_404(board_id, task_id)
    old_status = task.status
    old_position = task.position

    db.session.delete(task)
    db.session.flush()
    db.session.execute(
        sa.update(Task)
        .where(
            Task.board_id == board_id,
            Task.status == old_status,
            Task.position > old_position,
        )
        .values(position=Task.position - 1)
    )
    db.session.commit()
