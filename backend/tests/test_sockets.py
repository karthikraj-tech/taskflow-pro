from app.extensions import socketio
from tests.conftest import csrf_headers


def _create_board_and_invite(make_authed_client):
    owner_client, owner = make_authed_client("sock_owner@example.com", "Owner")
    editor_client, editor = make_authed_client("sock_editor@example.com", "Editor")
    outsider_client, outsider = make_authed_client("sock_outsider@example.com", "Outsider")

    board_id = owner_client.post(
        "/api/boards",
        json={"name": "Realtime Board"},
        headers=csrf_headers(owner_client),
    ).get_json()["board"]["id"]

    owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": editor["email"], "role": "editor"},
        headers=csrf_headers(owner_client),
    )
    return board_id, (owner_client, owner), (editor_client, editor), (outsider_client, outsider)


def test_socket_rejects_anonymous_and_invalid_origin(app, client, make_authed_client):
    # Anonymous client without JWT cookie is rejected
    anon_socket = socketio.test_client(app, flask_test_client=client)
    assert anon_socket.is_connected() is False

    # Disallowed Origin header is rejected even with valid JWT cookie
    authed_client, _ = make_authed_client("origin_user@example.com", "Origin User")
    bad_origin_socket = socketio.test_client(
        app,
        flask_test_client=authed_client,
        headers={"Origin": "https://evil.example.com"},
    )
    assert bad_origin_socket.is_connected() is False

    # Matching APP_ORIGIN is accepted
    good_socket = socketio.test_client(
        app,
        flask_test_client=authed_client,
        headers={"Origin": app.config["APP_ORIGIN"]},
    )
    assert good_socket.is_connected() is True
    good_socket.disconnect()


def test_non_member_cannot_join_board_room_or_receive_events(app, make_authed_client):
    board_id, (owner_client, _), _, (outsider_client, _) = _create_board_and_invite(
        make_authed_client
    )

    outsider_socket = socketio.test_client(app, flask_test_client=outsider_client)
    assert outsider_socket.is_connected() is True

    ack = outsider_socket.emit("join_board", {"board_id": board_id}, callback=True)
    assert ack["ok"] is False
    assert ack["error"] == "BOARD_NOT_FOUND"

    received = outsider_socket.get_received()
    assert any(pkt["name"] == "socket:error" for pkt in received)

    # Owner creates a task; outsider must NOT receive task:created
    res = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Private Task"},
        headers=csrf_headers(owner_client),
    )
    assert res.status_code == 201

    after_events = outsider_socket.get_received()
    assert not any(pkt["name"] == "task:created" for pkt in after_events)
    outsider_socket.disconnect()


def test_member_receives_post_commit_task_events_only(app, make_authed_client):
    board_id, (owner_client, _), (editor_client, _), _ = _create_board_and_invite(
        make_authed_client
    )

    editor_socket = socketio.test_client(app, flask_test_client=editor_client)
    assert editor_socket.is_connected() is True
    ack = editor_socket.emit("join_board", {"board_id": board_id}, callback=True)
    assert ack["ok"] is True
    assert ack["role"] == "editor"
    editor_socket.get_received()  # Clear board:joined packet

    # Failed validation must NOT emit any socket event
    bad_res = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": ""},
        headers=csrf_headers(owner_client),
    )
    assert bad_res.status_code == 400
    assert editor_socket.get_received() == []

    # Create task -> emits task:created
    created = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Realtime Task"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]
    events = editor_socket.get_received()
    assert [e["name"] for e in events] == ["task:created"]
    assert events[0]["args"][0]["task"]["id"] == created["id"]

    # Update task -> emits task:updated
    owner_client.patch(
        f"/api/boards/{board_id}/tasks/{created['id']}",
        json={"version": 1, "title": "Realtime Task v2"},
        headers=csrf_headers(owner_client),
    )
    events = editor_socket.get_received()
    assert [e["name"] for e in events] == ["task:updated"]
    assert events[0]["args"][0]["task"]["version"] == 2

    # Move task -> emits task:moved
    owner_client.patch(
        f"/api/boards/{board_id}/tasks/{created['id']}/move",
        json={"status": "in_progress", "position": 0, "version": 2},
        headers=csrf_headers(owner_client),
    )
    events = editor_socket.get_received()
    assert [e["name"] for e in events] == ["task:moved"]
    assert events[0]["args"][0]["task"]["status"] == "in_progress"

    # Delete task -> emits task:deleted
    owner_client.delete(
        f"/api/boards/{board_id}/tasks/{created['id']}",
        headers=csrf_headers(owner_client),
    )
    events = editor_socket.get_received()
    assert [e["name"] for e in events] == ["task:deleted"]
    assert events[0]["args"][0]["task_id"] == created["id"]
    editor_socket.disconnect()


def test_removed_member_is_evicted_and_receives_no_more_events(app, make_authed_client):
    board_id, (owner_client, _), (editor_client, editor), _ = _create_board_and_invite(
        make_authed_client
    )

    # Simulate two open tabs for the editor
    tab1 = socketio.test_client(app, flask_test_client=editor_client)
    tab2 = socketio.test_client(app, flask_test_client=editor_client)
    assert tab1.emit("join_board", {"board_id": board_id}, callback=True)["ok"] is True
    assert tab2.emit("join_board", {"board_id": board_id}, callback=True)["ok"] is True
    tab1.get_received()
    tab2.get_received()

    # Before removal, editor receives task:created
    owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Before Removal"},
        headers=csrf_headers(owner_client),
    )
    assert [e["name"] for e in tab1.get_received()] == ["task:created"]
    assert [e["name"] for e in tab2.get_received()] == ["task:created"]

    # Owner removes editor from the board
    rem_res = owner_client.delete(
        f"/api/boards/{board_id}/members/{editor['id']}",
        headers=csrf_headers(owner_client),
    )
    assert rem_res.status_code == 200

    # Editor receives board:access_revoked directly, NOT member:updated for the board room
    tab1_names = [e["name"] for e in tab1.get_received()]
    tab2_names = [e["name"] for e in tab2.get_received()]
    assert tab1_names == ["board:access_revoked"]
    assert tab2_names == ["board:access_revoked"]

    # Subsequent task creation emits NOTHING to either of the removed member's sockets
    owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "After Removal"},
        headers=csrf_headers(owner_client),
    )
    assert tab1.get_received() == []
    assert tab2.get_received() == []

    # Removed member also cannot re-join the room
    rejoin_ack = tab1.emit("join_board", {"board_id": board_id}, callback=True)
    assert rejoin_ack["ok"] is False
    assert rejoin_ack["error"] == "BOARD_NOT_FOUND"

    tab1.disconnect()
    tab2.disconnect()
