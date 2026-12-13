from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for

from .api_client import call_api
from .auth import ajax_login_required, is_authenticated, login_required

main_bp = Blueprint("main", __name__)


def _proxy(method, path, json=None, params=None):
    data, status = call_api(method, path, json=json, params=params)
    if status == 401:
        uid = (session.get("user") or {}).get("id")
        current_app.logger.info("API rejected token; session cleared | user_id=%s", uid)
        session.clear()
        return jsonify(
            error="session_expired",
            message="Your session has expired. Please log in again.",
            redirect=url_for("main.login_page"),
        ), 401
    if status == 403:
        current_app.logger.warning(
            "API denied action | user_id=%s %s %s",
            (session.get("user") or {}).get("id"), method, path,
        )
    return jsonify(data), status


# ---------------- pages ----------------
@main_bp.get("/")
def index():
    return redirect(url_for("main.dashboard" if is_authenticated() else "main.login_page"))


@main_bp.get("/login")
def login_page():
    if is_authenticated():
        return redirect(url_for("main.dashboard"))
    return render_template("login.html")


@main_bp.get("/dashboard")
@login_required
def dashboard():
    user = session["user"]
    template = "admin_dashboard.html" if user.get("role") == "Admin" else "employee_dashboard.html"
    return render_template(template, user=user)


# ---------------- auth (AJAX) ----------------
@main_bp.post("/login")
def login():
    payload = request.get_json(silent=True) or {}
    data, status = call_api(
        "POST",
        "/auth/login",
        json={"email": payload.get("email"), "password": payload.get("password")},
        auth=False,
    )

    if status == 200 and data.get("access_token"):
        session.clear()
        session.permanent = True
        session["access_token"] = data["access_token"]
        session["user"] = data["user"]
        current_app.logger.info(
            "Client login success | user_id=%s role=%s", data["user"]["id"], data["user"]["role"]
        )
        return jsonify(message="Login successful.", redirect=url_for("main.dashboard")), 200

    if status in (400, 401):
        current_app.logger.warning("Client login failed | ip=%s", request.remote_addr)
        return jsonify(
            error="invalid_credentials",
            message=data.get("message", "Invalid email or password."),
        ), status

    return jsonify(error="service_error", message="Unable to sign in right now. Please try again."), 503


@main_bp.post("/logout")
def logout():
    uid = (session.get("user") or {}).get("id")
    session.clear()
    current_app.logger.info("Client logout | user_id=%s", uid)
    return jsonify(message="Logged out.", redirect=url_for("main.login_page")), 200


# ---------------- AJAX proxy routes ----------------
@main_bp.get("/ajax/leaves")
@ajax_login_required
def ajax_list_leaves():
    return _proxy("GET", "/leaves", params=request.args.to_dict())


@main_bp.get("/ajax/leaves/summary")
@ajax_login_required
def ajax_summary():
    return _proxy("GET", "/leaves/summary")


@main_bp.post("/ajax/leaves")
@ajax_login_required
def ajax_create_leave():
    return _proxy("POST", "/leaves", json=request.get_json(silent=True))


@main_bp.get("/ajax/leaves/<int:leave_id>")
@ajax_login_required
def ajax_get_leave(leave_id):
    return _proxy("GET", f"/leaves/{leave_id}")


@main_bp.put("/ajax/leaves/<int:leave_id>")
@ajax_login_required
def ajax_update_leave(leave_id):
    return _proxy("PUT", f"/leaves/{leave_id}", json=request.get_json(silent=True))


@main_bp.delete("/ajax/leaves/<int:leave_id>")
@ajax_login_required
def ajax_cancel_leave(leave_id):
    return _proxy("DELETE", f"/leaves/{leave_id}")


@main_bp.patch("/ajax/leaves/<int:leave_id>/decision")
@ajax_login_required
def ajax_decide_leave(leave_id):
    return _proxy("PATCH", f"/leaves/{leave_id}/decision", json=request.get_json(silent=True))
