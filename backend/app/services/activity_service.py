import math

from app.extensions import db
from app.models.activity import Activity
from app.utils.errors import ApiError


def record_activity(
    board_id: int,
    task_id: int,
    actor_id: int | None,
    action: str,
    details: dict | None = None,
) -> Activity:
    """Stage an Activity row inside the active DB transaction."""
    entry = Activity(
        board_id=board_id,
        task_id=task_id,
        actor_id=actor_id,
        action=action,
        details=details or {},
    )
    db.session.add(entry)
    return entry


def list_task_activities(task_id: int, query_args) -> dict:
    """Return paginated activity log entries for a task, newest first."""
    try:
        page = int(query_args.get("page", 1))
        per_page = int(query_args.get("per_page", 30))
    except ValueError:
        raise ApiError("page and per_page must be integers.", 400, "VALIDATION_ERROR")

    if page < 1:
        raise ApiError("page must be >= 1.", 400, "VALIDATION_ERROR")
    if per_page < 1 or per_page > 100:
        raise ApiError("per_page must be between 1 and 100.", 400, "VALIDATION_ERROR")

    query = Activity.query.filter_by(task_id=task_id).order_by(
        Activity.created_at.desc(), Activity.id.desc()
    )
    total = query.count()
    total_pages = math.ceil(total / per_page) if total > 0 else 1
    items = query.offset((page - 1) * per_page).limit(per_page).all()

    return {
        "items": [item.to_dict() for item in items],
        "pagination": {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": total_pages,
        },
    }
