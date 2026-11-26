import pytest

from app import create_app
from app.extensions import db


@pytest.fixture()
def app():
    """Create an isolated app with an in-memory SQLite database per test."""
    test_app = create_app("testing")
    with test_app.app_context():
        db.create_all()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Flask test client for making HTTP requests without running a server."""
    return app.test_client()
