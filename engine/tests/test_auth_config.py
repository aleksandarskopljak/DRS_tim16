from datetime import timedelta
from secrets import token_urlsafe
from unittest.mock import patch

import pytest
from flask_jwt_extended.config import config as jwt_config

from app import create_app
from app.config import auth_settings


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    for key in auth_settings():
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("JWT_SECRET_KEY", token_urlsafe(32))
    monkeypatch.setattr("app.load_dotenv", lambda path: None)


def test_defaults():
    app = create_app()
    assert app.config["AUTH_MAX_FAILED_ATTEMPTS"] == 3
    assert app.config["AUTH_LOCKOUT_SECONDS"] == 900
    assert app.config["AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS"] == 900
    with app.app_context():
        assert jwt_config.access_expires == timedelta(minutes=30)
        assert jwt_config.algorithm == "HS256"
        assert list(jwt_config.token_location) == ["headers"]
        assert jwt_config.header_name == "Authorization"
        assert jwt_config.header_type == "Bearer"


def test_overrides(monkeypatch):
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "45")
    monkeypatch.setenv("JWT_HEADER_NAME", "X-Auth")
    monkeypatch.setenv("JWT_HEADER_TYPE", "Token")
    monkeypatch.setenv("AUTH_MAX_FAILED_ATTEMPTS", "bad")
    monkeypatch.setenv("AUTH_LOCKOUT_SECONDS", "33")
    monkeypatch.setenv("AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS", "44")
    monkeypatch.setenv("JWT_SECRET_KEY", "replace-with-local-secret")
    app = create_app({"AUTH_MAX_FAILED_ATTEMPTS": 5, "JWT_SECRET_KEY": token_urlsafe(32)})
    assert app.config["AUTH_MAX_FAILED_ATTEMPTS"] == 5
    assert app.config["AUTH_LOCKOUT_SECONDS"] == 33
    assert app.config["AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS"] == 44
    with app.app_context():
        assert jwt_config.access_expires == timedelta(minutes=45)
        assert jwt_config.header_name == "X-Auth"
        assert jwt_config.header_type == "Token"


@pytest.mark.parametrize("key", [
    "JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "AUTH_MAX_FAILED_ATTEMPTS",
    "AUTH_LOCKOUT_SECONDS", "AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS",
])
@pytest.mark.parametrize("value", ["", "abc", -1, 0, 1.5, True, None, "2147483648"])
def test_bad_number(key, value):
    with pytest.raises(ValueError, match=key):
        create_app({key: value})


@pytest.mark.parametrize("key,value", [
    ("JWT_SECRET_KEY", None), ("JWT_SECRET_KEY", ""), ("JWT_SECRET_KEY", " " * 40),
    ("JWT_SECRET_KEY", "short"), ("JWT_SECRET_KEY", "replace-with-local-secret"),
    ("JWT_SECRET_KEY", "x" * 64), ("JWT_ALGORITHM", "none"),
    ("JWT_HEADER_NAME", "X\nAuth"), ("JWT_HEADER_TYPE", ""),
    ("JWT_TOKEN_LOCATION", "query_string"),
])
def test_invalid_before_extensions(key, value):
    with patch("app.db.init_app") as initialize:
        with pytest.raises(ValueError, match=key):
            create_app({key: value})
        initialize.assert_not_called()
