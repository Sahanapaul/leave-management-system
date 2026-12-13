from flask import Flask, jsonify, request
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.exceptions import HTTPException

from .config import Config
from .logging_config import configure_logging

csrf = CSRFProtect()


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY must be set in client_app/.env")

    configure_logging(app)
    csrf.init_app(app)

    from .routes import main_bp
    app.register_blueprint(main_bp)

    @app.errorhandler(CSRFError)
    def handle_csrf(e):
        app.logger.warning("CSRF validation failed | %s %s reason=%s", request.method, request.path, e.description)
        return jsonify(error="csrf_failed", message="Security token missing or invalid. Please refresh the page."), 400

    @app.errorhandler(Exception)
    def handle_error(e):
        if isinstance(e, HTTPException):
            return e
        app.logger.exception("Unexpected client error: %s", e)
        if request.path.startswith("/ajax") or request.is_json:
            return jsonify(error="server_error", message="An unexpected error occurred."), 500
        return "An unexpected error occurred.", 500

    app.logger.info(
        "Client started | testing=%s api_base_url=%s cookie_secure=%s",
        app.config["TESTING"],
        app.config["API_BASE_URL"],
        app.config["SESSION_COOKIE_SECURE"],
    )
    return app
