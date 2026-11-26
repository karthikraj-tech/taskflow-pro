from flask import Blueprint, g, jsonify

from app.services.analytics_service import get_board_analytics
from app.services.permission_service import require_board_role

analytics_bp = Blueprint(
    "analytics",
    __name__,
    url_prefix="/api/boards/<int:board_id>/analytics",
)


@analytics_bp.get("")
@require_board_role("owner", "editor", "viewer")
def get_analytics(board_id: int):
    """Return server-computed dashboard metrics and caller's assigned tasks."""
    return jsonify(get_board_analytics(board_id, g.current_user.id)), 200
