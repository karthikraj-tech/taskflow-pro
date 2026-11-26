from app.models import Task
from tests.conftest import csrf_headers


def _create_board(client, name: str = "Project Alpha") -> dict:
    res = client.post("/api/boards", json={"name": name}, headers=csrf_headers(client))
    assert res.status_code == 201
    return res.get_json()["board"]


def test_boards_require_authentication(client):
    assert client.get("/api/boards").status_code == 401
    assert client.post("/api/boards", json={"name": "Nope"}).status_code == 401


def test_board_crud_and_role_permissions(make_authed_client):
    owner_client, owner = make_authed_client("owner@example.com", "Owner")
    editor_client, editor = make_authed_client("editor@example.com", "Editor")
    viewer_client, viewer = make_authed_client("viewer@example.com", "Viewer")
    outsider_client, _ = make_authed_client("outsider@example.com", "Outsider")

    board = _create_board(owner_client, "Sprint Board")
    board_id = board["id"]
    assert board["my_role"] == "owner"

    # Owner adds editor and viewer by email (case-insensitive)
    add_editor = owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": "  EDITOR@example.com ", "role": "editor"},
        headers=csrf_headers(owner_client),
    )
    assert add_editor.status_code == 201
    assert add_editor.get_json()["member"]["role"] == "editor"

    add_viewer = owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": "viewer@example.com", "role": "viewer"},
        headers=csrf_headers(owner_client),
    )
    assert add_viewer.status_code == 201

    # Non-member gets 404 on board and members so board IDs reveal nothing
    assert outsider_client.get(f"/api/boards/{board_id}").status_code == 404
    assert outsider_client.get(f"/api/boards/{board_id}/members").status_code == 404
    assert (
        outsider_client.patch(
            f"/api/boards/{board_id}",
            json={"name": "Hijack"},
            headers=csrf_headers(outsider_client),
        ).status_code
        == 404
    )
    assert (
        outsider_client.delete(
            f"/api/boards/{board_id}",
            headers=csrf_headers(outsider_client),
        ).status_code
        == 404
    )

    # Viewer and editor can read board & members, but get 403 on board/member admin actions
    for member_client in (viewer_client, editor_client):
        assert member_client.get(f"/api/boards/{board_id}").status_code == 200
        assert member_client.get(f"/api/boards/{board_id}/members").status_code == 200
        assert (
            member_client.patch(
                f"/api/boards/{board_id}",
                json={"name": "Renamed"},
                headers=csrf_headers(member_client),
            ).status_code
            == 403
        )
        assert (
            member_client.post(
                f"/api/boards/{board_id}/members",
                json={"email": "outsider@example.com", "role": "viewer"},
                headers=csrf_headers(member_client),
            ).status_code
            == 403
        )
        assert (
            member_client.delete(
                f"/api/boards/{board_id}",
                headers=csrf_headers(member_client),
            ).status_code
            == 403
        )

    # Owner can rename and list boards
    renamed = owner_client.patch(
        f"/api/boards/{board_id}",
        json={"name": "Sprint Board v2"},
        headers=csrf_headers(owner_client),
    )
    assert renamed.status_code == 200
    assert renamed.get_json()["board"]["name"] == "Sprint Board v2"

    # Owner's GET /api/boards shows board counts
    listed = owner_client.get("/api/boards").get_json()["boards"]
    assert len(listed) == 1
    assert listed[0]["member_count"] == 3

    # Owner can delete board
    deleted = owner_client.delete(f"/api/boards/{board_id}", headers=csrf_headers(owner_client))
    assert deleted.status_code == 200
    assert owner_client.get(f"/api/boards/{board_id}").status_code == 404


def test_last_owner_protection_and_member_edge_cases(make_authed_client):
    owner_client, owner = make_authed_client("main_owner@example.com", "Main Owner")
    co_client, co_user = make_authed_client("co@example.com", "Co User")

    board = _create_board(owner_client, "Ownership Test")
    board_id = board["id"]

    # Adding unregistered email returns 404
    missing_user = owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": "ghost@example.com", "role": "viewer"},
        headers=csrf_headers(owner_client),
    )
    assert missing_user.status_code == 404

    # Add second user as editor, duplicate returns 409
    assert (
        owner_client.post(
            f"/api/boards/{board_id}/members",
            json={"email": "co@example.com", "role": "editor"},
            headers=csrf_headers(owner_client),
        ).status_code
        == 201
    )
    assert (
        owner_client.post(
            f"/api/boards/{board_id}/members",
            json={"email": "co@example.com", "role": "viewer"},
            headers=csrf_headers(owner_client),
        ).status_code
        == 409
    )

    # Last owner cannot be downgraded or removed
    downgrade_last = owner_client.patch(
        f"/api/boards/{board_id}/members/{owner['id']}",
        json={"role": "editor"},
        headers=csrf_headers(owner_client),
    )
    assert downgrade_last.status_code == 400
    assert downgrade_last.get_json()["error"]["code"] == "LAST_OWNER_PROTECTED"

    remove_last = owner_client.delete(
        f"/api/boards/{board_id}/members/{owner['id']}",
        headers=csrf_headers(owner_client),
    )
    assert remove_last.status_code == 400
    assert remove_last.get_json()["error"]["code"] == "LAST_OWNER_PROTECTED"

    # Promote second user to owner; now main owner CAN be downgraded, leaving co_user as last owner
    promote = owner_client.patch(
        f"/api/boards/{board_id}/members/{co_user['id']}",
        json={"role": "owner"},
        headers=csrf_headers(owner_client),
    )
    assert promote.status_code == 200
    assert promote.get_json()["member"]["role"] == "owner"

    demote_first = owner_client.patch(
        f"/api/boards/{board_id}/members/{owner['id']}",
        json={"role": "editor"},
        headers=csrf_headers(owner_client),
    )
    assert demote_first.status_code == 200

    # Now co_user is the last owner and cannot remove themselves
    cant_remove_co = co_client.delete(
        f"/api/boards/{board_id}/members/{co_user['id']}",
        headers=csrf_headers(co_client),
    )
    assert cant_remove_co.status_code == 400
    assert cant_remove_co.get_json()["error"]["code"] == "LAST_OWNER_PROTECTED"


def test_removing_member_unassigns_their_tasks(make_authed_client):
    owner_client, _ = make_authed_client("o2@example.com", "Owner 2")
    _, editor = make_authed_client("e2@example.com", "Editor 2")

    board = _create_board(owner_client, "Unassign Test")
    board_id = board["id"]
    owner_client.post(
        f"/api/boards/{board_id}/members",
        json={"email": "e2@example.com", "role": "editor"},
        headers=csrf_headers(owner_client),
    )

    task_res = owner_client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "Assigned Task", "assignee_id": editor["id"]},
        headers=csrf_headers(owner_client),
    )
    assert task_res.status_code == 201
    task_id = task_res.get_json()["task"]["id"]

    rem_res = owner_client.delete(
        f"/api/boards/{board_id}/members/{editor['id']}",
        headers=csrf_headers(owner_client),
    )
    assert rem_res.status_code == 200

    task = Task.query.filter_by(id=task_id).first()
    assert task.assignee_id is None
