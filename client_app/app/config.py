import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    API_BASE_URL = os.environ.get("API_BASE_URL", "http://127.0.0.1:5000/api").rstrip("/")
    API_TIMEOUT = 10
    SESSION_COOKIE_NAME = "client_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=int(os.environ.get("SESSION_MINUTES", "30")))
    WTF_CSRF_TIME_LIMIT = None
    LOG_DIR = os.path.join(BASE_DIR, "logs")
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
    TESTING = False


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-client-secret-key"
    API_BASE_URL = "http://api.test/api"
    WTF_CSRF_ENABLED = False
