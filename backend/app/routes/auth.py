from flask import Blueprint, current_app, jsonify
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    unset_jwt_cookies,
)

from app.extensions import limiter
from app.services.auth_service import (
    authenticate_user,
    get_user_by_id,
    register_user,
    revoke_token,
)
from app.sockets import disconnect_user_sockets
from app.utils.errors import ApiError
from app.utils.validators import (
    require_json_body,
    validate_email,
    validate_name,
    validate_password,
)

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _set_auth_cookies(response, access_token: str) -> None:
    """Attach 24h HttpOnly JWT and CSRF cookies matching JWT_ACCESS_TOKEN_EXPIRES."""
    max_age = int(current_app.config["JWT_ACCESS_TOKEN_EXPIRES"].total_seconds())
    set_access_cookies(response, access_token, max_age=max_age)


@auth_bp.post("/register")
@limiter.limit("5 per minute")
def register():
    """Register a new user account and set HttpOnly JWT + CSRF cookies."""
    data = require_json_body()
    email = validate_email(data.get("email"))
    name = validate_name(data.get("name"))
    password = validate_password(data.get("password"))

    user = register_user(email=email, name=name, password=password)
    access_token = create_access_token(identity=str(user.id))

    response = jsonify({"user": user.to_dict()})
    _set_auth_cookies(response, access_token)
    return response, 201


@auth_bp.post("/login")
@limiter.limit("5 per minute")
def login():
    """Authenticate an existing user and set HttpOnly JWT + CSRF cookies."""
    data = require_json_body()
    email = validate_email(data.get("email"))
    password = data.get("password")
    if not isinstance(password, str) or not password:
        raise ApiError("Password is required.", 400, "VALIDATION_ERROR")

    user = authenticate_user(email=email, password=password)
    access_token = create_access_token(identity=str(user.id))

    response = jsonify({"user": user.to_dict()})
    _set_auth_cookies(response, access_token)
    return response, 200


@auth_bp.post("/logout")
@jwt_required()
def logout():
    """Revoke the current token, disconnect active sockets, and clear cookies."""
    jwt_payload = get_jwt()
    revoke_token(jwt_payload)
    disconnect_user_sockets(int(jwt_payload["sub"]))
    response = jsonify({"message": "Logged out successfully."})
    unset_jwt_cookies(response)
    return response, 200


@auth_bp.get("/me")
@jwt_required()
def me():
    """Return the currently authenticated user's profile."""
    user_id = int(get_jwt_identity())
    user = get_user_by_id(user_id)
    if not user:
        raise ApiError("User account not found.", 401, "UNAUTHORIZED")
    return jsonify({"user": user.to_dict()}), 200
