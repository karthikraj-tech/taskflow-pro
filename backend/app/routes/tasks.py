from flask import Blueprint, g, jsonify, request

from app.services.permission_service import require_board_role
from app.services.task_service import (
    create_task,
    delete_task,
    get_task_in_board_or_404,
    list_tasks,
    move_task,
    update_task,
)
from app.sockets import emit_board_event
from app.utils.validators import require_json_body

tasks_bp = Blueprint("tasks", __name__, url_prefix="/api/boards/<int:board_id>/tasks")


@tasks_bp.get("")
@require_board_role("owner", "editor", "viewer")
def get_tasks(board_id: int):
    """List board tasks with search, filtering, sorting, and pagination."""
    return jsonify(list_tasks(board_id, request.args)), 200


@tasks_bp.post("")
@require_board_role("owner", "editor")
def post_task(board_id: int):
    """Create a task on the board and broadcast after commit."""
    data = require_json_body()
    task = create_task(board_id=board_id, user_id=g.current_user.id, data=data)
    emit_board_event(
        board_id,
        "task:created",
        {"board_id": board_id, "task": task, "actor_id": g.current_user.id},
    )
    return jsonify({"task": task}), 201


@tasks_bp.get("/<int:task_id>")
@require_board_role("owner", "editor", "viewer")
def get_task(board_id: int, task_id: int):
    """Fetch a single task belonging to this board."""
    task = get_task_in_board_or_404(board_id, task_id)
    return jsonify({"task": task.to_dict()}), 200


@tasks_bp.patch("/<int:task_id>")
@require_board_role("owner", "editor")
def patch_task(board_id: int, task_id: int):
    """Update a task with atomic optimistic locking and broadcast after commit."""
    data = require_json_body()
    task = update_task(
        board_id=board_id,
        task_id=task_id,
        data=data,
        user_id=g.current_user.id,
    )
    emit_board_event(
        board_id,
        "task:updated",
        {"board_id": board_id, "task": task, "actor_id": g.current_user.id},
    )
    return jsonify({"task": task}), 200


@tasks_bp.patch("/<int:task_id>/move")
@require_board_role("owner", "editor")
def patch_move_task(board_id: int, task_id: int):
    """Move/reorder a task with atomic version check and broadcast after commit."""
    data = require_json_body()
    result = move_task(
        board_id=board_id,
        task_id=task_id,
        data=data,
        user_id=g.current_user.id,
    )
    emit_board_event(
        board_id,
        "task:moved",
        {
            "board_id": board_id,
            "task": result["task"],
            "affected_positions": result["affected_positions"],
            "actor_id": g.current_user.id,
        },
    )
    return jsonify(result), 200


@tasks_bp.delete("/<int:task_id>")
@require_board_role("owner", "editor")
def remove_task(board_id: int, task_id: int):
    """Delete a task from the board and broadcast after commit."""
    delete_task(board_id=board_id, task_id=task_id)
    emit_board_event(
        board_id,
        "task:deleted",
        {"board_id": board_id, "task_id": task_id, "actor_id": g.current_user.id},
    )
    return jsonify({"message": "Task deleted.", "id": task_id}), 200
