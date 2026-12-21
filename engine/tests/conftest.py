import os
import re
from datetime import date
from secrets import token_urlsafe
from urllib.parse import urlsplit
from uuid import uuid4

import pytest
from sqlalchemy import delete, update
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app import create_app
from app.extensions import db
from app.models import User
from app.services.login_protection import login_key


def isolated_app():
    redis_url = os.getenv("TEST_REDIS_URL", "")
    match = re.fullmatch(r"redis://127\.0\.0\.1:([1-9][0-9]{0,4})/0", redis_url)
    if not match:
        pytest.fail("Set TEST_REDIS_URL to redis://127.0.0.1:<dedicated port>/0")
    port = int(match.group(1))
    if port > 65535 or port == 6379:
        pytest.fail("Invalid or reserved TEST_REDIS_URL port")
    run_id = os.getenv("TEST_REDIS_RUN_ID", "")
    if not re.fullmatch("[0-9a-f]{40}", run_id):
        pytest.fail("Set TEST_REDIS_RUN_ID from the dedicated Redis container")

    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_DATABASE_URL to a migrated PostgreSQL test database")
    target = make_url(url)
    if (target.get_backend_name() != "postgresql" or target.query
            or not (target.database or "").endswith("_test")):
        pytest.fail("Expected a PostgreSQL database ending in _test without URL options")

    # The factory loads .env and constructs lazy clients. Check effective development
    # settings before opening a connection, even when hosts or database numbers differ.
    instance = create_app({
        "TESTING": True, "JWT_SECRET_KEY": token_urlsafe(32),
        "SQLALCHEMY_DATABASE_URI": url, "REDIS_URL": redis_url,
    })
    if port == (urlsplit(os.getenv("REDIS_URL", "")).port or 6379):
        pytest.fail("TEST_REDIS_URL must use a different port from development")
    development_db = os.getenv("DATABASE_URL")
    if development_db and make_url(development_db).database == target.database:
        pytest.fail("TEST_DATABASE_URL must use a different database name from development")

    # A different port could still forward to the same service.
    cache = instance.extensions["redis"]
    if cache.info("server").get("run_id") != run_id:
        pytest.fail("Redis server does not match TEST_REDIS_RUN_ID")
    return instance


@pytest.fixture(scope="module")
def app():
    return isolated_app()


@pytest.fixture
def session(app):
    with app.app_context(), db.engine.connect() as connection:
        transaction = connection.begin()
        try:
            with Session(connection) as session:
                yield session
        finally:
            if transaction.is_active:
                transaction.rollback()


@pytest.fixture
def user():
    account = User(
        first_name="Ana", last_name="Ivić", email=" Ana@Example.ORG ",
        date_of_birth=date(2000, 1, 2), gender="FEMALE", country="Srbija",
        street="Glavna", street_number="12A",
    )
    account.set_password(token_urlsafe())
    return account


@pytest.fixture
def login_email(app):
    keys = []

    def generate():
        email = f"{uuid4().hex}@example.org"
        key = login_key(email)
        if app.extensions["redis"].exists(key):
            pytest.fail("Generated login key is already in use")
        keys.append(key)
        return email

    yield generate
    if keys:
        app.extensions["redis"].delete(*keys)


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def account(app, client, login_email):
    credentials = {"email": login_email(), "password": token_urlsafe(24)}
    response = client.post("/api/auth/register", json={
        **credentials, "first_name": "Ana", "last_name": "Ivić", "date_of_birth": "2000-02-29",
        "gender": "FEMALE", "country": "Srbija", "street": "Glavna", "street_number": "12A",
    })
    assert response.status_code == 201
    try:
        yield credentials, response.json["user"]
    finally:
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(delete(User).where(User.email == credentials["email"]))


@pytest.fixture
def member(app, client, login_email):
    """Create a logged-in user with the given role; returns (headers, user id)."""
    ids = []

    def create(role):
        credentials = {"email": login_email(), "password": token_urlsafe(24)}
        response = client.post("/api/auth/register", json={
            **credentials, "first_name": "Marko", "last_name": "Marković", "date_of_birth": "2000-01-01",
            "gender": "MALE", "country": "Srbija", "street": "Testna", "street_number": "1",
        })
        assert response.status_code == 201
        user_id = response.json["user"]["id"]
        ids.append(user_id)
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(update(User).where(User.id == user_id).values(role=role))
        login = client.post("/api/auth/login", json=credentials)
        assert login.status_code == 200
        return {"Authorization": f"Bearer {login.json['access_token']}"}, user_id

    try:
        yield create
    finally:
        # trails.author_id cascades, so the trails of these users go with them.
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(delete(User).where(User.id.in_(ids)))


@pytest.fixture
def trail_data():
    return {
        "name": "Uspon na Midžor", "mountain_range": "Stara planina",
        "trail_type": "SUMMIT", "difficulty": "MEDIUM",
        "length_km": 12.35, "elevation_gain_m": 900, "estimated_duration_minutes": 240,
        "highest_point_m": 2169, "highest_point_lat": 43.395, "highest_point_lng": 22.678611,
        "recommended_season": "SUMMER", "recommended_time_of_day": "MORNING",
        "max_group_size": 12, "equipment": "Cipele, štapovi", "route_description": "Babin zub, pa grebenom.",
        "is_marked": True, "has_water_source": True, "has_mountain_hut": False,
        "kid_friendly": False, "pet_friendly": True,
    }
