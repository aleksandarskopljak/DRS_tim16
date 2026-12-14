from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from threading import Barrier
from unittest.mock import patch

import pytest
from sqlalchemy import delete, update
from sqlalchemy.exc import OperationalError

from app.extensions import db
from app.middleware.auth import roles_required
from app.models import User, UserRole
from app.repositories.user_repository import UserRepository
from app.services.auth_service import EmailAlreadyExists, create_admin


@pytest.fixture(scope="module", autouse=True)
def admin_view(app):
    @app.get("/test/admin-only")
    @roles_required(UserRole.ADMIN)
    def admin_only():
        return {"ok": True}


@pytest.fixture
def data(app, login_email):
    email = login_email()
    yield dict(first_name="Ana", last_name="Ivić", email=email, date_of_birth="2000-02-29",
               gender="FEMALE", country="Srbija", street="Glavna", street_number="12A",
               password=token_urlsafe(24))
    with app.app_context(), db.engine.begin() as connection:
        connection.execute(delete(User).where(User.email == email))


def invoke(app, data, confirmation=None):
    values = [*data.values(), confirmation or data["password"]]
    return app.test_cli_runner().invoke(args=["create-admin"], input="\n".join(values) + "\n")


def access(client, data):
    result = client.post("/api/auth/login", json={k: data[k] for k in ("email", "password")})
    assert result.status_code == 200
    return client.get("/test/admin-only", headers={"Authorization": "Bearer " + result.json["access_token"]})


def test_create(app, data, client, caplog):
    mixed = " " + data["email"].upper() + " "
    result = invoke(app, dict(data, email=mixed))
    assert result.exit_code == 0 and "kreiran" in result.output
    with app.app_context():
        user = UserRepository().get_by_email(data["email"])
        assert user.email == data["email"] and user.role == UserRole.ADMIN
        assert user.password_hash.startswith("scrypt:") and user.check_password(data["password"])
        for secret in [mixed.strip(), *data.values(), user.password_hash]:
            assert secret not in result.output.replace("Pol (MALE, FEMALE, OTHER)", "") + caplog.text
    assert access(client, data).status_code == 200


@pytest.mark.parametrize("field", [
    "first_name", "last_name", "email", "date_of_birth", "gender",
    "country", "street", "street_number", "password",
])
def test_required(app, data, field):
    result = invoke(app, dict(data, **{field: " "}))
    assert result.exit_code == 1 and field in result.output


def test_password(app, data):
    assert invoke(app, dict(data, password=token_urlsafe(4))).exit_code == 1
    result = invoke(app, data, token_urlsafe())
    assert result.exit_code == 1 and "ne podudaraju" in result.output
    with app.app_context():
        assert not UserRepository().email_exists(data["email"])


@pytest.mark.parametrize("role", list(UserRole))
def test_existing(app, data, role):
    assert invoke(app, data).exit_code == 0
    with app.app_context():
        db.session.execute(update(User).where(User.email == data["email"]).values(role=role))
        db.session.commit()
        original = UserRepository().get_by_email(data["email"]).password_hash
    result = invoke(app, dict(data, email=data["email"].upper(), password=token_urlsafe()))
    assert result.exit_code == 1 and "zauzet" in result.output
    with app.app_context():
        user = UserRepository().get_by_email(data["email"])
        assert user.role == role and user.password_hash == original


def test_public(client, data):
    url = "/api/auth/register"
    assert client.post(url, json=dict(data, role="ADMIN")).status_code == 400
    response = client.post(url, json=data)
    assert response.status_code == 201 and response.json["user"]["role"] == "HIKER"
    assert access(client, data).status_code == 403


@pytest.mark.parametrize("offline", [True, False])
def test_failure(app, data, offline, caplog):
    if offline:
        failure = OperationalError("private-details", {}, Exception())
        target = "app.repositories.user_repository.UserRepository.email_exists"
    else:
        # Serialization runs after flush but before commit.
        failure = RuntimeError("private-details")
        target = "app.services.auth_service.serialize_auth_user"
    with patch(target, side_effect=failure) as failing:
        result = invoke(app, data)
        failing.assert_called_once()
    assert result.exit_code == 1
    assert "private-details" not in result.output + caplog.text
    assert data["password"] not in result.output + caplog.text
    with app.app_context():
        assert not UserRepository().email_exists(data["email"])


def test_concurrent(app, data, monkeypatch):
    barrier = Barrier(2, timeout=10)
    original = UserRepository.email_exists

    def synchronized(repo, email):
        exists = original(repo, email)
        barrier.wait()
        return exists

    def attempt(email):
        with app.app_context():
            try:
                create_admin(dict(data, email=email))
            except EmailAlreadyExists:
                return False
            return True

    monkeypatch.setattr(UserRepository, "email_exists", synchronized)
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, [data["email"], data["email"].upper()])) == [False, True]
    with app.app_context():
        assert User.query.filter_by(email=data["email"]).one().role == UserRole.ADMIN
