from functools import wraps
from flask import g
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.board import Board, BoardMember
from app.models.user import User
from app.utils.errors import ApiError


def get_board_and_membership_or_404(board_id: int, user_id: int) -> tuple[Board, BoardMember]:
    """
    Fetch the board and the caller's membership.
    Returns 404 when either does not exist so non-members cannot probe board IDs.
    """
    board = db.session.get(Board, board_id)
    if not board:
        raise ApiError("Board not found.", 404, "BOARD_NOT_FOUND")

    membership = BoardMember.query.filter_by(board_id=board_id, user_id=user_id).first()
    if not membership:
        raise ApiError("Board not found.", 404, "BOARD_NOT_FOUND")

    return board, membership


def require_board_role(*allowed_roles: str):
    """
    Reusable decorator verifying JWT auth, board membership (404 if non-member),
    and board role authorization (403 if insufficient role).
    """

    def decorator(fn):
        @wraps(fn)
        @jwt_required()
        def wrapper(*args, **kwargs):
            user_id = int(get_jwt_identity())
            user = db.session.get(User, user_id)
            if not user:
                raise ApiError("User account not found.", 401, "UNAUTHORIZED")

            board_id = kwargs.get("board_id")
            if board_id is None:
                raise ApiError("Board ID is required.", 400, "VALIDATION_ERROR")

            board, membership = get_board_and_membership_or_404(board_id, user_id)
            if allowed_roles and membership.role not in allowed_roles:
                raise ApiError(
                    "You do not have permission to perform this action.",
                    403,
                    "FORBIDDEN",
                )

            g.current_user = user
            g.current_board = board
            g.current_membership = membership
            return fn(*args, **kwargs)

        return wrapper

    return decorator
