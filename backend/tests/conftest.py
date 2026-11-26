import pytest

from app import create_app
from app.extensions import db, limiter
from app.services.auth_service import register_user
from app.sockets import clear_socket_registry


@pytest.fixture()
def app():
    """Create an isolated app with an in-memory SQLite database per test."""
    test_app = create_app("testing")
    with test_app.app_context():
        limiter.reset()
        clear_socket_registry()
        db.create_all()
        yield test_app
        clear_socket_registry()
        limiter.reset()
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    """Flask test client for making HTTP requests without running a server."""
    return app.test_client()


def get_cookie_value(client, cookie_name: str) -> str | None:
    """Read a cookie value from the Flask test client cookie jar."""
    cookie = client.get_cookie(cookie_name)
    return cookie.value if cookie else None


def csrf_headers(client) -> dict[str, str]:
    """Build X-CSRF-TOKEN header dictionary from the client's CSRF cookie."""
    token = get_cookie_value(client, "csrf_access_token")
    return {"X-CSRF-TOKEN": token} if token else {}


@pytest.fixture()
def make_authed_client(app):
    """Factory returning an authenticated test client and user dict for a fresh user."""

    def _factory(email: str, name: str = "Test User", password: str = "Password123"):
        user = register_user(email=email, name=name, password=password)
        user_client = app.test_client()
        limiter.reset()
        res = user_client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
        )
        assert res.status_code == 200
        return user_client, user.to_dict()

    return _factory
