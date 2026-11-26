import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

# Load .env before configuration classes read environment variables.
load_dotenv()


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs use the psycopg 3 driver."""
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def _is_missing_or_placeholder(value: str | None) -> bool:
    if not value or not value.strip():
        return True
    lowered = value.strip().lower()
    return lowered.startswith("dev-only") or lowered.startswith("replace-")


class BaseConfig:
    """Shared defaults across all environments."""

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}
    MAX_CONTENT_LENGTH = 1 * 1024 * 1024  # 1 MB request size limit
    ENABLE_PROXY_FIX = False

    # Flask-JWT-Extended: 24h HttpOnly cookie with CSRF double-submit protection
    JWT_TOKEN_LOCATION = ["cookies"]
    JWT_ACCESS_COOKIE_NAME = "access_token_cookie"
    JWT_ACCESS_CSRF_COOKIE_NAME = "csrf_access_token"
    JWT_ACCESS_CSRF_HEADER_NAME = "X-CSRF-TOKEN"
    JWT_COOKIE_HTTPONLY = True
    JWT_COOKIE_SAMESITE = "Lax"
    JWT_COOKIE_SECURE = False
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_CSRF_IN_COOKIES = True
    JWT_CSRF_METHODS = ["POST", "PUT", "PATCH", "DELETE"]
    JWT_SESSION_COOKIE = False
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=24)

    # Flask-Limiter defaults
    RATELIMIT_STORAGE_URI = "memory://"
    RATELIMIT_HEADERS_ENABLED = True

    def __init__(self):
        self.SECRET_KEY = os.environ.get(
            "SECRET_KEY", "dev-only-insecure-secret-key-change-in-production"
        )
        self.JWT_SECRET_KEY = os.environ.get(
            "JWT_SECRET_KEY", "dev-only-insecure-jwt-key-change-in-production"
        )
        self.APP_ORIGIN = os.environ.get(
            "APP_ORIGIN",
            os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173"),
        ).strip().rstrip("/")
        default_dist = str(Path(__file__).resolve().parents[2] / "frontend" / "dist")
        self.FRONTEND_DIST_DIR = os.environ.get("FRONTEND_DIST_DIR", default_dist)


class DevelopmentConfig(BaseConfig):
    """Local development settings (reads DATABASE_URL from .env)."""

    DEBUG = True

    def __init__(self):
        super().__init__()
        self.SQLALCHEMY_DATABASE_URI = normalize_database_url(
            os.environ.get("DATABASE_URL", "sqlite:///taskflow_dev.db")
        )
        if self.SQLALCHEMY_DATABASE_URI.startswith("postgresql"):
            self.SQLALCHEMY_ENGINE_OPTIONS = {
                "pool_pre_ping": True,
                "pool_recycle": 300,
            }


class TestingConfig(BaseConfig):
    """In-memory SQLite configuration for automated pytest runs."""

    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}


class ProductionConfig(BaseConfig):
    """Production configuration for Render + Neon PostgreSQL."""

    DEBUG = False
    JWT_COOKIE_SECURE = True
    ENABLE_PROXY_FIX = True
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    def __init__(self):
        super().__init__()
        secret_key = os.environ.get("SECRET_KEY")
        jwt_secret = os.environ.get("JWT_SECRET_KEY")
        database_url = os.environ.get("DATABASE_URL")
        app_origin = os.environ.get("APP_ORIGIN")

        missing = []
        if _is_missing_or_placeholder(secret_key):
            missing.append("SECRET_KEY")
        if _is_missing_or_placeholder(jwt_secret):
            missing.append("JWT_SECRET_KEY")
        if _is_missing_or_placeholder(database_url):
            missing.append("DATABASE_URL")
        if _is_missing_or_placeholder(app_origin):
            missing.append("APP_ORIGIN")

        if missing:
            raise RuntimeError(
                f"Missing required production environment variable(s): {', '.join(missing)}"
            )

        self.SECRET_KEY = secret_key.strip()
        self.JWT_SECRET_KEY = jwt_secret.strip()
        self.SQLALCHEMY_DATABASE_URI = normalize_database_url(database_url.strip())
        self.APP_ORIGIN = app_origin.strip().rstrip("/")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
