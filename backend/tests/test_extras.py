from datetime import datetime, timedelta, timezone

from app.extensions import socketio
from tests.conftest import csrf_headers


def _setup_board(make_authed_client):
    owner_client, owner = make_authed_client("p7_owner@example.com", "Owner")
    editor1_client, editor1 = make_authed_client("p7_editor1@example.com", "Editor One")
    editor2_client, editor2 = make_authed_client("p7_editor2@example.com", "Editor Two")
    viewer_client, viewer = make_authed_client("p7_viewer@example.com", "Viewer")
    outsider_client, _ = make_authed_client("p7_outsider@example.com", "Outsider")

    board_id = owner_client.post(
        "/api/boards",
        json={"name": "Extras Board"},
        headers=csrf_headers(owner_client),
    ).get_json()["board"]["id"]

    for user, role in ((editor1, "editor"), (editor2, "editor"), (viewer, "viewer")):
        owner_client.post(
            f"/api/boards/{board_id}/members",
            json={"email": user["email"], "role": role},
            headers=csrf_headers(owner_client),
        )

    return {
        "board_id": board_id,
        "owner": (owner_client, owner),
        "editor1": (editor1_client, editor1),
        "editor2": (editor2_client, editor2),
        "viewer": (viewer_client, viewer),
        "outsider": outsider_client,
    }


def test_comments_permissions_cross_board_and_live_events(app, make_authed_client):
    ctx = _setup_board(make_authed_client)
    board_id = ctx["board_id"]
    owner_client, _ = ctx["owner"]
    editor1_client, _ = ctx["editor1"]
    editor2_client, _ = ctx["editor2"]
    viewer_client, _ = ctx["viewer"]
    outsider_client = ctx["outsider"]

    task_id = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Commentable Task"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]["id"]

    # Join socket room as viewer to verify live comment events
    viewer_socket = socketio.test_client(app, flask_test_client=viewer_client)
    assert viewer_socket.emit("join_board", {"board_id": board_id}, callback=True)["ok"] is True
    viewer_socket.get_received()

    # Outsider gets 404; viewer gets 403 on write
    assert outsider_client.get(f"/api/boards/{board_id}/tasks/{task_id}/comments").status_code == 404
    assert (
        viewer_client.post(
            f"/api/boards/{board_id}/tasks/{task_id}/comments",
            json={"body": "Viewer comment"},
            headers=csrf_headers(viewer_client),
        ).status_code
        == 403
    )

    # Editor 1 posts a comment -> 201 and emits comment:created
    c1_res = editor1_client.post(
        f"/api/boards/{board_id}/tasks/{task_id}/comments",
        json={"body": "  First comment  "},
        headers=csrf_headers(editor1_client),
    )
    assert c1_res.status_code == 201
    c1 = c1_res.get_json()["comment"]
    assert c1["body"] == "First comment"
    assert [e["name"] for e in viewer_socket.get_received()] == ["comment:created"]

    # Editor 2 posts a comment
    c2_id = editor2_client.post(
        f"/api/boards/{board_id}/tasks/{task_id}/comments",
        json={"body": "Second comment"},
        headers=csrf_headers(editor2_client),
    ).get_json()["comment"]["id"]
    viewer_socket.get_received()

    # Editor 2 CANNOT delete Editor 1's comment (403); viewer CANNOT delete (403)
    assert (
        editor2_client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}/comments/{c1['id']}",
            headers=csrf_headers(editor2_client),
        ).status_code
        == 403
    )
    assert (
        viewer_client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}/comments/{c1['id']}",
            headers=csrf_headers(viewer_client),
        ).status_code
        == 403
    )

    # Editor 2 CAN delete their own comment -> emits comment:deleted
    del_own = editor2_client.delete(
        f"/api/boards/{board_id}/tasks/{task_id}/comments/{c2_id}",
        headers=csrf_headers(editor2_client),
    )
    assert del_own.status_code == 200
    assert [e["name"] for e in viewer_socket.get_received()] == ["comment:deleted"]

    # Board owner CAN delete Editor 1's comment
    del_by_owner = owner_client.delete(
        f"/api/boards/{board_id}/tasks/{task_id}/comments/{c1['id']}",
        headers=csrf_headers(owner_client),
    )
    assert del_by_owner.status_code == 200
    assert viewer_client.get(f"/api/boards/{board_id}/tasks/{task_id}/comments").get_json()["comments"] == []

    # Cross-task / cross-board comment ID returns 404
    other_board = owner_client.post(
        "/api/boards", json={"name": "Other"}, headers=csrf_headers(owner_client)
    ).get_json()["board"]["id"]
    assert (
        owner_client.get(
            f"/api/boards/{other_board}/tasks/{task_id}/comments"
        ).status_code
        == 404
    )
    viewer_socket.disconnect()


def test_activity_log_tracks_task_lifecycle(make_authed_client):
    ctx = _setup_board(make_authed_client)
    board_id = ctx["board_id"]
    owner_client, owner = ctx["owner"]
    editor1_client, editor1 = ctx["editor1"]
    viewer_client, _ = ctx["viewer"]
    outsider_client = ctx["outsider"]

    # Create task -> task_created
    task = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Track Me", "priority": "medium"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]
    task_id = task["id"]

    # Update task -> status_changed, priority_changed, assigned, edited
    upd = editor1_client.patch(
        f"/api/boards/{board_id}/tasks/{task_id}",
        json={
            "version": 1,
            "title": "Track Me Updated",
            "status": "in_progress",
            "priority": "urgent",
            "assignee_id": editor1["id"],
        },
        headers=csrf_headers(editor1_client),
    )
    assert upd.status_code == 200

    # Add comment -> comment_added
    owner_client.post(
        f"/api/boards/{board_id}/tasks/{task_id}/comments",
        json={"body": "Nice progress"},
        headers=csrf_headers(owner_client),
    )

    # Outsider gets 404; viewer can read activity
    assert outsider_client.get(f"/api/boards/{board_id}/tasks/{task_id}/activity").status_code == 404
    act_res = viewer_client.get(f"/api/boards/{board_id}/tasks/{task_id}/activity")
    assert act_res.status_code == 200
    items = act_res.get_json()["items"]
    actions = {item["action"] for item in items}
    assert {"task_created", "status_changed", "priority_changed", "assigned", "edited", "comment_added"}.issubset(
        actions
    )
    created_entry = next(i for i in items if i["action"] == "task_created")
    assert created_entry["actor"]["id"] == owner["id"]


def test_server_analytics_dashboard_metrics(make_authed_client):
    ctx = _setup_board(make_authed_client)
    board_id = ctx["board_id"]
    owner_client, owner = ctx["owner"]
    editor1_client, editor1 = ctx["editor1"]
    viewer_client, _ = ctx["viewer"]
    outsider_client = ctx["outsider"]

    # Non-member gets 404
    assert outsider_client.get(f"/api/boards/{board_id}/analytics").status_code == 404

    # Empty board returns zeros cleanly
    empty_res = viewer_client.get(f"/api/boards/{board_id}/analytics").get_json()
    assert empty_res["total_tasks"] == 0
    assert empty_res["completion_percentage"] == 0.0
    assert empty_res["overdue_count"] == 0
    assert empty_res["my_assigned_count"] == 0

    yesterday = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()

    fixtures = [
        {"title": "T1", "status": "todo", "priority": "urgent", "due_date": yesterday, "assignee_id": editor1["id"]},
        {"title": "T2", "status": "in_progress", "priority": "high", "due_date": tomorrow, "assignee_id": editor1["id"]},
        {"title": "T3", "status": "done", "priority": "low", "due_date": yesterday, "assignee_id": owner["id"]},
        {"title": "T4", "status": "done", "priority": "medium", "due_date": None, "assignee_id": None},
    ]
    for item in fixtures:
        res = owner_client.post(
            f"/api/boards/{board_id}/tasks",
            json=item,
            headers=csrf_headers(owner_client),
        )
        assert res.status_code == 201

    stats = editor1_client.get(f"/api/boards/{board_id}/analytics").get_json()
    assert stats["total_tasks"] == 4
    assert stats["completed_tasks"] == 2
    assert stats["completion_percentage"] == 50.0
    assert stats["overdue_count"] == 1  # T3 is done so it is NOT overdue
    assert stats["by_status"] == {"todo": 1, "in_progress": 1, "review": 0, "done": 2}
    assert stats["by_priority"] == {"low": 1, "medium": 1, "high": 1, "urgent": 1}
    assert stats["my_assigned_count"] == 2
    assert {t["title"] for t in stats["my_assigned_tasks"]} == {"T1", "T2"}
