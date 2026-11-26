import os
from datetime import timedelta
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


class BaseConfig:
    """Shared defaults across all environments."""

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # Flask-JWT-Extended: HttpOnly cookies with CSRF double-submit protection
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
        self.FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:5173")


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
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }

    def __init__(self):
        super().__init__()
        secret_key = os.environ.get("SECRET_KEY")
        jwt_secret = os.environ.get("JWT_SECRET_KEY")
        database_url = os.environ.get("DATABASE_URL")

        if not secret_key or secret_key.startswith("dev-only") or secret_key.startswith("replace-"):
            raise RuntimeError("SECRET_KEY must be set to a strong secret in production.")
        if not jwt_secret or jwt_secret.startswith("dev-only") or jwt_secret.startswith("replace-"):
            raise RuntimeError("JWT_SECRET_KEY must be set to a strong secret in production.")
        if not database_url:
            raise RuntimeError("DATABASE_URL must be set in production.")

        self.SECRET_KEY = secret_key
        self.JWT_SECRET_KEY = jwt_secret
        self.SQLALCHEMY_DATABASE_URI = normalize_database_url(database_url)


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
