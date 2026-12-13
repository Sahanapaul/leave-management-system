def test_index_redirects_anonymous_to_login(client):
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")


def test_index_redirects_logged_in_to_dashboard(client, login_as):
    login_as(client)
    r = client.get("/")
    assert r.status_code == 302 and r.headers["Location"].endswith("/dashboard")


def test_login_page_renders(client):
    r = client.get("/login")
    assert r.status_code == 200
    assert b'id="loginForm"' in r.data
    assert b'name="csrf-token"' in r.data


def test_login_page_redirects_when_logged_in(client, login_as):
    login_as(client)
    assert client.get("/login").status_code == 302


def test_dashboard_requires_login(client):
    r = client.get("/dashboard")
    assert r.status_code == 302 and r.headers["Location"].endswith("/login")


def test_employee_dashboard(client, login_as):
    login_as(client, "Employee")
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert b"My leave dashboard" in r.data
    assert b"Test User" in r.data


def test_admin_dashboard(client, login_as):
    login_as(client, "Admin")
    r = client.get("/dashboard")
    assert r.status_code == 200
    assert b"Admin dashboard" in r.data


def test_token_never_rendered_in_html(client, login_as):
    login_as(client, "Employee")
    assert b"secret-token-value" not in client.get("/dashboard").data


def test_login_success_creates_session(client, api):
    api.set("POST", "/auth/login", {
        "access_token": "tok123",
        "user": {"id": 1, "full_name": "A", "email": "a@test.com", "role": "Admin"},
    }, 200)
    r = client.post("/login", json={"email": "a@test.com", "password": "pw"})
    assert r.status_code == 200
    assert r.get_json()["redirect"].endswith("/dashboard")
    assert "tok123" not in r.get_data(as_text=True)
    assert api.calls[0]["auth"] is False
    with client.session_transaction() as s:
        assert s["access_token"] == "tok123"
        assert s["user"]["role"] == "Admin"


def test_session_cookie_flags(client, api):
    api.set("POST", "/auth/login", {
        "access_token": "t", "user": {"id": 1, "full_name": "A", "email": "a@test.com", "role": "Admin"},
    }, 200)
    r = client.post("/login", json={"email": "a@test.com", "password": "pw"})
    cookie = " ".join(r.headers.getlist("Set-Cookie"))
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_login_failure(client, api):
    api.set("POST", "/auth/login", {"error": "unauthorized", "message": "Invalid email or password."}, 401)
    r = client.post("/login", json={"email": "a@test.com", "password": "bad"})
    assert r.status_code == 401
    assert r.get_json()["error"] == "invalid_credentials"
    with client.session_transaction() as s:
        assert "access_token" not in s


def test_login_missing_fields_forwarded(client, api):
    api.set("POST", "/auth/login", {"error": "bad_request", "message": "Email and password are required."}, 400)
    r = client.post("/login", json={})
    assert r.status_code == 400


def test_login_when_api_down(client, api):
    api.set("POST", "/auth/login", {"error": "api_unavailable", "message": "down"}, 503)
    r = client.post("/login", json={"email": "a@test.com", "password": "pw"})
    assert r.status_code == 503
    assert r.get_json()["error"] == "service_error"


def test_login_when_api_errors(client, api):
    api.set("POST", "/auth/login", {"error": "server_error"}, 500)
    assert client.post("/login", json={"email": "a@test.com", "password": "pw"}).status_code == 503


def test_logout_clears_session(client, login_as):
    login_as(client)
    r = client.post("/logout")
    assert r.status_code == 200
    assert r.get_json()["redirect"].endswith("/login")
    assert client.get("/dashboard").status_code == 302
    with client.session_transaction() as s:
        assert "access_token" not in s
