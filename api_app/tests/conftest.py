import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import cache, db
from app.models import Employee

PASSWORD = "Passw0rd!123"


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        db.create_all()
        cache.clear()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def password():
    return PASSWORD


def _make_user(name, email, role):
    user = Employee(full_name=name, email=email, role=role)
    user.set_password(PASSWORD)
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture()
def admin_user(app):
    return _make_user("System Admin", "admin@test.com", "Admin")


@pytest.fixture()
def emp1_user(app):
    return _make_user("Employee One", "emp1@test.com", "Employee")


@pytest.fixture()
def emp2_user(app):
    return _make_user("Employee Two", "emp2@test.com", "Employee")


def _headers(client, email):
    resp = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert resp.status_code == 200, resp.get_json()
    return {"Authorization": "Bearer " + resp.get_json()["access_token"]}


@pytest.fixture()
def admin_h(client, admin_user):
    return _headers(client, "admin@test.com")


@pytest.fixture()
def emp1_h(client, emp1_user):
    return _headers(client, "emp1@test.com")


@pytest.fixture()
def emp2_h(client, emp2_user):
    return _headers(client, "emp2@test.com")


@pytest.fixture()
def make_leave(client):
    def _make(headers, drop=(), **overrides):
        payload = {
            "leave_type": "Casual",
            "start_date": "2026-12-20",
            "end_date": "2026-12-22",
            "reason": "Family function",
        }
        payload.update(overrides)
        for key in drop:
            payload.pop(key, None)
        return client.post("/api/leaves", json=payload, headers=headers)
    return _make


@pytest.fixture()
def decide(client):
    def _decide(headers, leave_id, status="Approved", **extra):
        body = {"status": status}
        body.update(extra)
        return client.patch(f"/api/leaves/{leave_id}/decision", json=body, headers=headers)
    return _decide
