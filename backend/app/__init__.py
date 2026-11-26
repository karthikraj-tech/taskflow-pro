import os
from dotenv import load_dotenv
from flask import Flask, jsonify
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import CONFIG_MAP
from app.extensions import cors, db, jwt, limiter, migrate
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


def create_app(config_name: str | None = None) -> Flask:
    """Application factory creating a configured Flask instance."""
    load_dotenv()

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])
    config_obj = config_cls()

    app = Flask(__name__)
    app.config.from_object(config_obj)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    limiter.init_app(app)
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": [app.config["FRONTEND_ORIGIN"]]}},
        supports_credentials=True,
    )

    _register_jwt_callbacks()
    _configure_sqlite_foreign_keys(app)

    # Import models so Alembic/Flask-Migrate detects all tables.
    from app import models  # noqa: F401

    register_blueprints(app)
    register_error_handlers(app)

    return app
