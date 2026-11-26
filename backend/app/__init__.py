import os
from dotenv import load_dotenv
from flask import Flask
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import CONFIG_MAP
from app.extensions import cors, db, migrate
from app.routes import register_blueprints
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
    cors.init_app(
        app,
        resources={r"/api/*": {"origins": [app.config["FRONTEND_ORIGIN"]]}},
        supports_credentials=True,
    )

    _configure_sqlite_foreign_keys(app)

    # Import models so Alembic/Flask-Migrate detects all tables.
    from app import models  # noqa: F401

    register_blueprints(app)
    register_error_handlers(app)

    return app
