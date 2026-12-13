from app.extensions import db
from app.models import LeaveRequest


def stored(leave_id):
    db.session.expire_all()
    return db.session.get(LeaveRequest, leave_id)


def _create(make_leave, headers):
    return make_leave(headers).get_json()["leave"]["id"]


def test_create_persists_row_owned_by_caller(make_leave, emp1_h, emp1_user):
    lid = _create(make_leave, emp1_h)
    row = stored(lid)
    assert row is not None
    assert row.employee_id == emp1_user.id
    assert row.status == "Pending"
    assert row.admin_comment is None


def test_create_with_status_injection_stores_nothing(make_leave, emp1_h):
    r = make_leave(emp1_h, status="Approved", admin_comment="self-approved")
    assert r.status_code == 400
    assert LeaveRequest.query.count() == 0


def test_invalid_date_range_stores_nothing(make_leave, emp1_h):
    r = make_leave(emp1_h, start_date="2026-12-20", end_date="2026-12-18")
    assert r.status_code == 400
    assert LeaveRequest.query.count() == 0


def test_employee_cannot_approve_own_request_status_unchanged(make_leave, decide, emp1_h):
    lid = _create(make_leave, emp1_h)
    assert decide(emp1_h, lid, "Approved", admin_comment="mine").status_code == 403
    row = stored(lid)
    assert row.status == "Pending"
    assert row.admin_comment is None


def test_employee_cannot_set_status_through_update(client, make_leave, emp1_h):
    lid = _create(make_leave, emp1_h)
    r = client.patch(f"/api/leaves/{lid}", json={"status": "Approved", "admin_comment": "x"}, headers=emp1_h)
    assert r.status_code == 400
    row = stored(lid)
    assert row.status == "Pending"
    assert row.admin_comment is None


def test_other_employee_cannot_edit_row_unchanged(client, make_leave, emp1_h, emp2_h):
    lid = _create(make_leave, emp1_h)
    r = client.patch(f"/api/leaves/{lid}", json={"reason": "hacked"}, headers=emp2_h)
    assert r.status_code == 404
    assert stored(lid).reason == "Family function"


def test_other_employee_cannot_cancel_row_still_exists(client, make_leave, emp1_h, emp2_h):
    lid = _create(make_leave, emp1_h)
    assert client.delete(f"/api/leaves/{lid}", headers=emp2_h).status_code == 404
    assert stored(lid) is not None


def test_update_is_persisted(client, make_leave, emp1_h):
    lid = _create(make_leave, emp1_h)
    assert client.patch(f"/api/leaves/{lid}", json={"reason": "Changed"}, headers=emp1_h).status_code == 200
    assert stored(lid).reason == "Changed"


def test_cancel_removes_row(client, make_leave, emp1_h):
    lid = _create(make_leave, emp1_h)
    assert client.delete(f"/api/leaves/{lid}", headers=emp1_h).status_code == 200
    assert stored(lid) is None


def test_admin_decision_is_persisted(make_leave, decide, emp1_h, admin_h):
    lid = _create(make_leave, emp1_h)
    assert decide(admin_h, lid, "Approved", admin_comment="Enjoy").status_code == 200
    row = stored(lid)
    assert row.status == "Approved"
    assert row.admin_comment == "Enjoy"


def test_second_decision_does_not_overwrite_stored_values(make_leave, decide, emp1_h, admin_h):
    lid = _create(make_leave, emp1_h)
    decide(admin_h, lid, "Approved", admin_comment="Enjoy")
    assert decide(admin_h, lid, "Rejected", admin_comment="changed mind").status_code == 400
    row = stored(lid)
    assert row.status == "Approved"
    assert row.admin_comment == "Enjoy"


def test_relationship_works_in_both_directions(make_leave, emp1_h, emp1_user):
    lid = _create(make_leave, emp1_h)
    row = stored(lid)
    assert row.employee.id == emp1_user.id
    assert [l.id for l in emp1_user.leaves] == [lid]