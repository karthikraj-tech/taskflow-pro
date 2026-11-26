from app.extensions import db
from app.models.comment import Comment
from app.services.activity_service import record_activity
from app.services.task_service import get_task_in_board_or_404
from app.utils.errors import ApiError
from app.utils.validators import validate_comment_body


def list_comments(board_id: int, task_id: int) -> list[dict]:
    """List comments for a task in chronological order."""
    get_task_in_board_or_404(board_id, task_id)
    comments = (
        Comment.query.filter_by(task_id=task_id)
        .order_by(Comment.created_at.asc(), Comment.id.asc())
        .all()
    )
    return [c.to_dict() for c in comments]


def create_comment(board_id: int, task_id: int, author_id: int, raw_body) -> dict:
    """Create a comment on a board task and log an activity entry."""
    get_task_in_board_or_404(board_id, task_id)
    body = validate_comment_body(raw_body)

    comment = Comment(task_id=task_id, author_id=author_id, body=body)
    db.session.add(comment)
    db.session.flush()

    record_activity(
        board_id=board_id,
        task_id=task_id,
        actor_id=author_id,
        action="comment_added",
        details={"comment_id": comment.id},
    )
    db.session.commit()
    return comment.to_dict()


def delete_comment(
    board_id: int,
    task_id: int,
    comment_id: int,
    caller_id: int,
    caller_role: str,
) -> None:
    """Delete a comment if the caller is the comment author or board owner."""
    get_task_in_board_or_404(board_id, task_id)
    comment = Comment.query.filter_by(id=comment_id, task_id=task_id).first()
    if not comment:
        raise ApiError("Comment not found.", 404, "COMMENT_NOT_FOUND")

    if caller_role != "owner" and comment.author_id != caller_id:
        raise ApiError(
            "Only the comment author or board owner can delete this comment.",
            403,
            "FORBIDDEN",
        )

    db.session.delete(comment)
    db.session.commit()
