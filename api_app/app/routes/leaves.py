from flask import Blueprint, current_app, jsonify, request

from ..extensions import cache, db
from ..models import LeaveRequest
from ..services import leave_service as svc
from ..utils.auth import get_current_user
from ..utils.decorators import login_required_api, roles_required

leaves_bp = Blueprint("leaves", __name__)


@leaves_bp.errorhandler(svc.ValidationError)
def handle_validation(e):
    return jsonify(error="bad_request", message="Validation failed.", errors=e.errors), 400


def _not_found():
    return jsonify(error="not_found", message="Leave request not found."), 404


def _accessible_leave(leave_id, user):
    leave = db.session.get(LeaveRequest, leave_id)
    if leave is None:
        return None
    if user.role != "Admin" and leave.employee_id != user.id:
        current_app.logger.warning(
            "Ownership violation | actor_id=%s leave_id=%s %s %s",
            user.id, leave_id, request.method, request.path,
        )
        return None
    return leave


@leaves_bp.get("/leaves")
@login_required_api
def list_leaves():
    user = get_current_user()
    filters = svc.parse_list_filters(request.args, user)
    key = svc.list_cache_key(user, filters)

    data = cache.get(key)
    state = "HIT"
    if data is None:
        state = "MISS"
        data = [l.to_dict() for l in svc.query_leaves(user, filters)]
        cache.set(key, data)

    current_app.logger.info("Leave list | actor_id=%s cache=%s count=%s", user.id, state, len(data))
    resp = jsonify(leaves=data, count=len(data))
    resp.headers["X-Cache"] = state
    return resp, 200


@leaves_bp.get("/leaves/summary")
@login_required_api
def leaves_summary():
    user = get_current_user()
    key = svc.summary_cache_key(user)

    counts = cache.get(key)
    state = "HIT"
    if counts is None:
        state = "MISS"
        counts = svc.summary_counts(user)
        cache.set(key, counts)

    resp = jsonify(summary=counts)
    resp.headers["X-Cache"] = state
    return resp, 200


@leaves_bp.post("/leaves")
@roles_required("Employee")
def create_leave():
    user = get_current_user()
    cleaned = svc.validate_leave_payload(request.get_json(silent=True))
    leave = LeaveRequest(employee_id=user.id, status="Pending", **cleaned)
    db.session.add(leave)
    db.session.commit()
    svc.invalidate_leave_cache()
    current_app.logger.info("Leave created | leave_id=%s actor_id=%s", leave.id, user.id)
    return jsonify(leave=leave.to_dict()), 201


@leaves_bp.get("/leaves/<int:leave_id>")
@login_required_api
def get_leave(leave_id):
    user = get_current_user()
    leave = _accessible_leave(leave_id, user)
    if leave is None:
        return _not_found()
    return jsonify(leave=leave.to_dict()), 200


@leaves_bp.route("/leaves/<int:leave_id>", methods=["PUT", "PATCH"])
@roles_required("Employee")
def update_leave(leave_id):
    user = get_current_user()
    leave = _accessible_leave(leave_id, user)
    if leave is None:
        return _not_found()
    if leave.status != "Pending":
        current_app.logger.warning(
            "Blocked edit of non-pending leave | leave_id=%s actor_id=%s status=%s",
            leave.id, user.id, leave.status,
        )
        return jsonify(error="bad_request", message="Only Pending requests can be modified."), 400

    cleaned = svc.validate_leave_payload(request.get_json(silent=True), existing=leave)
    for field, value in cleaned.items():
        setattr(leave, field, value)
    db.session.commit()
    svc.invalidate_leave_cache()
    current_app.logger.info("Leave updated | leave_id=%s actor_id=%s", leave.id, user.id)
    return jsonify(leave=leave.to_dict()), 200


@leaves_bp.delete("/leaves/<int:leave_id>")
@roles_required("Employee")
def cancel_leave(leave_id):
    user = get_current_user()
    leave = _accessible_leave(leave_id, user)
    if leave is None:
        return _not_found()
    if leave.status != "Pending":
        current_app.logger.warning(
            "Blocked cancel of non-pending leave | leave_id=%s actor_id=%s status=%s",
            leave.id, user.id, leave.status,
        )
        return jsonify(error="bad_request", message="Only Pending requests can be cancelled."), 400

    db.session.delete(leave)
    db.session.commit()
    svc.invalidate_leave_cache()
    current_app.logger.info("Leave cancelled | leave_id=%s actor_id=%s", leave_id, user.id)
    return jsonify(message="Leave request cancelled."), 200


@leaves_bp.patch("/leaves/<int:leave_id>/decision")
@roles_required("Admin")
def decide_leave(leave_id):
    admin = get_current_user()
    leave = db.session.get(LeaveRequest, leave_id)
    if leave is None:
        return _not_found()

    cleaned = svc.validate_decision_payload(request.get_json(silent=True))
    if leave.status != "Pending":
        current_app.logger.warning(
            "Blocked decision on non-pending leave | leave_id=%s actor_id=%s status=%s",
            leave.id, admin.id, leave.status,
        )
        return jsonify(error="bad_request", message="Only Pending requests can be approved or rejected."), 400

    leave.status = cleaned["status"]
    leave.admin_comment = cleaned["admin_comment"]
    db.session.commit()
    svc.invalidate_leave_cache()
    current_app.logger.info(
        "Leave %s | leave_id=%s actor_id=%s", leave.status.lower(), leave.id, admin.id
    )
    return jsonify(leave=leave.to_dict()), 200
