from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Employee, LeaveRequest


def test_password_is_hashed(app):
    e = Employee(full_name="A", email="a@test.com")
    e.set_password("secret123")
    assert e.password_hash != "secret123"
    assert e.check_password("secret123")
    assert not e.check_password("other")


def test_employee_to_dict_hides_hash(emp1_user):
    d = emp1_user.to_dict()
    assert "password_hash" not in d
    assert d["role"] == "Employee"


def test_duplicate_email_rejected(emp1_user):
    dup = Employee(full_name="Dup", email="emp1@test.com", password_hash="x")
    db.session.add(dup)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_end_before_start_rejected_by_db(emp1_user):
    leave = LeaveRequest(
        employee_id=emp1_user.id, leave_type="Casual",
        start_date=date(2026, 12, 22), end_date=date(2026, 12, 20), reason="x",
    )
    db.session.add(leave)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_invalid_status_rejected_by_db(emp1_user):
    leave = LeaveRequest(
        employee_id=emp1_user.id, leave_type="Casual", status="Maybe",
        start_date=date(2026, 12, 20), end_date=date(2026, 12, 21), reason="x",
    )
    db.session.add(leave)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_new_leave_defaults_to_pending(emp1_user):
    leave = LeaveRequest(
        employee_id=emp1_user.id, leave_type="Casual",
        start_date=date(2026, 12, 20), end_date=date(2026, 12, 21), reason="x",
    )
    db.session.add(leave)
    db.session.commit()
    assert leave.status == "Pending"
    assert leave.to_dict()["employee_name"] == "Employee One"
