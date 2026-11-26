from flask import Blueprint, jsonify, request

from app.services.activity_service import list_task_activities
from app.services.permission_service import require_board_role
from app.services.task_service import get_task_in_board_or_404

activity_bp = Blueprint(
    "activity",
    __name__,
    url_prefix="/api/boards/<int:board_id>/tasks/<int:task_id>/activity",
)


@activity_bp.get("")
@require_board_role("owner", "editor", "viewer")
def get_task_activity(board_id: int, task_id: int):
    """List chronological activity entries for a task."""
    get_task_in_board_or_404(board_id, task_id)
    return jsonify(list_task_activities(task_id, request.args)), 200
