from threading import Lock
from flask import current_app, request
from flask_jwt_extended import decode_token
from flask_socketio import join_room, leave_room

from app.extensions import db, socketio
from app.models.board import Board, BoardMember
from app.models.user import User
from app.services.auth_service import is_token_revoked

_registry_lock = Lock()
_sid_to_user: dict[str, int] = {}
_user_sids: dict[int, set[str]] = {}


def board_room(board_id: int) -> str:
    """Canonical Socket.IO room name for a board."""
    return f"board:{board_id}"


def user_room(user_id: int) -> str:
    """Personal Socket.IO room name for direct user notifications."""
    return f"user:{user_id}"


def clear_socket_registry() -> None:
    """Reset in-memory SID tracking (used between tests)."""
    with _registry_lock:
        _sid_to_user.clear()
        _user_sids.clear()


def _register_sid(sid: str, user_id: int) -> None:
    with _registry_lock:
        _sid_to_user[sid] = user_id
        _user_sids.setdefault(user_id, set()).add(sid)


def _unregister_sid(sid: str) -> None:
    with _registry_lock:
        user_id = _sid_to_user.pop(sid, None)
        if user_id is not None and user_id in _user_sids:
            _user_sids[user_id].discard(sid)
            if not _user_sids[user_id]:
                _user_sids.pop(user_id, None)


def get_user_for_sid(sid: str) -> int | None:
    with _registry_lock:
        return _sid_to_user.get(sid)


def get_sids_for_user(user_id: int) -> list[str]:
    with _registry_lock:
        return list(_user_sids.get(user_id, ()))


def emit_board_event(board_id: int, event_name: str, payload: dict) -> None:
    """Broadcast an event to all authenticated members in a board's room."""
    socketio.emit(event_name, payload, to=board_room(board_id), namespace="/")


def evict_user_from_board(board_id: int, user_id: int) -> None:
    """Immediately remove all of a user's sockets from a board room and notify them."""
    room = board_room(board_id)
    for sid in get_sids_for_user(user_id):
        try:
            socketio.server.leave_room(sid, room, namespace="/")
        except Exception:
            pass
    socketio.emit(
        "board:access_revoked",
        {"board_id": board_id},
        to=user_room(user_id),
        namespace="/",
    )


def disconnect_user_sockets(user_id: int) -> None:
    """Disconnect all active Socket.IO sessions for a user (used on logout)."""
    for sid in get_sids_for_user(user_id):
        try:
            socketio.server.disconnect(sid, namespace="/")
        except Exception:
            pass
        _unregister_sid(sid)


def close_board_room(board_id: int) -> None:
    """Close a board's Socket.IO room after deletion."""
    try:
        socketio.close_room(board_room(board_id), namespace="/")
    except Exception:
        pass


@socketio.on("connect")
def handle_connect():
    """Authenticate Socket.IO handshake using HttpOnly JWT cookie and APP_ORIGIN."""
    origin = request.headers.get("Origin")
    allowed_origin = current_app.config.get("APP_ORIGIN")
    if origin is not None and origin != allowed_origin:
        return False

    cookie_name = current_app.config["JWT_ACCESS_COOKIE_NAME"]
    raw_token = request.cookies.get(cookie_name)
    if not raw_token:
        return False

    try:
        payload = decode_token(raw_token)
        jti = payload.get("jti")
        sub = payload.get("sub")
        if not jti or not sub or is_token_revoked(jti):
            return False
        user_id = int(sub)
    except Exception:
        return False

    user = db.session.get(User, user_id)
    if not user:
        return False

    _register_sid(request.sid, user.id)
    join_room(user_room(user.id))
    return True


@socketio.on("disconnect")
def handle_disconnect():
    """Clean up socket session tracking on disconnect."""
    _unregister_sid(request.sid)


@socketio.on("join_board")
def handle_join_board(data):
    """Verify board membership before joining the board's Socket.IO room."""
    user_id = get_user_for_sid(request.sid)
    if not user_id:
        socketio.emit(
            "socket:error",
            {"code": "UNAUTHORIZED", "message": "Authentication required."},
            to=request.sid,
        )
        return {"ok": False, "error": "UNAUTHORIZED"}

    raw_board_id = data.get("board_id") if isinstance(data, dict) else None
    if isinstance(raw_board_id, bool) or not isinstance(raw_board_id, int) or raw_board_id <= 0:
        socketio.emit(
            "socket:error",
            {"code": "VALIDATION_ERROR", "message": "Valid board_id is required."},
            to=request.sid,
        )
        return {"ok": False, "error": "VALIDATION_ERROR"}

    board = db.session.get(Board, raw_board_id)
    membership = (
        BoardMember.query.filter_by(board_id=raw_board_id, user_id=user_id).first()
        if board
        else None
    )
    if not board or not membership:
        socketio.emit(
            "socket:error",
            {"code": "BOARD_NOT_FOUND", "message": "Board not found."},
            to=request.sid,
        )
        return {"ok": False, "error": "BOARD_NOT_FOUND"}

    join_room(board_room(raw_board_id))
    payload = {"board_id": raw_board_id, "role": membership.role}
    socketio.emit("board:joined", payload, to=request.sid)
    return {"ok": True, **payload}


@socketio.on("leave_board")
def handle_leave_board(data):
    """Leave a board's Socket.IO room (requires authenticated socket session)."""
    user_id = get_user_for_sid(request.sid)
    if not user_id:
        socketio.emit(
            "socket:error",
            {"code": "UNAUTHORIZED", "message": "Authentication required."},
            to=request.sid,
        )
        return {"ok": False, "error": "UNAUTHORIZED"}

    raw_board_id = data.get("board_id") if isinstance(data, dict) else None
    if not isinstance(raw_board_id, bool) and isinstance(raw_board_id, int) and raw_board_id > 0:
        leave_room(board_room(raw_board_id))
        return {"ok": True, "board_id": raw_board_id}
    return {"ok": False}
