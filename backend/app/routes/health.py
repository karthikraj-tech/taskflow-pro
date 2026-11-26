from flask import Blueprint, jsonify

health_bp = Blueprint("health", __name__, url_prefix="/api")


@health_bp.get("/health")
def health_check():
    """Return a lightweight health status without querying the database."""
    return jsonify({"status": "ok"}), 200
