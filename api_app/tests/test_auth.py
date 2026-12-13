from datetime import timedelta

from flask_jwt_extended import create_access_token

from app.extensions import db


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.get_json() == {"status": "ok"}


def test_login_success(client, admin_user, password):
    r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": password})
    assert r.status_code == 200
    body = r.get_json()
    assert body["access_token"]
    assert body["user"]["role"] == "Admin"
    assert "password_hash" not in body["user"]


def test_login_email_is_case_insensitive(client, admin_user, password):
    r = client.post("/api/auth/login", json={"email": " ADMIN@test.com ", "password": password})
    assert r.status_code == 200


def test_login_wrong_password(client, admin_user):
    r = client.post("/api/auth/login", json={"email": "admin@test.com", "password": "wrong"})
    assert r.status_code == 401
    assert r.get_json()["error"] == "unauthorized"


def test_login_unknown_user(client):
    r = client.post("/api/auth/login", json={"email": "nobody@test.com", "password": "x"})
    assert r.status_code == 401


def test_login_missing_fields(client):
    assert client.post("/api/auth/login", json={"email": "a@b.com"}).status_code == 400
    assert client.post("/api/auth/login", json={"password": "x"}).status_code == 400
    assert client.post("/api/auth/login").status_code == 400


def test_login_inactive_user(client, emp1_user, password):
    emp1_user.is_active = False
    db.session.commit()
    r = client.post("/api/auth/login", json={"email": "emp1@test.com", "password": password})
    assert r.status_code == 401


def test_me_requires_token(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 401


def test_me_with_token(client, emp1_h):
    r = client.get("/api/auth/me", headers=emp1_h)
    assert r.status_code == 200
    assert r.get_json()["user"]["email"] == "emp1@test.com"


def test_invalid_token_rejected(client):
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert r.status_code == 401


def test_expired_token_rejected(client, emp1_user):
    token = create_access_token(identity=str(emp1_user.id), expires_delta=timedelta(seconds=-1))
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer " + token})
    assert r.status_code == 401
    assert r.get_json()["error"] == "token_expired"


def test_token_of_deactivated_user_rejected(client, emp1_h, emp1_user):
    emp1_user.is_active = False
    db.session.commit()
    r = client.get("/api/auth/me", headers=emp1_h)
    assert r.status_code == 401


def test_unknown_route_returns_json_404(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404
    assert r.get_json()["error"] == "not_found"
