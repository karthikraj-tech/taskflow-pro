from datetime import datetime, timedelta, timezone

from tests.conftest import csrf_headers


def _setup_board_with_roles(make_authed_client):
    owner_client, owner = make_authed_client("t_owner@example.com", "Owner")
    editor_client, editor = make_authed_client("t_editor@example.com", "Editor")
    viewer_client, viewer = make_authed_client("t_viewer@example.com", "Viewer")
    outsider_client, outsider = make_authed_client("t_outsider@example.com", "Outsider")

    board_res = owner_client.post(
        "/api/boards", json={"name": "Task Board"}, headers=csrf_headers(owner_client)
    )
    board_id = board_res.get_json()["board"]["id"]

    owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": editor["email"], "role": "editor"},
        headers=csrf_headers(owner_client),
    )
    owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": viewer["email"], "role": "viewer"},
        headers=csrf_headers(owner_client),
    )
    return {
        "board_id": board_id,
        "owner": (owner_client, owner),
        "editor": (editor_client, editor),
        "viewer": (viewer_client, viewer),
        "outsider": (outsider_client, outsider),
    }


def test_task_permissions_for_all_roles(make_authed_client):
    ctx = _setup_board_with_roles(make_authed_client)
    board_id = ctx["board_id"]
    owner_client, owner = ctx["owner"]
    editor_client, editor = ctx["editor"]
    viewer_client, _ = ctx["viewer"]
    outsider_client, outsider = ctx["outsider"]

    # Non-member gets 404 for all task routes
    assert outsider_client.get(f"/api/boards/{board_id}/tasks").status_code == 404
    assert (
        outsider_client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "Sneaky"},
            headers=csrf_headers(outsider_client),
        ).status_code
        == 404
    )

    # Assignee must be a board member
    bad_assignee = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Invalid assignee", "assignee_id": outsider["id"]},
        headers=csrf_headers(owner_client),
    )
    assert bad_assignee.status_code == 400
    assert bad_assignee.get_json()["error"]["code"] == "INVALID_ASSIGNEE"

    # Editor creates task
    create_res = editor_client.post(
        f"/api/boards/{board_id}/tasks",
        json={
            "title": "Build Auth",
            "description": "Cookie JWT",
            "status": "todo",
            "priority": "high",
            "assignee_id": editor["id"],
            "tags": ["backend", "Security", "backend"],
        },
        headers=csrf_headers(editor_client),
    )
    assert create_res.status_code == 201
    task = create_res.get_json()["task"]
    assert task["version"] == 1
    assert task["position"] == 0
    assert task["tags"] == ["backend", "Security"]
    task_id = task["id"]

    # Viewer can read list & single task, gets 403 on write/move/delete
    assert viewer_client.get(f"/api/boards/{board_id}/tasks").status_code == 200
    assert viewer_client.get(f"/api/boards/{board_id}/tasks/{task_id}").status_code == 200
    assert (
        viewer_client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "Viewer Task"},
            headers=csrf_headers(viewer_client),
        ).status_code
        == 403
    )
    assert (
        viewer_client.patch(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"version": 1, "title": "Viewer Edit"},
            headers=csrf_headers(viewer_client),
        ).status_code
        == 403
    )
    assert (
        viewer_client.patch(
            f"/api/boards/{board_id}/tasks/{task_id}/move",
            json={"status": "done", "position": 0, "version": 1},
            headers=csrf_headers(viewer_client),
        ).status_code
        == 403
    )
    assert (
        viewer_client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=csrf_headers(viewer_client),
        ).status_code
        == 403
    )

    # Owner can update and delete
    upd = owner_client.patch(
        f"/api/boards/{board_id}/tasks/{task_id}",
        json={"version": 1, "title": "Build Auth v2", "assignee_id": owner["id"]},
        headers=csrf_headers(owner_client),
    )
    assert upd.status_code == 200
    assert upd.get_json()["task"]["version"] == 2

    delete_res = editor_client.delete(
        f"/api/boards/{board_id}/tasks/{task_id}",
        headers=csrf_headers(editor_client),
    )
    assert delete_res.status_code == 200
    assert owner_client.get(f"/api/boards/{board_id}/tasks/{task_id}").status_code == 404


def test_cross_board_task_access_returns_404(make_authed_client):
    user_a_client, _ = make_authed_client("cross_a@example.com", "User A")
    user_b_client, _ = make_authed_client("cross_b@example.com", "User B")

    board1_id = user_a_client.post(
        "/api/boards", json={"name": "Board One"}, headers=csrf_headers(user_a_client)
    ).get_json()["board"]["id"]
    board2_id = user_b_client.post(
        "/api/boards", json={"name": "Board Two"}, headers=csrf_headers(user_b_client)
    ).get_json()["board"]["id"]

    # Even if User A is ALSO an editor on Board Two, accessing Board Two's task via Board One's URL must 404
    user_b_client.post(
        f"/api/boards/{board2_id}/members",
        json={"email": "cross_a@example.com", "role": "editor"},
        headers=csrf_headers(user_b_client),
    )
    b2_task = user_b_client.post(
        f"/api/boards/{board2_id}/tasks",
        json={"title": "Secret B2 Task"},
        headers=csrf_headers(user_b_client),
    ).get_json()["task"]
    b2_task_id = b2_task["id"]

    assert user_a_client.get(f"/api/boards/{board1_id}/tasks/{b2_task_id}").status_code == 404
    assert (
        user_a_client.patch(
            f"/api/boards/{board1_id}/tasks/{b2_task_id}",
            json={"version": 1, "title": "Cross-board overwrite"},
            headers=csrf_headers(user_a_client),
        ).status_code
        == 404
    )
    assert (
        user_a_client.patch(
            f"/api/boards/{board1_id}/tasks/{b2_task_id}/move",
            json={"status": "done", "position": 0, "version": 1},
            headers=csrf_headers(user_a_client),
        ).status_code
        == 404
    )
    assert (
        user_a_client.delete(
            f"/api/boards/{board1_id}/tasks/{b2_task_id}",
            headers=csrf_headers(user_a_client),
        ).status_code
        == 404
    )

    # Confirm Board Two's task remained completely untouched
    still_there = user_b_client.get(f"/api/boards/{board2_id}/tasks/{b2_task_id}")
    assert still_there.status_code == 200
    assert still_there.get_json()["task"]["title"] == "Secret B2 Task"


def test_optimistic_locking_returns_409_with_latest_task(make_authed_client):
    ctx = _setup_board_with_roles(make_authed_client)
    board_id = ctx["board_id"]
    owner_client, _ = ctx["owner"]
    editor_client, _ = ctx["editor"]

    created = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Initial Title"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]
    task_id = created["id"]
    assert created["version"] == 1

    # Owner updates first -> version becomes 2
    first_update = owner_client.patch(
        f"/api/boards/{board_id}/tasks/{task_id}",
        json={"version": 1, "title": "Owner Updated"},
        headers=csrf_headers(owner_client),
    )
    assert first_update.status_code == 200
    assert first_update.get_json()["task"]["version"] == 2

    # Editor tries to update with stale version 1 -> 409 with latest task
    stale_patch = editor_client.patch(
        f"/api/boards/{board_id}/tasks/{task_id}",
        json={"version": 1, "title": "Editor Stale"},
        headers=csrf_headers(editor_client),
    )
    assert stale_patch.status_code == 409
    body = stale_patch.get_json()
    assert body["error"]["code"] == "VERSION_CONFLICT"
    assert body["task"]["version"] == 2
    assert body["task"]["title"] == "Owner Updated"

    # Stale move also returns 409 with latest task
    stale_move = editor_client.patch(
        f"/api/boards/{board_id}/tasks/{task_id}/move",
        json={"status": "in_progress", "position": 0, "version": 1},
        headers=csrf_headers(editor_client),
    )
    assert stale_move.status_code == 409
    assert stale_move.get_json()["task"]["version"] == 2
    assert stale_move.get_json()["task"]["status"] == "todo"


def test_task_move_reorders_within_and_across_columns(make_authed_client):
    owner_client, _ = make_authed_client("move@example.com", "Mover")
    board_id = owner_client.post(
        "/api/boards", json={"name": "Kanban"}, headers=csrf_headers(owner_client)
    ).get_json()["board"]["id"]

    t1 = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "T1", "status": "todo"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]
    t2 = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "T2", "status": "todo"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]
    t3 = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "T3", "status": "todo"},
        headers=csrf_headers(owner_client),
    ).get_json()["task"]

    # Reorder within same column: move T3 (pos 2) to pos 0 -> order becomes T3, T1, T2
    move_same = owner_client.patch(
        f"/api/boards/{board_id}/tasks/{t3['id']}/move",
        json={"status": "todo", "position": 0, "version": t3["version"]},
        headers=csrf_headers(owner_client),
    )
    assert move_same.status_code == 200
    assert move_same.get_json()["task"]["version"] == 2
    todo_items = owner_client.get(
        f"/api/boards/{board_id}/tasks?status=todo&sort_by=position"
    ).get_json()["items"]
    assert [(i["title"], i["position"]) for i in todo_items] == [
        ("T3", 0),
        ("T1", 1),
        ("T2", 2),
    ]

    # Move T1 (pos 1) across to in_progress (pos 0) -> todo closes gap to T3(0), T2(1)
    move_cross = owner_client.patch(
        f"/api/boards/{board_id}/tasks/{t1['id']}/move",
        json={"status": "in_progress", "position": 0, "version": t1["version"]},
        headers=csrf_headers(owner_client),
    )
    assert move_cross.status_code == 200

    todo_after = owner_client.get(f"/api/boards/{board_id}/tasks?status=todo").get_json()["items"]
    prog_after = owner_client.get(
        f"/api/boards/{board_id}/tasks?status=in_progress"
    ).get_json()["items"]
    assert [(i["title"], i["position"]) for i in todo_after] == [("T3", 0), ("T2", 1)]
    assert [(i["title"], i["position"]) for i in prog_after] == [("T1", 0)]


def test_task_filtering_sorting_and_pagination(make_authed_client):
    ctx = _setup_board_with_roles(make_authed_client)
    board_id = ctx["board_id"]
    owner_client, owner = ctx["owner"]
    _, editor = ctx["editor"]

    yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()

    tasks_payloads = [
        {
            "title": "Alpha urgent overdue",
            "description": "100% critical fix",
            "status": "todo",
            "priority": "urgent",
            "due_date": yesterday,
            "assignee_id": owner["id"],
        },
        {
            "title": "Beta completed past due",
            "description": "Already done",
            "status": "done",
            "priority": "low",
            "due_date": yesterday,
            "assignee_id": editor["id"],
        },
        {
            "title": "Gamma upcoming medium",
            "description": "Normal feature",
            "status": "in_progress",
            "priority": "medium",
            "due_date": tomorrow,
            "assignee_id": None,
        },
        {
            "title": "Delta high no date",
            "description": "Backlog item",
            "status": "review",
            "priority": "high",
            "due_date": None,
            "assignee_id": editor["id"],
        },
    ]
    for p in tasks_payloads:
        res = owner_client.post(
            f"/api/boards/{board_id}/tasks",
            json=p,
            headers=csrf_headers(owner_client),
        )
        assert res.status_code == 201

    # Search q with literal % sign
    q_res = owner_client.get(f"/api/boards/{board_id}/tasks?q=100%25")
    assert q_res.status_code == 200
    assert [i["title"] for i in q_res.get_json()["items"]] == ["Alpha urgent overdue"]

    # Overdue=true excludes status=done even with past due_date
    overdue_res = owner_client.get(f"/api/boards/{board_id}/tasks?overdue=true")
    assert [i["title"] for i in overdue_res.get_json()["items"]] == ["Alpha urgent overdue"]

    # Assignee=unassigned filter
    unassigned_res = owner_client.get(f"/api/boards/{board_id}/tasks?assignee_id=unassigned")
    assert [i["title"] for i in unassigned_res.get_json()["items"]] == ["Gamma upcoming medium"]

    # Sort by priority desc (urgent -> high -> medium -> low)
    prio_res = owner_client.get(f"/api/boards/{board_id}/tasks?sort_by=priority&sort_dir=desc")
    assert [i["priority"] for i in prio_res.get_json()["items"]] == [
        "urgent",
        "high",
        "medium",
        "low",
    ]

    # Pagination
    page1 = owner_client.get(
        f"/api/boards/{board_id}/tasks?sort_by=title&sort_dir=asc&page=1&per_page=2"
    ).get_json()
    page2 = owner_client.get(
        f"/api/boards/{board_id}/tasks?sort_by=title&sort_dir=asc&page=2&per_page=2"
    ).get_json()
    assert page1["pagination"] == {"page": 1, "per_page": 2, "total": 4, "total_pages": 2}
    assert [i["title"] for i in page1["items"]] == [
        "Alpha urgent overdue",
        "Beta completed past due",
    ]
    assert [i["title"] for i in page2["items"]] == [
        "Delta high no date",
        "Gamma upcoming medium",
    ]

    # Invalid filter returns consistent 400 JSON error
    bad_filter = owner_client.get(f"/api/boards/{board_id}/tasks?status=invalid")
    assert bad_filter.status_code == 400
    assert bad_filter.get_json()["error"]["code"] == "VALIDATION_ERROR"
