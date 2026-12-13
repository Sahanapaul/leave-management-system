import re
from pathlib import Path

import pytest
import requests

from app.api_client import call_api


# ---------------- CSRF ----------------
def _token(client):
    html = client.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)


def test_csrf_blocks_login_without_token(csrf_client, api):
    r = csrf_client.post("/login", json={"email": "a@test.com", "password": "pw"})
    assert r.status_code == 400
    assert r.get_json()["error"] == "csrf_failed"
    assert api.calls == []


def test_csrf_blocks_logout_without_token(csrf_client, login_as):
    login_as(csrf_client)
    assert csrf_client.post("/logout").status_code == 400


@pytest.mark.parametrize("method,url", [
    ("post", "/ajax/leaves"),
    ("put", "/ajax/leaves/1"),
    ("delete", "/ajax/leaves/1"),
    ("patch", "/ajax/leaves/1/decision"),
])
def test_csrf_blocks_state_changing_ajax(csrf_client, api, login_as, method, url):
    login_as(csrf_client)
    r = getattr(csrf_client, method)(url, json={})
    assert r.status_code == 400
    assert r.get_json()["error"] == "csrf_failed"
    assert api.calls == []


def test_csrf_rejects_bad_token(csrf_client, api, login_as):
    login_as(csrf_client)
    r = csrf_client.post("/ajax/leaves", json={}, headers={"X-CSRFToken": "bogus"})
    assert r.status_code == 400


def test_csrf_allows_valid_token_on_login(csrf_client, api):
    api.set("POST", "/auth/login", {
        "access_token": "t", "user": {"id": 1, "full_name": "A", "email": "a@test.com", "role": "Admin"},
    }, 200)
    token = _token(csrf_client)
    r = csrf_client.post("/login", json={"email": "a@test.com", "password": "pw"}, headers={"X-CSRFToken": token})
    assert r.status_code == 200


def test_csrf_allows_valid_token_on_ajax(csrf_client, api):
    api.set("POST", "/auth/login", {
        "access_token": "t", "user": {"id": 1, "full_name": "A", "email": "a@test.com", "role": "Employee"},
    }, 200)
    api.set("POST", "/leaves", {"leave": {"id": 1}}, 201)
    token = _token(csrf_client)
    csrf_client.post("/login", json={"email": "a@test.com", "password": "pw"}, headers={"X-CSRFToken": token})

    # login clears the session, so the dashboard page issues a fresh token
    html = csrf_client.get("/dashboard").get_data(as_text=True)
    fresh = re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)

    r = csrf_client.post("/ajax/leaves", json={"reason": "x"}, headers={"X-CSRFToken": fresh})
    assert r.status_code == 201

    # the pre-login token must no longer work
    stale = csrf_client.post("/ajax/leaves", json={"reason": "x"}, headers={"X-CSRFToken": token})
    assert stale.status_code == 400


def test_get_requests_not_csrf_protected(csrf_client, api, login_as):
    login_as(csrf_client)
    api.set("GET", "/leaves/summary", {"summary": {"total": 0}}, 200)
    assert csrf_client.get("/ajax/leaves/summary").status_code == 200


# ---------------- API client ----------------
class FakeResp:
    def __init__(self, data=None, status=200, bad_json=False):
        self.data, self.status_code, self.bad_json = data, status, bad_json

    def json(self):
        if self.bad_json:
            raise ValueError("no json")
        return self.data


def test_call_api_sends_bearer_token(app, monkeypatch):
    seen = {}

    def fake_request(method, url, **kwargs):
        seen.update(method=method, url=url, **kwargs)
        return FakeResp({"ok": True}, 200)

    monkeypatch.setattr(requests, "request", fake_request)
    with app.test_request_context():
        from flask import session
        session["access_token"] = "tok"
        data, status = call_api("GET", "/leaves", params={"status": "Pending"})
    assert status == 200 and data == {"ok": True}
    assert seen["headers"]["Authorization"] == "Bearer tok"
    assert seen["url"] == "http://api.test/api/leaves"
    assert seen["params"] == {"status": "Pending"}
    assert seen["timeout"] == app.config["API_TIMEOUT"]


def test_call_api_without_auth_sends_no_header(app, monkeypatch):
    seen = {}
    monkeypatch.setattr(requests, "request", lambda m, u, **kw: seen.update(kw) or FakeResp({}, 200))
    with app.test_request_context():
        from flask import session
        session["access_token"] = "tok"
        call_api("POST", "/auth/login", json={"a": 1}, auth=False)
    assert "Authorization" not in seen["headers"]


def test_call_api_connection_error(app, monkeypatch):
    def boom(*a, **kw):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(requests, "request", boom)
    with app.test_request_context():
        data, status = call_api("GET", "/leaves")
    assert status == 503 and data["error"] == "api_unavailable"


def test_call_api_timeout(app, monkeypatch):
    def slow(*a, **kw):
        raise requests.Timeout("slow")

    monkeypatch.setattr(requests, "request", slow)
    with app.test_request_context():
        assert call_api("GET", "/leaves")[1] == 503


def test_call_api_non_json_response(app, monkeypatch):
    monkeypatch.setattr(requests, "request", lambda *a, **kw: FakeResp(status=502, bad_json=True))
    with app.test_request_context():
        data, status = call_api("GET", "/leaves")
    assert status == 502 and data["error"] == "server_error"


# ---------------- static security checks ----------------
def _files(app, folder, pattern):
    return list((Path(app.root_path) / folder).glob(pattern))


def test_js_does_not_store_tokens_or_call_api_directly(app):
    files = _files(app, "static/js", "*.js")
    assert files
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert "localStorage" not in text, f.name
        assert "sessionStorage" not in text, f.name
        assert "access_token" not in text.replace("r.access_token", ""), f.name
        assert ":5000" not in text, f.name
        assert "Authorization" not in text, f.name


def test_templates_do_not_reference_api_server(app):
    for f in _files(app, "templates", "*.html"):
        text = f.read_text(encoding="utf-8")
        assert ":5000" not in text, f.name
        assert "access_token" not in text, f.name


def test_base_template_exposes_csrf_meta(app):
    text = (Path(app.root_path) / "templates" / "base.html").read_text(encoding="utf-8")
    assert 'name="csrf-token"' in text
