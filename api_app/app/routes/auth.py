from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import create_access_token
from ..models import Employee
from ..utils.decorators import login_required_api
from ..utils.auth import get_current_user

auth_bp = Blueprint("auth", __name__)


@auth_bp.post("/login")
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return jsonify(error="bad_request", message="Email and password are required."), 400

    user = Employee.query.filter_by(email=email).first()
    if user is None or not user.is_active or not user.check_password(password):
        current_app.logger.warning("Login failed | email=%s ip=%s", email, request.remote_addr)
        return jsonify(error="unauthorized", message="Invalid email or password."), 401

    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role})
    current_app.logger.info("Login success | user_id=%s role=%s", user.id, user.role)
    return jsonify(access_token=token, user=user.to_dict()), 200


@auth_bp.get("/me")
@login_required_api
def me():
    return jsonify(user=get_current_user().to_dict()), 200