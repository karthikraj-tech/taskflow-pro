from pathlib import Path
import pytest

from app import create_app
from app.config import ProductionConfig


def test_production_config_fails_when_required_vars_missing(monkeypatch):
    required = ("SECRET_KEY", "JWT_SECRET_KEY", "DATABASE_URL", "APP_ORIGIN")
    valid_env = {
        "SECRET_KEY": "a-real-secret-key-that-is-very-long-and-random",
        "JWT_SECRET_KEY": "a-real-jwt-key-that-is-very-long-and-random",
        "DATABASE_URL": "postgresql://user:pass@ep-demo.neon.tech/taskflow?sslmode=require",
        "APP_ORIGIN": "https://taskflow-pro.onrender.com",
    }

    for missing_key in required:
        for k, v in valid_env.items():
            monkeypatch.setenv(k, v)
        monkeypatch.delenv(missing_key, raising=False)
        with pytest.raises(RuntimeError, match=missing_key):
            ProductionConfig()

    # Valid env succeeds and normalizes DATABASE_URL + sets secure cookies + ProxyFix
    for k, v in valid_env.items():
        monkeypatch.setenv(k, v)
    cfg = ProductionConfig()
    assert cfg.SQLALCHEMY_DATABASE_URI.startswith("postgresql+psycopg://")
    assert cfg.JWT_COOKIE_SECURE is True
    assert cfg.ENABLE_PROXY_FIX is True
    assert cfg.SQLALCHEMY_ENGINE_OPTIONS["pool_pre_ping"] is True


def test_security_headers_and_request_size_limit(app, client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers["X-Content-Type-Options"] == "nosniff"
    assert res.headers["X-Frame-Options"] == "DENY"
    assert res.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "Content-Security-Policy" in res.headers

    # Auth endpoints must not be cached
    auth_res = client.get("/api/auth/me")
    assert auth_res.headers.get("Cache-Control") == "no-store"

    # Oversized payload (> 1 MB) returns structured JSON 413 error
    oversized = b"x" * (app.config["MAX_CONTENT_LENGTH"] + 1024)
    too_large = client.post(
        "/api/auth/login",
        data=oversized,
        content_type="application/json",
    )
    assert too_large.status_code == 413
    assert "error" in too_large.get_json()


def test_spa_serving_and_unknown_api_404(tmp_path, monkeypatch):
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>TaskFlow SPA</body></html>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")

    monkeypatch.setenv("FRONTEND_DIST_DIR", str(dist_dir))
    test_app = create_app("testing")
    test_client = test_app.test_client()

    # Root and nested React routes return index.html
    root_res = test_client.get("/")
    assert root_res.status_code == 200
    assert b"TaskFlow SPA" in root_res.data

    route_res = test_client.get("/boards/42")
    assert route_res.status_code == 200
    assert b"TaskFlow SPA" in route_res.data

    # Built asset is served directly
    asset_res = test_client.get("/assets/app.js")
    assert asset_res.status_code == 200
    assert b"console.log('ok')" in asset_res.data

    # Unknown /api route still returns JSON 404 (not index.html)
    api_404 = test_client.get("/api/nonexistent")
    assert api_404.status_code == 404
    assert api_404.get_json()["error"]["code"] == "NOT_FOUND"


def test_proxy_fix_reads_forwarded_proto_and_ip(monkeypatch):
    from flask import jsonify, request

    monkeypatch.setenv("SECRET_KEY", "a-real-secret-key-that-is-very-long-and-random")
    monkeypatch.setenv("JWT_SECRET_KEY", "a-real-jwt-key-that-is-very-long-and-random")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("APP_ORIGIN", "https://taskflow-pro.onrender.com")

    prod_app = create_app("production")

    @prod_app.get("/api/_proxy_check")
    def _proxy_check():
        return jsonify({"remote_addr": request.remote_addr, "scheme": request.scheme})

    prod_client = prod_app.test_client()
    res = prod_client.get(
        "/api/_proxy_check",
        environ_base={"REMOTE_ADDR": "10.0.0.1"},
        headers={
            "X-Forwarded-For": "203.0.113.55",
            "X-Forwarded-Proto": "https",
            "X-Forwarded-Host": "taskflow-pro.onrender.com",
        },
    )
    assert res.status_code == 200
    assert res.get_json() == {"remote_addr": "203.0.113.55", "scheme": "https"}
    assert "Strict-Transport-Security" in res.headers
