from app.routes.health import health_bp


def register_blueprints(app) -> None:
    """Register all Flask blueprints on the application instance."""
    app.register_blueprint(health_bp)
