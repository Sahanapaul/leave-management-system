import pytest


# ---------------- create ----------------
def test_create_leave_success(make_leave, emp1_h):
    r = make_leave(emp1_h)
    assert r.status_code == 201
    leave = r.get_json()["leave"]
    assert leave["status"] == "Pending"
    assert leave["employee_name"] == "Employee One"
    assert leave["leave_type"] == "Casual"


def test_create_normalizes_leave_type(make_leave, emp1_h):
    r = make_leave(emp1_h, leave_type="sick")
    assert r.status_code == 201
    assert r.get_json()["leave"]["leave_type"] == "Sick"


@pytest.mark.parametrize("field", ["leave_type", "start_date", "end_date", "reason"])
def test_create_missing_field(make_leave, emp1_h, field):
    r = make_leave(emp1_h, drop=(field,))
    assert r.status_code == 400
    assert field in r.get_json()["errors"]


@pytest.mark.parametrize("field,value", [
    ("end_date", "2026-12-19"),
    ("start_date", "20-12-2026"),
    ("leave_type", "Vacation"),
    ("reason", "   "),
    ("reason", "x" * 501),
    ("status", "Approved"),
    ("employee_id", 99),
])
def test_create_invalid_values(make_leave, emp1_h, field, value):
    r = make_leave(emp1_h, **{field: value})
    assert r.status_code == 400
    assert field in r.get_json()["errors"]


def test_create_without_body(client, emp1_h):
    r = client.post("/api/leaves", headers=emp1_h)
    assert r.status_code == 400


def test_admin_cannot_create(make_leave, admin_h):
    assert make_leave(admin_h).status_code == 403


def test_create_requires_auth(make_leave):
    assert make_leave({}).status_code == 401


# ---------------- list / filters ----------------
def test_employee_sees_only_own(client, make_leave, emp1_h, emp2_h):
    make_leave(emp1_h)
    make_leave(emp1_h)
    make_leave(emp2_h)
    r = client.get("/api/leaves", headers=emp1_h)
    body = r.get_json()
    assert r.status_code == 200
    assert body["count"] == 2
    assert {l["employee_name"] for l in body["leaves"]} == {"Employee One"}


def test_admin_sees_all(client, make_leave, emp1_h, emp2_h, admin_h):
    make_leave(emp1_h)
    make_leave(emp2_h)
    r = client.get("/api/leaves", headers=admin_h)
    assert r.get_json()["count"] == 2


def test_list_requires_auth(client):
    assert client.get("/api/leaves").status_code == 401


def test_employee_id_param_ignored_for_employee(client, make_leave, emp1_h, emp2_h, emp2_user):
    make_leave(emp1_h)
    make_leave(emp2_h)
    r = client.get(f"/api/leaves?employee_id={emp2_user.id}", headers=emp1_h)
    body = r.get_json()
    assert body["count"] == 1
    assert body["leaves"][0]["employee_name"] == "Employee One"


def test_admin_filters_by_employee(client, make_leave, emp1_h, emp2_h, admin_h, emp2_user):
    make_leave(emp1_h)
    make_leave(emp2_h)
    r = client.get(f"/api/leaves?employee_id={emp2_user.id}", headers=admin_h)
    body = r.get_json()
    assert body["count"] == 1
    assert body["leaves"][0]["employee_name"] == "Employee Two"


def test_filter_by_status(client, make_leave, decide, emp1_h, admin_h):
    first = make_leave(emp1_h).get_json()["leave"]["id"]
    make_leave(emp1_h)
    decide(admin_h, first, "Approved")
    for value in ("Approved", "approved"):
        r = client.get(f"/api/leaves?status={value}", headers=admin_h)
        assert r.get_json()["count"] == 1
    assert client.get("/api/leaves?status=Pending", headers=admin_h).get_json()["count"] == 1


def test_filter_by_date_range(client, make_leave, emp1_h, admin_h):
    make_leave(emp1_h)  # 2026-12-20 .. 2026-12-22
    make_leave(emp1_h, start_date="2026-12-30", end_date="2026-12-31")
    later = client.get("/api/leaves?from_date=2026-12-25", headers=admin_h).get_json()
    assert later["count"] == 1 and later["leaves"][0]["start_date"] == "2026-12-30"
    earlier = client.get("/api/leaves?to_date=2026-12-24", headers=admin_h).get_json()
    assert earlier["count"] == 1 and earlier["leaves"][0]["start_date"] == "2026-12-20"
    both = client.get("/api/leaves?from_date=2026-12-01&to_date=2026-12-31", headers=admin_h).get_json()
    assert both["count"] == 2


@pytest.mark.parametrize("query", [
    "status=Maybe", "from_date=01-12-2026", "employee_id=abc",
    "from_date=2026-12-10&to_date=2026-12-01",
])
def test_invalid_filters(client, admin_h, query):
    r = client.get("/api/leaves?" + query, headers=admin_h)
    assert r.status_code == 400
    assert "errors" in r.get_json()


def test_list_is_newest_first(client, make_leave, emp1_h):
    for _ in range(3):
        make_leave(emp1_h)
    ids = [l["id"] for l in client.get("/api/leaves", headers=emp1_h).get_json()["leaves"]]
    assert ids == sorted(ids, reverse=True)


# ---------------- get one ----------------
def test_get_own_leave(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = client.get(f"/api/leaves/{lid}", headers=emp1_h)
    assert r.status_code == 200
    assert r.get_json()["leave"]["id"] == lid


def test_get_other_employees_leave_is_404(client, make_leave, emp1_h, emp2_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert client.get(f"/api/leaves/{lid}", headers=emp2_h).status_code == 404


def test_admin_can_get_any_leave(client, make_leave, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert client.get(f"/api/leaves/{lid}", headers=admin_h).status_code == 200


def test_get_missing_leave(client, emp1_h):
    assert client.get("/api/leaves/9999", headers=emp1_h).status_code == 404


def test_get_requires_auth(client):
    assert client.get("/api/leaves/1").status_code == 401


# ---------------- update ----------------
def test_update_pending_leave(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = client.put(
        f"/api/leaves/{lid}",
        json={"leave_type": "Sick", "start_date": "2026-12-21", "end_date": "2026-12-23", "reason": "Fever"},
        headers=emp1_h,
    )
    assert r.status_code == 200
    leave = r.get_json()["leave"]
    assert leave["leave_type"] == "Sick" and leave["reason"] == "Fever"


def test_partial_update(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = client.patch(f"/api/leaves/{lid}", json={"reason": "Changed"}, headers=emp1_h)
    assert r.status_code == 200
    assert r.get_json()["leave"]["reason"] == "Changed"
    assert r.get_json()["leave"]["start_date"] == "2026-12-20"


def test_update_invalid_dates_against_existing(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = client.patch(f"/api/leaves/{lid}", json={"end_date": "2026-12-19"}, headers=emp1_h)
    assert r.status_code == 400


def test_update_empty_body(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert client.patch(f"/api/leaves/{lid}", json={}, headers=emp1_h).status_code == 400


def test_update_cannot_change_status(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = client.patch(f"/api/leaves/{lid}", json={"status": "Approved"}, headers=emp1_h)
    assert r.status_code == 400


def test_update_other_employees_leave_is_404(client, make_leave, emp1_h, emp2_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = client.patch(f"/api/leaves/{lid}", json={"reason": "hack"}, headers=emp2_h)
    assert r.status_code == 404


def test_update_non_pending_is_blocked(client, make_leave, decide, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    decide(admin_h, lid, "Approved")
    r = client.patch(f"/api/leaves/{lid}", json={"reason": "late"}, headers=emp1_h)
    assert r.status_code == 400
    assert "Pending" in r.get_json()["message"]


def test_admin_cannot_update(client, make_leave, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert client.patch(f"/api/leaves/{lid}", json={"reason": "x"}, headers=admin_h).status_code == 403


# ---------------- cancel ----------------
def test_cancel_pending_leave(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert client.delete(f"/api/leaves/{lid}", headers=emp1_h).status_code == 200
    assert client.get(f"/api/leaves/{lid}", headers=emp1_h).status_code == 404


def test_cancel_other_employees_leave_is_404(client, make_leave, emp1_h, emp2_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert client.delete(f"/api/leaves/{lid}", headers=emp2_h).status_code == 404


def test_cancel_non_pending_is_blocked(client, make_leave, decide, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    decide(admin_h, lid, "Rejected")
    assert client.delete(f"/api/leaves/{lid}", headers=emp1_h).status_code == 400


def test_admin_cannot_cancel(client, make_leave, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert client.delete(f"/api/leaves/{lid}", headers=admin_h).status_code == 403


# ---------------- decision ----------------
def test_admin_approves_with_comment(make_leave, decide, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = decide(admin_h, lid, "Approved", admin_comment="Enjoy")
    assert r.status_code == 200
    leave = r.get_json()["leave"]
    assert leave["status"] == "Approved" and leave["admin_comment"] == "Enjoy"


def test_admin_rejects(make_leave, decide, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = decide(admin_h, lid, "rejected")
    assert r.status_code == 200
    assert r.get_json()["leave"]["status"] == "Rejected"


def test_employee_cannot_decide(make_leave, decide, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert decide(emp1_h, lid, "Approved").status_code == 403


def test_decision_requires_auth(make_leave, decide, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert decide({}, lid, "Approved").status_code == 401


@pytest.mark.parametrize("body", [
    {"status": "Pending"}, {"status": "Maybe"}, {}, {"status": "Approved", "extra": 1},
    {"status": "Approved", "admin_comment": "x" * 501},
])
def test_decision_invalid_payload(client, make_leave, emp1_h, admin_h, body):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    r = client.patch(f"/api/leaves/{lid}/decision", json=body, headers=admin_h)
    assert r.status_code == 400


def test_decision_cannot_be_changed_twice(make_leave, decide, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    assert decide(admin_h, lid, "Approved").status_code == 200
    r = decide(admin_h, lid, "Rejected")
    assert r.status_code == 400
    assert "Pending" in r.get_json()["message"]


def test_decision_on_missing_leave(decide, admin_h):
    assert decide(admin_h, 9999, "Approved").status_code == 404


def test_employee_sees_decision(client, make_leave, decide, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    decide(admin_h, lid, "Approved", admin_comment="Go ahead")
    leave = client.get(f"/api/leaves/{lid}", headers=emp1_h).get_json()["leave"]
    assert leave["status"] == "Approved" and leave["admin_comment"] == "Go ahead"


# ---------------- summary ----------------
def test_summary_for_employee(client, make_leave, decide, emp1_h, emp2_h, admin_h):
    first = make_leave(emp1_h).get_json()["leave"]["id"]
    make_leave(emp1_h)
    make_leave(emp2_h)
    decide(admin_h, first, "Approved")
    s = client.get("/api/leaves/summary", headers=emp1_h).get_json()["summary"]
    assert s == {"Pending": 1, "Approved": 1, "Rejected": 0, "total": 2}


def test_summary_for_admin_counts_everyone(client, make_leave, emp1_h, emp2_h, admin_h):
    make_leave(emp1_h)
    make_leave(emp2_h)
    s = client.get("/api/leaves/summary", headers=admin_h).get_json()["summary"]
    assert s["Pending"] == 2 and s["total"] == 2


def test_summary_requires_auth(client):
    assert client.get("/api/leaves/summary").status_code == 401


# ---------------- caching ----------------
def _cache(client, url, headers):
    return client.get(url, headers=headers).headers["X-Cache"]


def test_list_cache_miss_then_hit(client, emp1_h):
    assert _cache(client, "/api/leaves", emp1_h) == "MISS"
    assert _cache(client, "/api/leaves", emp1_h) == "HIT"


def test_cache_key_depends_on_filters(client, emp1_h):
    assert _cache(client, "/api/leaves", emp1_h) == "MISS"
    assert _cache(client, "/api/leaves?status=Pending", emp1_h) == "MISS"
    assert _cache(client, "/api/leaves?status=Pending", emp1_h) == "HIT"


def test_cache_is_per_user(client, make_leave, emp1_h, emp2_h):
    make_leave(emp1_h)
    assert _cache(client, "/api/leaves", emp1_h) == "MISS"
    assert _cache(client, "/api/leaves", emp1_h) == "HIT"
    assert _cache(client, "/api/leaves", emp2_h) == "MISS"
    assert client.get("/api/leaves", headers=emp2_h).get_json()["count"] == 0


def test_create_invalidates_cache(client, make_leave, emp1_h):
    _cache(client, "/api/leaves", emp1_h)
    assert _cache(client, "/api/leaves", emp1_h) == "HIT"
    make_leave(emp1_h)
    assert _cache(client, "/api/leaves", emp1_h) == "MISS"
    assert client.get("/api/leaves", headers=emp1_h).get_json()["count"] == 1


def test_update_invalidates_cache(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    _cache(client, "/api/leaves", emp1_h)
    assert _cache(client, "/api/leaves", emp1_h) == "HIT"
    client.patch(f"/api/leaves/{lid}", json={"reason": "new"}, headers=emp1_h)
    assert _cache(client, "/api/leaves", emp1_h) == "MISS"
    assert client.get("/api/leaves", headers=emp1_h).get_json()["leaves"][0]["reason"] == "new"


def test_cancel_invalidates_cache(client, make_leave, emp1_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    _cache(client, "/api/leaves", emp1_h)
    client.delete(f"/api/leaves/{lid}", headers=emp1_h)
    assert _cache(client, "/api/leaves", emp1_h) == "MISS"
    assert client.get("/api/leaves", headers=emp1_h).get_json()["count"] == 0


def test_decision_invalidates_cache_for_all_users(client, make_leave, decide, emp1_h, admin_h):
    lid = make_leave(emp1_h).get_json()["leave"]["id"]
    _cache(client, "/api/leaves", emp1_h)
    _cache(client, "/api/leaves", admin_h)
    assert _cache(client, "/api/leaves", emp1_h) == "HIT"
    decide(admin_h, lid, "Approved")
    assert _cache(client, "/api/leaves", emp1_h) == "MISS"
    assert _cache(client, "/api/leaves", admin_h) == "MISS"
    assert client.get("/api/leaves", headers=emp1_h).get_json()["leaves"][0]["status"] == "Approved"


def test_summary_cache_and_invalidation(client, make_leave, emp1_h):
    assert _cache(client, "/api/leaves/summary", emp1_h) == "MISS"
    assert _cache(client, "/api/leaves/summary", emp1_h) == "HIT"
    make_leave(emp1_h)
    assert _cache(client, "/api/leaves/summary", emp1_h) == "MISS"
    assert client.get("/api/leaves/summary", headers=emp1_h).get_json()["summary"]["total"] == 1
