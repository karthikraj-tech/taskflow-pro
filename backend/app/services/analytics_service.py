from sqlalchemy import case, func

from app.extensions import db
from app.models.task import Task
from app.models.user import utc_now
from app.utils.validators import TASK_PRIORITIES, TASK_STATUSES


def get_board_analytics(board_id: int, user_id: int) -> dict:
    """Calculate board analytics and current user's assigned tasks on the server."""
    status_rows = (
        db.session.query(Task.status, func.count(Task.id))
        .filter(Task.board_id == board_id)
        .group_by(Task.status)
        .all()
    )
    by_status = {status: 0 for status in TASK_STATUSES}
    for status, count in status_rows:
        if status in by_status:
            by_status[status] = count

    priority_rows = (
        db.session.query(Task.priority, func.count(Task.id))
        .filter(Task.board_id == board_id)
        .group_by(Task.priority)
        .all()
    )
    by_priority = {priority: 0 for priority in TASK_PRIORITIES}
    for priority, count in priority_rows:
        if priority in by_priority:
            by_priority[priority] = count

    total_tasks = sum(by_status.values())
    completed_tasks = by_status["done"]
    completion_percentage = (
        round((completed_tasks / total_tasks) * 100, 1) if total_tasks > 0 else 0.0
    )

    now = utc_now()
    overdue_count = (
        db.session.query(func.count(Task.id))
        .filter(
            Task.board_id == board_id,
            Task.due_date.isnot(None),
            Task.due_date < now,
            Task.status != "done",
        )
        .scalar()
        or 0
    )

    open_first = case((Task.status == "done", 1), else_=0)
    my_assigned = (
        Task.query.filter(Task.board_id == board_id, Task.assignee_id == user_id)
        .order_by(open_first.asc(), Task.due_date.asc().nullslast(), Task.position.asc(), Task.id.asc())
        .all()
    )

    return {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_percentage": completion_percentage,
        "overdue_count": overdue_count,
        "by_status": by_status,
        "by_priority": by_priority,
        "my_assigned_count": len(my_assigned),
        "my_assigned_tasks": [t.to_dict() for t in my_assigned],
    }
