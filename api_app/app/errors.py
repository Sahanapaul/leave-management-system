from flask import jsonify, current_app
from werkzeug.exceptions import HTTPException
from .extensions import jwt


def register_error_handlers(app):
    @app.errorhandler(HTTPException)
    def handle_http(e):
        return jsonify(error=e.name.lower().replace(" ", "_"), message=e.description), e.code

    @app.errorhandler(Exception)
    def handle_unexpected(e):
        current_app.logger.exception("Unexpected error: %s", e)
        return jsonify(error="server_error", message="An unexpected error occurred."), 500

    @jwt.unauthorized_loader
    def missing_token(reason):
        current_app.logger.warning("Missing/invalid auth header")
        return jsonify(error="unauthorized", message="Authentication required."), 401

    @jwt.invalid_token_loader
    def invalid_token(reason):
        current_app.logger.warning("Invalid token presented")
        return jsonify(error="unauthorized", message="Invalid token."), 401

    @jwt.expired_token_loader
    def expired_token(jwt_header, jwt_payload):
        current_app.logger.info("Expired token presented | user_id=%s", jwt_payload.get("sub"))
        return jsonify(error="token_expired", message="Session expired. Please log in again."), 401