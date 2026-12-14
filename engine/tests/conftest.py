import os
from datetime import date
from secrets import token_urlsafe

import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app import create_app
from app.extensions import db
from app.models import User


@pytest.fixture(scope="module")
def app():
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL to a migrated PostgreSQL test database")
    target = make_url(url)
    if target.get_backend_name() != "postgresql" or not (target.database or "").endswith("_test"):
        pytest.fail("Expected a PostgreSQL database with a name ending in _test")
    return create_app({"TESTING": True, "JWT_SECRET_KEY": token_urlsafe(32), "SQLALCHEMY_DATABASE_URI": url})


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
