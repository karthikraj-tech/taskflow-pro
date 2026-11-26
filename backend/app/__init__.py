import os
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, abort, jsonify, request, send_from_directory
from sqlalchemy import event
from sqlalchemy.engine import Engine
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import safe_join

from app.config import CONFIG_MAP
from app.extensions import cors, db, jwt, limiter, migrate, socketio
from app.routes import register_blueprints
from app.services.auth_service import is_token_revoked
from app.utils.errors import register_error_handlers


def _configure_sqlite_foreign_keys(app: Flask) -> None:
    """Enable foreign-key cascades in SQLite to match PostgreSQL behavior."""
    if not app.config["SQLALCHEMY_DATABASE_URI"].startswith("sqlite"):
        return

    with app.app_context():
        @event.listens_for(Engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            if dbapi_connection.__class__.__module__.startswith("sqlite3"):
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()


def _register_jwt_callbacks() -> None:
    """Configure JSON responses and blocklist checks for Flask-JWT-Extended."""

    @jwt.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload):
        return is_token_revoked(jwt_payload["jti"])

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return (
            jsonify(
                {
                    "error": {
                        "code": "TOKEN_EXPIRED",
                        "message": "Your session has expired. Please log in again.",
                    }
                }
            ),
            401,
        )

    @jwt.invalid_token_loader
    def invalid_token_callback(_reason):
        return (
            jsonify(
                {
                    "error": {
                        "code": "INVALID_TOKEN",
                        "message": "Invalid authentication token.",
                    }
                }
            ),
            401,
        )

    @jwt.unauthorized_loader
    def missing_token_callback(reason):
        return (
            jsonify(
                {
                    "error": {
                        "code": "UNAUTHORIZED",
                        "message": reason or "Authentication required.",
                    }
                }
            ),
            401,
        )

    @jwt.revoked_token_loader
    def revoked_token_callback(_jwt_header, _jwt_payload):
        return (
            jsonify(
                {
                    "error": {
                        "code": "TOKEN_REVOKED",
                        "message": "Token has been revoked. Please log in again.",
                    }
                }
            ),
            401,
        )


def _register_security_headers(app: Flask) -> None:
    """Attach standard HTTP security headers to every response."""
    csp = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; "
        "font-src 'self' data:; "
        "connect-src 'self' ws: wss:; "
        "frame-ancestors 'none'; "
        "base-uri 'self'; "
        "form-action 'self'"
    )

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault("Content-Security-Policy", csp)
        if request.is_secure or not app.debug and not app.testing:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        if request.path.startswith("/api/auth/"):
            response.headers["Cache-Control"] = "no-store"
        return response


def _register_spa_routes(app: Flask) -> None:
    """Serve built React frontend files with SPA fallback while keeping /api 404s as JSON."""

    @app.get("/", defaults={"path": ""})
    @app.get("/<path:path>")
    def serve_frontend(path: str):
        if path == "api" or path.startswith("api/") or path.startswith("socket.io"):
            abort(404)

        dist_dir = Path(app.config["FRONTEND_DIST_DIR"]).resolve()
        if not dist_dir.is_dir():
            abort(404)

        if path:
            safe_path = safe_join(str(dist_dir), path)
            if safe_path and os.path.isfile(safe_path):
                return send_from_directory(dist_dir, path)

        index_file = dist_dir / "index.html"
        if index_file.is_file():
            return send_from_directory(dist_dir, "index.html")

        abort(404)


def create_app(config_name: str | None = None) -> Flask:
    """Application factory creating a configured Flask instance."""
    load_dotenv()

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    config_obj = config_cls()

    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_obj)

    if app.config.get("ENABLE_PROXY_FIX"):
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": [app.config["APP_ORIGIN"]]}},
        supports_credentials=True,
    )
    socketio.init_app(
        app,
        async_mode="threading",
        cors_allowed_origins=[app.config["APP_ORIGIN"]],
    )

    _register_jwt_callbacks()
    _configure_sqlite_foreign_keys(app)

    # Import models so Alembic/Flask-Migrate detects all tables, and register socket handlers once.
    from app import models  # noqa: F401
    from app.sockets import handlers as _socket_handlers  # noqa: F401

    register_blueprints(app)
    _register_security_headers(app)
    _register_spa_routes(app)
    register_error_handlers(app)

    return app
