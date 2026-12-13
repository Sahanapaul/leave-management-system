import pytest

AJAX_ROUTES = [
    ("get", "/ajax/leaves"),
    ("get", "/ajax/leaves/summary"),
    ("post", "/ajax/leaves"),
    ("get", "/ajax/leaves/1"),
    ("put", "/ajax/leaves/1"),
    ("delete", "/ajax/leaves/1"),
    ("patch", "/ajax/leaves/1/decision"),
]


@pytest.mark.parametrize("method,url", AJAX_ROUTES)
def test_ajax_requires_login(client, api, method, url):
    r = getattr(client, method)(url)
    assert r.status_code == 401
    body = r.get_json()
    assert body["error"] == "unauthorized"
    assert body["redirect"].endswith("/login")
    assert api.calls == []


def test_list_proxy_forwards_params(client, api, login_as):
    login_as(client, "Admin")
    api.set("GET", "/leaves", {"leaves": [], "count": 0}, 200)
    r = client.get("/ajax/leaves?status=Pending&from_date=2026-12-01")
    assert r.status_code == 200
    assert r.get_json() == {"leaves": [], "count": 0}
    assert api.calls[0]["params"] == {"status": "Pending", "from_date": "2026-12-01"}


def test_summary_proxy(client, api, login_as):
    login_as(client)
    api.set("GET", "/leaves/summary", {"summary": {"total": 3}}, 200)
    assert client.get("/ajax/leaves/summary").get_json()["summary"]["total"] == 3


def test_create_proxy_forwards_body_and_status(client, api, login_as):
    login_as(client)
    api.set("POST", "/leaves", {"leave": {"id": 1}}, 201)
    payload = {"leave_type": "Casual", "start_date": "2026-12-20", "end_date": "2026-12-21", "reason": "x"}
    r = client.post("/ajax/leaves", json=payload)
    assert r.status_code == 201
    assert api.calls[0]["json"] == payload


def test_update_proxy_uses_put(client, api, login_as):
    login_as(client)
    api.set("PUT", "/leaves/7", {"leave": {"id": 7}}, 200)
    assert client.put("/ajax/leaves/7", json={"reason": "y"}).status_code == 200
    assert api.calls[0]["method"] == "PUT"


def test_cancel_proxy(client, api, login_as):
    login_as(client)
    api.set("DELETE", "/leaves/7", {"message": "Leave request cancelled."}, 200)
    assert client.delete("/ajax/leaves/7").status_code == 200


def test_decision_proxy(client, api, login_as):
    login_as(client, "Admin")
    api.set("PATCH", "/leaves/5/decision", {"leave": {"status": "Approved"}}, 200)
    r = client.patch("/ajax/leaves/5/decision", json={"status": "Approved", "admin_comment": "ok"})
    assert r.status_code == 200
    assert api.calls[0]["path"] == "/leaves/5/decision"
    assert api.calls[0]["json"]["status"] == "Approved"


def test_validation_error_passed_through(client, api, login_as):
    login_as(client)
    api.set("POST", "/leaves", {"error": "bad_request", "errors": {"end_date": "End date must not be before start date."}}, 400)
    r = client.post("/ajax/leaves", json={})
    assert r.status_code == 400
    assert "end_date" in r.get_json()["errors"]


def test_forbidden_passed_through(client, api, login_as):
    login_as(client)
    api.set("PATCH", "/leaves/5/decision", {"error": "forbidden", "message": "No permission."}, 403)
    r = client.patch("/ajax/leaves/5/decision", json={"status": "Approved"})
    assert r.status_code == 403
    with client.session_transaction() as s:
        assert "access_token" in s


def test_not_found_passed_through(client, api, login_as):
    login_as(client)
    api.set("GET", "/leaves/99", {"error": "not_found", "message": "Leave request not found."}, 404)
    assert client.get("/ajax/leaves/99").status_code == 404


def test_expired_token_clears_session(client, api, login_as):
    login_as(client)
    api.set("GET", "/leaves", {"error": "token_expired", "message": "Session expired."}, 401)
    r = client.get("/ajax/leaves")
    assert r.status_code == 401
    assert r.get_json()["error"] == "session_expired"
    assert r.get_json()["redirect"].endswith("/login")
    assert client.get("/dashboard").status_code == 302


def test_api_down_returns_503(client, api, login_as):
    login_as(client)
    api.set("GET", "/leaves", {"error": "api_unavailable", "message": "Service temporarily unavailable."}, 503)
    r = client.get("/ajax/leaves")
    assert r.status_code == 503
    assert r.get_json()["error"] == "api_unavailable"
