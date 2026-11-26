from datetime import timedelta

from flask_jwt_extended import create_access_token

from app.models import User
from tests.conftest import get_cookie_value


def test_register_success_sets_cookies_and_normalizes_email(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": "  Alice.Smith@Example.COM ",
            "name": "  Alice Smith  ",
            "password": "Password123",
        },
    )
    assert response.status_code == 201
    data = response.get_json()
    assert data["user"]["email"] == "alice.smith@example.com"
    assert data["user"]["name"] == "Alice Smith"
    assert "password_hash" not in data["user"]

    access_cookie = client.get_cookie("access_token_cookie")
    csrf_cookie = client.get_cookie("csrf_access_token")
    assert access_cookie is not None
    assert access_cookie.http_only is True
    assert access_cookie.max_age == 86400
    assert csrf_cookie is not None
    assert csrf_cookie.http_only is False
    assert csrf_cookie.max_age == 86400


def test_register_duplicate_email_returns_409(client):
    payload = {
        "email": "dup@example.com",
        "name": "First User",
        "password": "Password123",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/auth/register",
        json={
            "email": "DUP@Example.com",
            "name": "Second User",
            "password": "Password123",
        },
    )
    assert second.status_code == 409
    assert second.get_json()["error"]["code"] == "EMAIL_EXISTS"


def test_login_success_and_me_endpoint(client):
    client.post(
        "/api/auth/register",
        json={"email": "bob@example.com", "name": "Bob", "password": "Password123"},
    )
    # Clear cookies by logging out with CSRF first
    csrf = get_cookie_value(client, "csrf_access_token")
    logout_res = client.post("/api/auth/logout", headers={"X-CSRF-TOKEN": csrf})
    assert logout_res.status_code == 200

    login_res = client.post(
        "/api/auth/login",
        json={"email": "  BOB@example.com ", "password": "Password123"},
    )
    assert login_res.status_code == 200
    assert login_res.get_json()["user"]["email"] == "bob@example.com"
    assert client.get_cookie("access_token_cookie").max_age == 86400
    assert client.get_cookie("csrf_access_token").max_age == 86400

    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.get_json()["user"]["email"] == "bob@example.com"


def test_login_wrong_password_returns_401(client):
    client.post(
        "/api/auth/register",
        json={"email": "carol@example.com", "name": "Carol", "password": "Password123"},
    )
    res = client.post(
        "/api/auth/login",
        json={"email": "carol@example.com", "password": "WrongPassword99"},
    )
    assert res.status_code == 401
    assert res.get_json()["error"]["code"] == "INVALID_CREDENTIALS"


def test_me_missing_token_returns_401(client):
    res = client.get("/api/auth/me")
    assert res.status_code == 401
    assert res.get_json()["error"]["code"] == "UNAUTHORIZED"


def test_logout_missing_csrf_token_returns_401(client):
    client.post(
        "/api/auth/register",
        json={"email": "dave@example.com", "name": "Dave", "password": "Password123"},
    )
    res = client.post("/api/auth/logout")
    assert res.status_code == 401
    assert res.get_json()["error"]["code"] == "CSRF_ERROR"


def test_logout_revokes_token_even_if_cookie_replayed(client):
    client.post(
        "/api/auth/register",
        json={"email": "eve@example.com", "name": "Eve", "password": "Password123"},
    )
    old_cookie_value = get_cookie_value(client, "access_token_cookie")
    csrf = get_cookie_value(client, "csrf_access_token")

    logout_res = client.post("/api/auth/logout", headers={"X-CSRF-TOKEN": csrf})
    assert logout_res.status_code == 200

    # Simulate an attacker replaying the old access cookie after logout
    client.set_cookie("access_token_cookie", old_cookie_value)
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 401
    assert me_res.get_json()["error"]["code"] == "TOKEN_REVOKED"


def test_expired_token_returns_401(app, client):
    client.post(
        "/api/auth/register",
        json={"email": "frank@example.com", "name": "Frank", "password": "Password123"},
    )
    user = User.query.filter_by(email="frank@example.com").first()
    with app.app_context():
        expired_token = create_access_token(
            identity=str(user.id), expires_delta=timedelta(seconds=-5)
        )
    client.set_cookie("access_token_cookie", expired_token)
    res = client.get("/api/auth/me")
    assert res.status_code == 401
    assert res.get_json()["error"]["code"] == "TOKEN_EXPIRED"


def test_login_rate_limit_returns_429(client):
    for _ in range(5):
        res = client.post(
            "/api/auth/login",
            json={"email": "nobody@example.com", "password": "Password123"},
        )
        assert res.status_code == 401

    limited = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert limited.status_code == 429
    assert limited.get_json()["error"]["code"] == "TOO_MANY_REQUESTS"


def test_register_rate_limit_returns_429(client):
    for i in range(5):
        res = client.post(
            "/api/auth/register",
            json={
                "email": f"user{i}@example.com",
                "name": f"User {i}",
                "password": "Password123",
            },
        )
        assert res.status_code == 201

    limited = client.post(
        "/api/auth/register",
        json={
            "email": "user5@example.com",
            "name": "User 5",
            "password": "Password123",
        },
    )
    assert limited.status_code == 429
    assert limited.get_json()["error"]["code"] == "TOO_MANY_REQUESTS"
