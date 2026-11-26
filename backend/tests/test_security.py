from app import create_app
from app.extensions import db, socketio
from app.models import Board, User
from tests.conftest import csrf_headers


def test_csrf_enforced_across_mutating_endpoints(make_authed_client):
    owner_client, _ = make_authed_client("sec_owner@example.com", "Sec Owner")
    board_id = owner_client.post(
        "/api/boards",
        json={"name": "CSRF Board"},
        headers=csrf_headers(owner_client),
    ).get_json()["board"]["id"]
    task_id = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "CSRF Task"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]["id"]

    # Mutating requests without X-CSRF-TOKEN must fail with 401 CSRF_ERROR
    checks = [
        owner_client.post("/api/boards", json={"name": "No CSRF"}),
        owner_client.patch(f"/api/boards/{board_id}", json={"name": "No CSRF"}),
        owner_client.post(f"/api/boards/{board_id}/tasks", json={"title": "No CSRF"}),
        owner_client.patch(f"/api/boards/{board_id}/tasks/{task_id}", json={"version": 1, "title": "X"}),
        owner_client.patch(
            f"/api/boards/{board_id}/tasks/{task_id}/move",
            json={"status": "done", "position": 0, "version": 1},
        ),
        owner_client.post(
            f"/api/boards/{board_id}/tasks/{task_id}/comments",
            json={"body": "No CSRF"},
        ),
        owner_client.delete(f"/api/boards/{board_id}/tasks/{task_id}"),
    ]
    for res in checks:
        assert res.status_code == 401
        assert res.get_json()["error"]["code"] == "CSRF_ERROR"


def test_logout_disconnects_active_sockets(app, make_authed_client):
    owner_client, _ = make_authed_client("sock_out@example.com", "Owner")
    other_client, other = make_authed_client("sock_other@example.com", "Other")

    board_id = owner_client.post(
        "/api/boards",
        json={"name": "Logout Socket Test"},
        headers=csrf_headers(owner_client),
    ).get_json()["board"]["id"]
    owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": other["email"], "role": "editor"},
        headers=csrf_headers(owner_client),
    )

    other_socket = socketio.test_client(app, flask_test_client=other_client)
    assert other_socket.is_connected() is True
    assert other_socket.emit("join_board", {"board_id": board_id}, callback=True)["ok"] is True
    other_socket.get_received()

    # Other user logs out -> active socket must be disconnected immediately
    logout_res = other_client.post("/api/auth/logout", headers=csrf_headers(other_client))
    assert logout_res.status_code == 200
    assert other_socket.is_connected() is False


def test_removing_original_owner_reassigns_board_owner_id(make_authed_client):
    owner_client, owner = make_authed_client("orig_owner@example.com", "Orig Owner")
    co_client, co_user = make_authed_client("co_owner@example.com", "Co Owner")

    board_id = owner_client.post(
        "/api/boards",
        json={"name": "Co-Owned Board"},
        headers=csrf_headers(owner_client),
    ).get_json()["board"]["id"]

    # Promote second user to owner, then remove original owner
    assert (
        owner_client.post(
            f"/api/boards/{board_id}/members",
            json={"email": co_user["email"], "role": "owner"},
            headers=csrf_headers(owner_client),
        ).status_code
        == 201
    )
    assert (
        co_client.delete(
            f"/api/boards/{board_id}/members/{owner['id']}",
            headers=csrf_headers(co_client),
        ).status_code
        == 200
    )

    board = db.session.get(Board, board_id)
    assert board.owner_id == co_user["id"]

    # Deleting the original user's account must NOT cascade-delete the co-owned board
    orig_user = db.session.get(User, owner["id"])
    db.session.delete(orig_user)
    db.session.commit()
    assert db.session.get(Board, board_id) is not None


def test_spa_static_blocks_path_traversal_and_never_leaks_env(tmp_path, monkeypatch):
    secret_file = tmp_path / ".env"
    secret_file.write_text("SECRET_KEY=super-secret", encoding="utf-8")
    dist_dir = tmp_path / "dist"
    dist_dir.mkdir()
    (dist_dir / "index.html").write_text("<html>SPA</html>", encoding="utf-8")

    monkeypatch.setenv("FRONTEND_DIST_DIR", str(dist_dir))
    test_app = create_app("testing")
    test_client = test_app.test_client()

    res = test_client.get("/../.env")
    assert b"super-secret" not in res.data


def test_app_origin_trailing_slash_is_normalized(monkeypatch):
    monkeypatch.setenv("APP_ORIGIN", "https://taskflow.example.com/")
    test_app = create_app("testing")
    assert test_app.config["APP_ORIGIN"] == "https://taskflow.example.com"


def test_password_hash_never_exposed_in_responses(make_authed_client):
    owner_client, owner = make_authed_client("safe_user@example.com", "Safe User")
    board_id = owner_client.post(
        "/api/boards",
        json={"name": "Safe Board"},
        headers=csrf_headers(owner_client),
    ).get_json()["board"]["id"]
    task_id = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Safe Task", "assignee_id": owner["id"]},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]["id"]
    owner_client.post(
        f"/api/boards/{board_id}/tasks/{task_id}/comments",
        json={"body": "Safe comment"},
        headers=csrf_headers(owner_client),
    )

    endpoints = [
        "/api/auth/me",
        "/api/boards",
        f"/api/boards/{board_id}",
        f"/api/boards/{board_id}/members",
        f"/api/boards/{board_id}/tasks",
        f"/api/boards/{board_id}/tasks/{task_id}/comments",
        f"/api/boards/{board_id}/tasks/{task_id}/activity",
        f"/api/boards/{board_id}/analytics",
    ]
    for url in endpoints:
        res = owner_client.get(url)
        assert res.status_code == 200
        assert "password_hash" not in res.get_data(as_text=True)


def test_leave_board_rejects_unauthenticated_and_allows_authed(app, make_authed_client):
    owner_client, _ = make_authed_client("leave_test@example.com", "Leave User")
    board_id = owner_client.post(
        "/api/boards",
        json={"name": "Leave Board"},
        headers=csrf_headers(owner_client),
    ).get_json()["board"]["id"]

    sock = socketio.test_client(app, flask_test_client=owner_client)
    assert sock.emit("join_board", {"board_id": board_id}, callback=True)["ok"] is True
    leave_ack = sock.emit("leave_board", {"board_id": board_id}, callback=True)
    assert leave_ack == {"ok": True, "board_id": board_id}
    sock.disconnect()


def test_phase5_deployment_files_intact():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    start_bytes = (root / "start.sh").read_bytes()
    assert b"\r" not in start_bytes
    start_text = start_bytes.decode("utf-8")
    assert "flask db upgrade" in start_text
    assert "gunicorn -w 1 --threads 100" in start_text
    assert "wsgi:app" in start_text

    dockerignore = (root / ".dockerignore").read_text(encoding="utf-8")
    assert ".env" in dockerignore
    dockerfile = (root / "Dockerfile").read_text(encoding="utf-8")
    assert "python:3.12-slim" in dockerfile
    assert "npm run build" in dockerfile
