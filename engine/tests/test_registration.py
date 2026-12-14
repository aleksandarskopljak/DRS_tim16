from concurrent.futures import ThreadPoolExecutor
from datetime import date
from secrets import token_urlsafe
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError

from app.extensions import db
from app.models import User, UserRole
from app.repositories.user_repository import UserRepository
from app.services import auth_service


URL = "/api/auth/register"


@pytest.fixture
def payload(app):
    email = f"{uuid4().hex}@example.org"
    yield {
        "first_name": "Ана", "last_name": "Ivić", "email": email,
        "password": token_urlsafe(20), "date_of_birth": "2000-02-29",
        "gender": "FEMALE", "country": "Srbija", "street": "Glavna",
        "street_number": "12A",
    }
    # HTTP requests commit independently. Remove only this test's unique address.
    with app.app_context(), db.engine.begin() as connection:
        connection.execute(delete(User).where(User.email == email))


@pytest.fixture
def client(app):
    return app.test_client()


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.is_json
    assert set(response.json) == {"error"}
    assert response.json["error"]["code"] == code


def test_register(client, session, payload, caplog):
    response = client.post(URL, json=dict(payload, email=f" {payload['email'].upper()} "))
    assert response.status_code == 201
    assert set(response.json) == {"message", "user"}
    result = response.json["user"]
    user = session.get(User, result["id"])
    assert user.role is UserRole.HIKER
    assert user.profile_image is None and user.profile_image_content_type is None
    assert user.date_of_birth == date(2000, 2, 29)
    for field in ("first_name", "last_name", "email", "gender", "country", "street", "street_number"):
        assert getattr(user, field) == payload[field]
    assert user.password_hash.startswith("scrypt:")
    assert user.check_password(payload["password"])
    assert not user.check_password("wrong")
    assert result == {
        "id": user.id, "first_name": "Ана", "last_name": "Ivić",
        "email": payload["email"], "role": "HIKER", "profile_image": None,
        "created_at": user.created_at.isoformat().replace("+00:00", "Z"),
    }
    for secret in (payload["password"], user.password_hash, "password_hash"):
        assert secret not in response.text
        assert secret not in caplog.text


@pytest.mark.parametrize("mixed_case", [False, True])
def test_duplicate(client, payload, mixed_case):
    assert client.post(URL, json=payload).status_code == 201
    email = payload["email"]
    if mixed_case:
        email = f" {email.upper()} "
    response = client.post(URL, json=dict(payload, email=email))
    assert_error(response, 409, "EMAIL_ALREADY_EXISTS")


def test_concurrent_registration(app, payload, session, monkeypatch):
    barrier = Barrier(2, timeout=10)
    original = UserRepository.email_exists

    def synchronized_check(repo, email):
        exists = original(repo, email)
        assert not exists
        barrier.wait()  # Both transactions must pass the pre-check before inserting.
        return exists

    monkeypatch.setattr(UserRepository, "email_exists", synchronized_check)

    def submit(email):
        with app.test_client() as client:
            return client.post(URL, json=dict(payload, email=email))

    email = payload["email"]
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(submit, [email, email.upper()]))
    success, conflict = sorted(responses, key=lambda response: response.status_code)
    assert success.status_code == 201
    assert_error(conflict, 409, "EMAIL_ALREADY_EXISTS")
    ids = session.scalars(select(User.id).where(User.email == email)).all()
    assert ids == [success.json["user"]["id"]]


@pytest.mark.parametrize("field", [
    "first_name", "last_name", "email", "password", "date_of_birth",
    "gender", "country", "street", "street_number",
])
def test_missing(client, payload, field):
    body = payload.copy()
    del body[field]
    response = client.post(URL, json=body)
    assert_error(response, 400, "VALIDATION_ERROR")
    assert field in response.json["error"]["fields"]


@pytest.mark.parametrize("change", [
    {"role": "ADMIN"}, {"role": "AUTHOR"}, {"id": 4}, {"password_hash": "test"},
    {"unknown": True}, {"profile_image": "content"}, {"email": "invalid"},
    {"password": "short"}, {"gender": "INVALID"}, {"date_of_birth": "2025-02-29"},
    {"first_name": None}, {"street_number": 12},
])
def test_invalid(client, payload, change):
    response = client.post(URL, json={**payload, **change})
    assert_error(response, 400, "VALIDATION_ERROR")


@pytest.mark.parametrize("body", ["{", "", "null", "[]", "42"])
def test_invalid_json(client, body):
    response = client.post(URL, data=body, content_type="application/json")
    assert_error(response, 400, "VALIDATION_ERROR")


def test_wrong_content_type(client, payload):
    assert_error(client.post(URL, data=payload), 400, "VALIDATION_ERROR")


def test_other_unique_violation(client, session, payload, monkeypatch):
    first = client.post(URL, json=payload)
    assert first.status_code == 201
    original = UserRepository.add

    def duplicate_id(repo, user):
        user.id = first.json["user"]["id"]
        original(repo, user)

    monkeypatch.setattr(UserRepository, "add", duplicate_id)
    other = dict(payload, email="other-" + payload["email"])
    response = client.post(URL, json=other)
    assert_error(response, 500, "INTERNAL_ERROR")
    assert "users_pkey" not in response.text
    assert UserRepository(session).get_by_email(other["email"]) is None


def test_rollback_after_flush(app, client, payload, monkeypatch, caplog):
    def fail(user):
        assert user.id is not None
        raise RuntimeError(f"{payload['password']} {user.password_hash}")

    with app.app_context():
        with monkeypatch.context() as patch:
            patch.setattr(auth_service, "serialize_auth_user", fail)
            response = client.post(URL, json=payload)
        assert_error(response, 500, "INTERNAL_ERROR")
        assert not db.session().in_transaction()
        for secret in (payload["password"], "scrypt:", "Traceback"):
            assert secret not in response.text + caplog.text
        assert client.post(URL, json=payload).status_code == 201


def test_unavailable(client, payload, monkeypatch):
    def unavailable(repo, email):
        raise OperationalError("SELECT private", {}, Exception("private"))

    monkeypatch.setattr(UserRepository, "email_exists", unavailable)
    response = client.post(URL, json=payload)
    assert_error(response, 503, "SERVICE_UNAVAILABLE")
    assert "private" not in response.text
