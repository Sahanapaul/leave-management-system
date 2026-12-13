from flask import Flask, jsonify
from .config import Config
from .extensions import db, migrate, jwt, cache
from .logging_config import configure_logging
from .cli import create_admin, create_employee, seed_demo


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if not app.config.get("JWT_SECRET_KEY") or not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY and JWT_SECRET_KEY must be set in .env")

    configure_logging(app)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cache.init_app(app)

    from . import models  # noqa: F401

    from .errors import register_error_handlers
    from .routes.auth import auth_bp

    register_error_handlers(app)
    app.register_blueprint(auth_bp, url_prefix="/api/auth")

    from .routes.leaves import leaves_bp
    app.register_blueprint(leaves_bp, url_prefix="/api")
    app.cli.add_command(create_admin)
    app.cli.add_command(create_employee)
    app.cli.add_command(seed_demo)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"}), 200

    app.logger.info(
        "API started | testing=%s db=%s cache=%s ttl=%ss",
        app.config["TESTING"],
        app.config["SQLALCHEMY_DATABASE_URI"].split("///")[0],
        app.config["CACHE_TYPE"],
        app.config["CACHE_DEFAULT_TIMEOUT"],
    )
    return app

