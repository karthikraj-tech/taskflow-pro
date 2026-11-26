from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.user import TokenBlocklist, User
from app.utils.errors import ApiError
from app.utils.validators import normalize_email


def register_user(email: str, name: str, password: str) -> User:
    """Create a new user with a normalized email and hashed password."""
    normalized_email = normalize_email(email)
    if User.query.filter_by(email=normalized_email).first():
        raise ApiError("An account with this email already exists.", 409, "EMAIL_EXISTS")

    user = User(
        email=normalized_email,
        name=name.strip(),
        password_hash=generate_password_hash(password),
    )
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        raise ApiError("An account with this email already exists.", 409, "EMAIL_EXISTS")
    return user


def authenticate_user(email: str, password: str) -> User:
    """Verify email and password without leaking which field failed."""
    normalized_email = normalize_email(email)
    user = User.query.filter_by(email=normalized_email).first()
    if not user or not check_password_hash(user.password_hash, password):
        raise ApiError("Invalid email or password.", 401, "INVALID_CREDENTIALS")
    return user


def revoke_token(jwt_payload: dict) -> None:
    """Persist a JWT jti in the blocklist so logout invalidates the token."""
    jti = jwt_payload.get("jti")
    if not jti:
        return

    existing = TokenBlocklist.query.filter_by(jti=jti).first()
    if existing:
        return

    exp_timestamp = jwt_payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
        if exp_timestamp
        else datetime.now(timezone.utc)
    )
    entry = TokenBlocklist(
        jti=jti,
        token_type=jwt_payload.get("type", "access"),
        user_id=int(jwt_payload["sub"]),
        expires_at=expires_at,
    )
    db.session.add(entry)
    db.session.commit()


def is_token_revoked(jti: str) -> bool:
    """Check whether a JWT jti has been revoked."""
    return TokenBlocklist.query.filter_by(jti=jti).first() is not None


def get_user_by_id(user_id: int) -> User | None:
    """Fetch a user by primary key."""
    return db.session.get(User, user_id)
