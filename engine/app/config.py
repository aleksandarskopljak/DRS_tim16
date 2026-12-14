import os
import re
from datetime import timedelta


class Config:
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg2://drs_user:drs_password@localhost:5432/drs_db"
    )

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"hide_parameters": True}

    REDIS_URL = os.getenv(
        "REDIS_URL",
        "redis://localhost:6379/0"
    )

    CLIENT_URL = os.getenv(
        "CLIENT_URL",
        "http://localhost:5173"
    )


_NUMERIC_DEFAULTS = {
    "JWT_ACCESS_TOKEN_EXPIRES_MINUTES": 30,
    "AUTH_MAX_FAILED_ATTEMPTS": 3,
    "AUTH_LOCKOUT_SECONDS": 900,
    "AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS": 900,
}


def auth_settings():
    return {
        **{key: os.getenv(key, default) for key, default in _NUMERIC_DEFAULTS.items()},
        "JWT_SECRET_KEY": os.getenv("JWT_SECRET_KEY"),
        "JWT_ALGORITHM": os.getenv("JWT_ALGORITHM", "HS256"),
        "JWT_TOKEN_LOCATION": os.getenv("JWT_TOKEN_LOCATION", "headers"),
        "JWT_HEADER_NAME": os.getenv("JWT_HEADER_NAME", "Authorization"),
        "JWT_HEADER_TYPE": os.getenv("JWT_HEADER_TYPE", "Bearer"),
    }


def validate_auth_config(config):
    algorithm = config["JWT_ALGORITHM"]
    if algorithm not in ("HS256", "HS384", "HS512"):
        raise ValueError("Unsupported JWT_ALGORITHM")
    minimum = int(algorithm[2:]) // 8
    secret = config["JWT_SECRET_KEY"]
    if (
        not isinstance(secret, str)
        or secret.strip() == "replace-with-local-secret"
        or len(secret.strip().encode()) < minimum
        or len(set(secret.strip())) < 2
    ):
        raise ValueError(f"JWT_SECRET_KEY requires at least {minimum} random bytes")

    for key in _NUMERIC_DEFAULTS:
        value = config[key]
        if not re.fullmatch(r"[1-9][0-9]{0,9}", str(value)) or int(value) > 2**31 - 1:
            raise ValueError(f"{key} must be a positive 32-bit integer")
        config[key] = int(value)
    config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(minutes=config["JWT_ACCESS_TOKEN_EXPIRES_MINUTES"])

    if config["JWT_TOKEN_LOCATION"] != "headers":
        raise ValueError("JWT_TOKEN_LOCATION must be headers")
    for key in ("JWT_HEADER_NAME", "JWT_HEADER_TYPE"):
        if not isinstance(config[key], str) or not re.fullmatch(r"[A-Za-z0-9-]+", config[key]):
            raise ValueError(f"Invalid {key}")
