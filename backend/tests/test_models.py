import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.config import normalize_database_url
from app.extensions import db
from app.models import Activity, Board, BoardMember, Comment, Task, User


def test_all_tables_and_indexes_exist(app):
    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())
    assert {"users", "boards", "board_members", "tasks", "comments", "activities"}.issubset(tables)

    task_indexes = {idx["name"] for idx in inspector.get_indexes("tasks")}
    assert {
        "ix_tasks_board_status_pos",
        "ix_tasks_board_priority",
        "ix_tasks_board_assignee",
        "ix_tasks_board_due_date",
    }.issubset(task_indexes)


def test_normalize_database_url_converts_postgres_schemes():
    assert normalize_database_url("postgresql://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("postgres://u:p@host/db") == "postgresql+psycopg://u:p@host/db"
    assert normalize_database_url("sqlite:///local.db") == "sqlite:///local.db"


def test_constraints_and_cascade_deletes(app):
    user = User(email="alice@example.com", name="Alice", password_hash="hashed")
    db.session.add(user)
    db.session.commit()

    board = Board(name="Sprint 1", owner_id=user.id)
    db.session.add(board)
    db.session.commit()

    member = BoardMember(board_id=board.id, user_id=user.id, role="owner", added_by=user.id)
    task = Task(board_id=board.id, title="Setup repo", created_by=user.id)
    db.session.add_all([member, task])
    db.session.commit()

    comment = Comment(task_id=task.id, author_id=user.id, body="Looks good")
    activity = Activity(
        board_id=board.id,
        task_id=task.id,
        actor_id=user.id,
        action="task_created",
        details={"title": "Setup repo"},
    )
    db.session.add_all([comment, activity])
    db.session.commit()

    # Duplicate membership violates unique constraint
    dup_member = BoardMember(board_id=board.id, user_id=user.id, role="editor")
    db.session.add(dup_member)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    # Invalid task status violates check constraint
    bad_task = Task(board_id=board.id, title="Bad status", status="unknown")
    db.session.add(bad_task)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()

    # Deleting board cascades to members, tasks, comments, and activities
    db.session.delete(board)
    db.session.commit()
    assert BoardMember.query.count() == 0
    assert Task.query.count() == 0
    assert Comment.query.count() == 0
    assert Activity.query.count() == 0
