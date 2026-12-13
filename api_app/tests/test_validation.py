from datetime import date
from types import SimpleNamespace

import pytest

from app.services import leave_service as svc

VALID = {
    "leave_type": "casual",
    "start_date": "2026-12-20",
    "end_date": "2026-12-22",
    "reason": "  Family function  ",
}


def test_valid_payload_is_cleaned():
    cleaned = svc.validate_leave_payload(dict(VALID))
    assert cleaned["leave_type"] == "Casual"
    assert cleaned["reason"] == "Family function"
    assert cleaned["start_date"] == date(2026, 12, 20)
    assert cleaned["end_date"] == date(2026, 12, 22)


@pytest.mark.parametrize("field", ["leave_type", "start_date", "end_date", "reason"])
def test_missing_required_field(field):
    data = dict(VALID)
    data.pop(field)
    with pytest.raises(svc.ValidationError) as exc:
        svc.validate_leave_payload(data)
    assert field in exc.value.errors


def test_non_object_body():
    with pytest.raises(svc.ValidationError):
        svc.validate_leave_payload([1, 2, 3])
    with pytest.raises(svc.ValidationError):
        svc.validate_leave_payload(None)


def test_unknown_field_rejected():
    data = dict(VALID, status="Approved")
    with pytest.raises(svc.ValidationError) as exc:
        svc.validate_leave_payload(data)
    assert "status" in exc.value.errors


def test_partial_update_uses_existing_dates():
    existing = SimpleNamespace(start_date=date(2026, 12, 20), end_date=date(2026, 12, 22))
    assert svc.validate_leave_payload({"reason": "new"}, existing=existing) == {"reason": "new"}
    with pytest.raises(svc.ValidationError) as exc:
        svc.validate_leave_payload({"end_date": "2026-12-19"}, existing=existing)
    assert "end_date" in exc.value.errors


def test_partial_update_needs_a_field():
    existing = SimpleNamespace(start_date=date(2026, 12, 20), end_date=date(2026, 12, 22))
    with pytest.raises(svc.ValidationError):
        svc.validate_leave_payload({}, existing=existing)


def test_decision_payload():
    assert svc.validate_decision_payload({"status": "approved"}) == {"status": "Approved", "admin_comment": None}
    out = svc.validate_decision_payload({"status": "Rejected", "admin_comment": " no "})
    assert out == {"status": "Rejected", "admin_comment": "no"}


@pytest.mark.parametrize("data", [
    {}, {"status": "Pending"}, {"status": 5}, {"status": "Approved", "admin_comment": 5},
    {"status": "Approved", "admin_comment": "x" * 501}, {"status": "Approved", "extra": 1},
])
def test_decision_payload_invalid(data):
    with pytest.raises(svc.ValidationError):
        svc.validate_decision_payload(data)


def test_list_filters_employee_id_ignored_for_employee():
    f = svc.parse_list_filters({"employee_id": "5"}, SimpleNamespace(role="Employee"))
    assert f["employee_id"] is None


def test_list_filters_admin_and_dates():
    f = svc.parse_list_filters(
        {"employee_id": "5", "status": "approved", "from_date": "2026-12-01", "to_date": "2026-12-31"},
        SimpleNamespace(role="Admin"),
    )
    assert f["employee_id"] == 5
    assert f["status"] == "Approved"
    assert f["from_date"] == date(2026, 12, 1)


@pytest.mark.parametrize("args", [
    {"status": "Maybe"}, {"from_date": "01-12-2026"},
    {"from_date": "2026-12-10", "to_date": "2026-12-01"}, {"employee_id": "abc"},
])
def test_list_filters_invalid(args):
    with pytest.raises(svc.ValidationError):
        svc.parse_list_filters(args, SimpleNamespace(role="Admin"))
