from sqlalchemy import func

from app.extensions import db
from app.models.board import Board, BoardMember
from app.models.task import Task
from app.models.user import User
from app.utils.errors import ApiError
from app.utils.validators import normalize_email


def list_boards_for_user(user_id: int) -> list[dict]:
    """Return all boards the user belongs to along with role, member, and task counts."""
    memberships = (
        BoardMember.query.filter_by(user_id=user_id)
        .join(Board, Board.id == BoardMember.board_id)
        .order_by(Board.updated_at.desc(), Board.id.desc())
        .all()
    )
    if not memberships:
        return []

    board_ids = [m.board_id for m in memberships]
    member_counts = dict(
        db.session.query(BoardMember.board_id, func.count(BoardMember.id))
        .filter(BoardMember.board_id.in_(board_ids))
        .group_by(BoardMember.board_id)
        .all()
    )
    task_counts = dict(
        db.session.query(Task.board_id, func.count(Task.id))
        .filter(Task.board_id.in_(board_ids))
        .group_by(Task.board_id)
        .all()
    )

    return [
        m.board.to_dict(
            my_role=m.role,
            member_count=member_counts.get(m.board_id, 0),
            task_count=task_counts.get(m.board_id, 0),
        )
        for m in memberships
    ]


def create_board(name: str, owner_id: int) -> dict:
    """Create a board and add its creator as the initial owner."""
    board = Board(name=name, owner_id=owner_id)
    db.session.add(board)
    db.session.flush()

    owner_member = BoardMember(
        board_id=board.id,
        user_id=owner_id,
        role="owner",
        added_by=owner_id,
    )
    db.session.add(owner_member)
    db.session.commit()
    return board.to_dict(my_role="owner", member_count=1, task_count=0)


def rename_board(board: Board, name: str, my_role: str) -> dict:
    """Update a board's name."""
    board.name = name
    db.session.commit()
    member_count = BoardMember.query.filter_by(board_id=board.id).count()
    task_count = Task.query.filter_by(board_id=board.id).count()
    return board.to_dict(my_role=my_role, member_count=member_count, task_count=task_count)


def delete_board(board: Board) -> None:
    """Delete a board and cascade to its members and tasks."""
    db.session.delete(board)
    db.session.commit()


def list_board_members(board_id: int) -> list[dict]:
    """List all members of a board ordered by role priority and join date."""
    members = (
        BoardMember.query.filter_by(board_id=board_id)
        .join(User, User.id == BoardMember.user_id)
        .order_by(BoardMember.created_at.asc(), BoardMember.id.asc())
        .all()
    )
    return [member.to_dict() for member in members]


def add_board_member(board_id: int, email: str, role: str, added_by: int) -> dict:
    """Add an existing registered user to a board by email."""
    target_user = User.query.filter_by(email=normalize_email(email)).first()
    if not target_user:
        raise ApiError("No registered user found with that email.", 404, "USER_NOT_FOUND")

    existing = BoardMember.query.filter_by(board_id=board_id, user_id=target_user.id).first()
    if existing:
        raise ApiError("User is already a member of this board.", 409, "ALREADY_MEMBER")

    member = BoardMember(
        board_id=board_id,
        user_id=target_user.id,
        role=role,
        added_by=added_by,
    )
    db.session.add(member)
    db.session.commit()
    return member.to_dict()


def _owner_count(board_id: int) -> int:
    return BoardMember.query.filter_by(board_id=board_id, role="owner").count()


def _reassign_board_owner_if_needed(board_id: int, departing_owner_id: int) -> None:
    """Keep Board.owner_id pointing to an active board owner if the current owner leaves/demotes."""
    board = db.session.get(Board, board_id)
    if not board or board.owner_id != departing_owner_id:
        return
    replacement = (
        BoardMember.query.filter(
            BoardMember.board_id == board_id,
            BoardMember.role == "owner",
            BoardMember.user_id != departing_owner_id,
        )
        .order_by(BoardMember.created_at.asc(), BoardMember.id.asc())
        .first()
    )
    if replacement:
        board.owner_id = replacement.user_id


def update_board_member_role(board_id: int, target_user_id: int, new_role: str) -> dict:
    """Change a member's role while protecting the last board owner."""
    member = BoardMember.query.filter_by(board_id=board_id, user_id=target_user_id).first()
    if not member:
        raise ApiError("Board member not found.", 404, "MEMBER_NOT_FOUND")

    if member.role == "owner" and new_role != "owner":
        if _owner_count(board_id) <= 1:
            raise ApiError(
                "Cannot downgrade the last owner of a board.",
                400,
                "LAST_OWNER_PROTECTED",
            )
        _reassign_board_owner_if_needed(board_id, target_user_id)

    member.role = new_role
    db.session.commit()
    return member.to_dict()


def remove_board_member(board_id: int, target_user_id: int) -> None:
    """Remove a member from a board and unassign their board tasks."""
    member = BoardMember.query.filter_by(board_id=board_id, user_id=target_user_id).first()
    if not member:
        raise ApiError("Board member not found.", 404, "MEMBER_NOT_FOUND")

    if member.role == "owner":
        if _owner_count(board_id) <= 1:
            raise ApiError(
                "Cannot remove the last owner of a board.",
                400,
                "LAST_OWNER_PROTECTED",
            )
        _reassign_board_owner_if_needed(board_id, target_user_id)

    # Keep task assignee invariant valid: removed members cannot stay assigned.
    Task.query.filter_by(board_id=board_id, assignee_id=target_user_id).update(
        {"assignee_id": None},
        synchronize_session=False,
    )
    db.session.delete(member)
    db.session.commit()
