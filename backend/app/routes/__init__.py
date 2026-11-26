from app.routes.auth import auth_bp
from app.routes.boards import boards_bp
from app.routes.health import health_bp
from app.routes.tasks import tasks_bp


def register_blueprints(app) -> None:
    """Register all Flask blueprints on the application instance."""
    app.register_blueprint(health_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(boards_bp)
    app.register_blueprint(tasks_bp)
