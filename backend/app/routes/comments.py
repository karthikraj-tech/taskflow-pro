from flask import Blueprint, g, jsonify

from app.services.comment_service import create_comment, delete_comment, list_comments
from app.services.permission_service import require_board_role
from app.sockets import emit_board_event
from app.utils.validators import require_json_body

comments_bp = Blueprint(
    "comments",
    __name__,
    url_prefix="/api/boards/<int:board_id>/tasks/<int:task_id>/comments",
)


@comments_bp.get("")
@require_board_role("owner", "editor", "viewer")
def get_comments(board_id: int, task_id: int):
    """List comments for a board task."""
    return jsonify({"comments": list_comments(board_id, task_id)}), 200


@comments_bp.post("")
@require_board_role("owner", "editor")
def post_comment(board_id: int, task_id: int):
    """Create a comment on a task and broadcast after commit."""
    data = require_json_body()
    comment = create_comment(
        board_id=board_id,
        task_id=task_id,
        author_id=g.current_user.id,
        raw_body=data.get("body"),
    )
    emit_board_event(
        board_id,
        "comment:created",
        {
            "board_id": board_id,
            "task_id": task_id,
            "comment": comment,
            "actor_id": g.current_user.id,
        },
    )
    return jsonify({"comment": comment}), 201


@comments_bp.delete("/<int:comment_id>")
@require_board_role("owner", "editor")
def remove_comment(board_id: int, task_id: int, comment_id: int):
    """Delete a comment (author or board owner only) and broadcast after commit."""
    delete_comment(
        board_id=board_id,
        task_id=task_id,
        comment_id=comment_id,
        caller_id=g.current_user.id,
        caller_role=g.current_membership.role,
    )
    emit_board_event(
        board_id,
        "comment:deleted",
        {
            "board_id": board_id,
            "task_id": task_id,
            "comment_id": comment_id,
            "actor_id": g.current_user.id,
        },
    )
    return jsonify({"message": "Comment deleted.", "id": comment_id}), 200
