from flask import Blueprint, g, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models.task import Task
from app.models.user import User
from app.services.board_service import (
    add_board_member,
    create_board,
    delete_board,
    list_board_members,
    list_boards_for_user,
    remove_board_member,
    rename_board,
    update_board_member_role,
)
from app.services.permission_service import require_board_role
from app.sockets import close_board_room, emit_board_event, evict_user_from_board
from app.utils.errors import ApiError
from app.utils.validators import (
    require_json_body,
    validate_board_name,
    validate_board_role,
    validate_email,
)

boards_bp = Blueprint("boards", __name__, url_prefix="/api/boards")


@boards_bp.get("")
@jwt_required()
def get_boards():
    """List boards where the current user is a member."""
    user_id = int(get_jwt_identity())
    if not db.session.get(User, user_id):
        raise ApiError("User account not found.", 401, "UNAUTHORIZED")
    return jsonify({"boards": list_boards_for_user(user_id)}), 200


@boards_bp.post("")
@jwt_required()
def post_board():
    """Create a new board owned by the authenticated user."""
    user_id = int(get_jwt_identity())
    if not db.session.get(User, user_id):
        raise ApiError("User account not found.", 401, "UNAUTHORIZED")
    data = require_json_body()
    name = validate_board_name(data.get("name"))
    board = create_board(name=name, owner_id=user_id)
    return jsonify({"board": board}), 201


@boards_bp.get("/<int:board_id>")
@require_board_role("owner", "editor", "viewer")
def get_board(board_id: int):
    """Fetch board details, caller role, and member list."""
    members = list_board_members(board_id)
    task_count = Task.query.filter_by(board_id=board_id).count()
    board_data = g.current_board.to_dict(
        my_role=g.current_membership.role,
        member_count=len(members),
        task_count=task_count,
    )
    return (
        jsonify(
            {
                "board": board_data,
                "my_role": g.current_membership.role,
                "members": members,
            }
        ),
        200,
    )


@boards_bp.patch("/<int:board_id>")
@require_board_role("owner")
def patch_board(board_id: int):
    """Rename a board (owner only) and broadcast after commit."""
    data = require_json_body()
    name = validate_board_name(data.get("name"))
    board_data = rename_board(g.current_board, name=name, my_role=g.current_membership.role)
    emit_board_event(
        board_id,
        "board:updated",
        {"board": board_data, "actor_id": g.current_user.id},
    )
    return jsonify({"board": board_data}), 200


@boards_bp.delete("/<int:board_id>")
@require_board_role("owner")
def remove_board(board_id: int):
    """Delete a board (owner only) and notify room before closing it."""
    delete_board(g.current_board)
    emit_board_event(
        board_id,
        "board:deleted",
        {"board_id": board_id, "actor_id": g.current_user.id},
    )
    close_board_room(board_id)
    return jsonify({"message": "Board deleted."}), 200


@boards_bp.get("/<int:board_id>/members")
@require_board_role("owner", "editor", "viewer")
def get_members(board_id: int):
    """List members of a board."""
    return jsonify({"members": list_board_members(board_id)}), 200


@boards_bp.post("/<int:board_id>/members")
@require_board_role("owner")
def post_member(board_id: int):
    """Add a registered user to the board by email (owner only) and broadcast."""
    data = require_json_body()
    email = validate_email(data.get("email"))
    role = validate_board_role(data.get("role", "viewer"), allow_owner=True)
    member = add_board_member(
        board_id=board_id,
        email=email,
        role=role,
        added_by=g.current_user.id,
    )
    emit_board_event(
        board_id,
        "member:updated",
        {
            "board_id": board_id,
            "action": "added",
            "member": member,
            "actor_id": g.current_user.id,
        },
    )
    return jsonify({"member": member}), 201


@boards_bp.patch("/<int:board_id>/members/<int:user_id>")
@require_board_role("owner")
def patch_member(board_id: int, user_id: int):
    """Update a board member's role (owner only; last owner protected) and broadcast."""
    data = require_json_body()
    role = validate_board_role(data.get("role"), allow_owner=True)
    member = update_board_member_role(board_id=board_id, target_user_id=user_id, new_role=role)
    emit_board_event(
        board_id,
        "member:updated",
        {
            "board_id": board_id,
            "action": "updated",
            "member": member,
            "actor_id": g.current_user.id,
        },
    )
    return jsonify({"member": member}), 200


@boards_bp.delete("/<int:board_id>/members/<int:user_id>")
@require_board_role("owner")
def delete_member(board_id: int, user_id: int):
    """Remove a member from a board, evict their sockets, and broadcast."""
    remove_board_member(board_id=board_id, target_user_id=user_id)
    # Remove all of the user's sockets from the board room BEFORE emitting member:updated.
    evict_user_from_board(board_id, user_id)
    emit_board_event(
        board_id,
        "member:updated",
        {
            "board_id": board_id,
            "action": "removed",
            "user_id": user_id,
            "actor_id": g.current_user.id,
        },
    )
    return jsonify({"message": "Member removed."}), 200
