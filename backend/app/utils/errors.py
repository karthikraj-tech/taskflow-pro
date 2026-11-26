from flask import jsonify
from flask_jwt_extended.exceptions import CSRFError, JWTExtendedException
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """Structured application error that serializes cleanly to JSON."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        code: str = "BAD_REQUEST",
        extra: dict | None = None,
    ):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.extra = extra or {}


def register_error_handlers(app) -> None:
    """Attach global JSON error handlers that never leak stack traces."""

    @app.errorhandler(ApiError)
    def handle_api_error(err: ApiError):
        payload = {"error": {"code": err.code, "message": err.message}}
        if err.extra:
            payload.update(err.extra)
        return jsonify(payload), err.status_code

    @app.errorhandler(CSRFError)
    def handle_csrf_error(err: CSRFError):
        return (
            jsonify(
                {
                    "error": {
                        "code": "CSRF_ERROR",
                        "message": str(err) or "Missing or invalid CSRF token.",
                    }
                }
            ),
            401,
        )

    @app.errorhandler(JWTExtendedException)
    def handle_jwt_exception(err: JWTExtendedException):
        return (
            jsonify({"error": {"code": "UNAUTHORIZED", "message": str(err)}}),
            401,
        )

    @app.errorhandler(HTTPException)
    def handle_http_exception(err: HTTPException):
        code = (err.name or "HTTP_ERROR").upper().replace(" ", "_")
        return (
            jsonify({"error": {"code": code, "message": err.description}}),
            err.code or 500,
        )

    @app.errorhandler(Exception)
    def handle_unexpected_error(err: Exception):
        app.logger.exception("Unhandled server exception")
        return (
            jsonify(
                {
                    "error": {
                        "code": "INTERNAL_SERVER_ERROR",
                        "message": "An unexpected error occurred.",
                    }
                }
            ),
            500,
        )
