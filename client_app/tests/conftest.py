import pytest

from app import create_app
from app.config import TestConfig


class CsrfTestConfig(TestConfig):
    WTF_CSRF_ENABLED = True


class FakeApi:
    def __init__(self):
        self.calls = []
        self.routes = {}

    def set(self, method, path, data, status=200):
        self.routes[(method, path)] = (data, status)

    def __call__(self, method, path, json=None, params=None, auth=True):
        self.calls.append({"method": method, "path": path, "json": json, "params": params, "auth": auth})
        return self.routes.get((method, path), ({"error": "not_found", "message": "Not found."}, 404))


@pytest.fixture()
def app():
    return create_app(TestConfig)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def csrf_client():
    return create_app(CsrfTestConfig).test_client()


@pytest.fixture()
def api(monkeypatch):
    fake = FakeApi()
    monkeypatch.setattr("app.routes.call_api", fake)
    return fake


@pytest.fixture()
def login_as():
    def _login(client, role="Employee"):
        with client.session_transaction() as s:
            s["access_token"] = "secret-token-value"
            s["user"] = {"id": 2, "full_name": "Test User", "email": "t@test.com", "role": role}
    return _login
