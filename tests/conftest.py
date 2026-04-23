from app import create_app


class TestConfig:
    TESTING = True
    SECRET_KEY = "test-secret"
    WTF_CSRF_ENABLED = False
    GROQ_API_KEY = ""
    GROQ_MODEL = "llama-3.3-70b-versatile"
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024
    RATE_LIMIT_WINDOW_SECONDS = 60
    RATE_LIMIT_MAX_REQUESTS = 200


import pytest


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    return app


@pytest.fixture()
def client(app):
    return app.test_client()
