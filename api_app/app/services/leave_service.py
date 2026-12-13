import time
from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import joinedload

from ..extensions import cache, db
from ..models import LeaveRequest, STATUSES

LEAVE_TYPES = {
    "casual": "Casual",
    "sick": "Sick",
    "annual": "Annual",
    "unpaid": "Unpaid",
    "other": "Other",
}
EDITABLE_FIELDS = ("leave_type", "start_date", "end_date", "reason")
DECISION_STATUSES = {"approved": "Approved", "rejected": "Rejected"}
MAX_TEXT = 500
VERSION_KEY = "leaves:version"


class ValidationError(Exception):
    def __init__(self, errors):
        super().__init__("Validation failed")
        self.errors = errors


# ---------- cache helpers (version-based invalidation) ----------
def get_cache_version():
    version = cache.get(VERSION_KEY)
    if version is None:
        version = time.time_ns()
        cache.set(VERSION_KEY, version, timeout=0)
    return version


def invalidate_leave_cache():
    cache.set(VERSION_KEY, time.time_ns(), timeout=0)


def list_cache_key(user, filters):
    parts = [str(filters[k]) for k in ("status", "employee_id", "from_date", "to_date")]
    return f"leaves:list:v{get_cache_version()}:u{user.id}:" + "|".join(parts)


def summary_cache_key(user):
    return f"leaves:summary:v{get_cache_version()}:u{user.id}"


# ---------- validation ----------
def parse_date(value):
    if not isinstance(value, str):
        raise ValueError("not a string")
    return datetime.strptime(value.strip(), "%Y-%m-%d").date()


def validate_leave_payload(data, existing=None):
    if not isinstance(data, dict):
        raise ValidationError({"body": "A JSON object is required."})

    errors = {}
    for key in data:
        if key not in EDITABLE_FIELDS:
            errors[key] = "This field is not allowed."

    partial = existing is not None
    if partial and not any(k in data for k in EDITABLE_FIELDS):
        errors.setdefault("body", "No updatable fields provided.")

    cleaned = {}

    if "leave_type" in data or not partial:
        raw = data.get("leave_type")
        if not isinstance(raw, str) or not raw.strip():
            errors["leave_type"] = "Leave type is required."
        elif raw.strip().lower() not in LEAVE_TYPES:
            errors["leave_type"] = "Must be one of: " + ", ".join(LEAVE_TYPES.values())
        else:
            cleaned["leave_type"] = LEAVE_TYPES[raw.strip().lower()]

    if "reason" in data or not partial:
        raw = data.get("reason")
        if not isinstance(raw, str) or not raw.strip():
            errors["reason"] = "Reason is required."
        elif len(raw.strip()) > MAX_TEXT:
            errors["reason"] = f"Reason must be at most {MAX_TEXT} characters."
        else:
            cleaned["reason"] = raw.strip()

    for field in ("start_date", "end_date"):
        if field in data or not partial:
            raw = data.get(field)
            if raw is None or raw == "":
                errors[field] = "This field is required."
            else:
                try:
                    cleaned[field] = parse_date(raw)
                except ValueError:
                    errors[field] = "Use the format YYYY-MM-DD."

    start = cleaned.get("start_date", existing.start_date if existing else None)
    end = cleaned.get("end_date", existing.end_date if existing else None)
    if "start_date" not in errors and "end_date" not in errors and start and end and end < start:
        errors["end_date"] = "End date must not be before start date."

    if errors:
        raise ValidationError(errors)
    return cleaned


def validate_decision_payload(data):
    if not isinstance(data, dict):
        raise ValidationError({"body": "A JSON object is required."})

    errors = {}
    for key in data:
        if key not in ("status", "admin_comment"):
            errors[key] = "This field is not allowed."

    raw_status = data.get("status")
    status = DECISION_STATUSES.get(raw_status.strip().lower()) if isinstance(raw_status, str) else None
    if status is None:
        errors["status"] = "Status must be Approved or Rejected."

    comment = data.get("admin_comment")
    if comment is not None:
        if not isinstance(comment, str):
            errors["admin_comment"] = "Comment must be text."
            comment = None
        else:
            comment = comment.strip() or None
            if comment and len(comment) > MAX_TEXT:
                errors["admin_comment"] = f"Comment must be at most {MAX_TEXT} characters."

    if errors:
        raise ValidationError(errors)
    return {"status": status, "admin_comment": comment}


def parse_list_filters(args, user):
    errors = {}
    filters = {"status": None, "employee_id": None, "from_date": None, "to_date": None}

    status = (args.get("status") or "").strip()
    if status:
        match = {s.lower(): s for s in STATUSES}.get(status.lower())
        if match is None:
            errors["status"] = "Status must be Pending, Approved or Rejected."
        else:
            filters["status"] = match

    emp = (args.get("employee_id") or "").strip()
    if emp and user.role == "Admin":
        if emp.isdigit():
            filters["employee_id"] = int(emp)
        else:
            errors["employee_id"] = "employee_id must be a number."

    for key in ("from_date", "to_date"):
        raw = (args.get(key) or "").strip()
        if raw:
            try:
                filters[key] = parse_date(raw)
            except ValueError:
                errors[key] = "Use the format YYYY-MM-DD."

    if not errors and filters["from_date"] and filters["to_date"] and filters["to_date"] < filters["from_date"]:
        errors["to_date"] = "to_date must not be before from_date."

    if errors:
        raise ValidationError(errors)
    return filters


# ---------- queries ----------
def query_leaves(user, filters):
    q = LeaveRequest.query.options(joinedload(LeaveRequest.employee))
    if user.role != "Admin":
        q = q.filter(LeaveRequest.employee_id == user.id)
    elif filters["employee_id"]:
        q = q.filter(LeaveRequest.employee_id == filters["employee_id"])
    if filters["status"]:
        q = q.filter(LeaveRequest.status == filters["status"])
    if filters["from_date"]:
        q = q.filter(LeaveRequest.end_date >= filters["from_date"])
    if filters["to_date"]:
        q = q.filter(LeaveRequest.start_date <= filters["to_date"])
    return q.order_by(LeaveRequest.created_at.desc(), LeaveRequest.id.desc()).all()


def summary_counts(user):
    q = db.session.query(LeaveRequest.status, func.count(LeaveRequest.id))
    if user.role != "Admin":
        q = q.filter(LeaveRequest.employee_id == user.id)
    rows = q.group_by(LeaveRequest.status).all()
    counts = {s: 0 for s in STATUSES}
    counts.update(dict(rows))
    counts["total"] = sum(counts[s] for s in STATUSES)
    return counts