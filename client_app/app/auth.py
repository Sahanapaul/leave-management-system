from functools import wraps
from flask import current_app, jsonify, redirect, request, session, url_for


def is_authenticated():
    return bool(session.get("access_token") and session.get("user"))


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_authenticated():
            return redirect(url_for("main.login_page"))
        return fn(*args, **kwargs)
    return wrapper


def ajax_login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not is_authenticated():
            current_app.logger.warning(
                "Unauthenticated AJAX call blocked | %s %s", request.method, request.path
            )
            return jsonify(
                error="unauthorized",
                message="Please log in to continue.",
                redirect=url_for("main.login_page"),
            ), 401
        return fn(*args, **kwargs)
    return wrapper
