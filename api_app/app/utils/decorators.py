from functools import wraps
from flask import jsonify, request, current_app
from flask_jwt_extended import verify_jwt_in_request
from .auth import get_current_user


def login_required_api(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        verify_jwt_in_request()
        user = get_current_user()
        if user is None or not user.is_active:
            return jsonify(error="unauthorized", message="Authentication required."), 401
        return fn(*args, **kwargs)
    return wrapper


def roles_required(*roles):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if user is None or not user.is_active:
                return jsonify(error="unauthorized", message="Authentication required."), 401
            if user.role not in roles:
                current_app.logger.warning(
                    "Authorization denied | user_id=%s role=%s required=%s %s %s",
                    user.id, user.role, "/".join(roles), request.method, request.path,
                )
                return jsonify(error="forbidden", message="You do not have permission for this action."), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator