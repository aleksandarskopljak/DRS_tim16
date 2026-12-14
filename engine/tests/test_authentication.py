import json
from datetime import timedelta
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from flask_jwt_extended import create_access_token, decode_token
from jwt import get_unverified_header
from sqlalchemy import delete, select, update
from sqlalchemy.exc import OperationalError

from app.extensions import db
from app.middleware.auth import get_current_user, roles_required
from app.models import User, UserRole
from app.repositories.user_repository import UserRepository


LOGIN = "/api/auth/login"
ME = "/api/auth/me"


@pytest.fixture(scope="module", autouse=True)
def protected_views(app):
    def identity():
        return {"id": get_current_user().id}

    for role in UserRole:
        app.add_url_rule(f"/test/{role.value}", role.value, roles_required(role)(identity))
    app.add_url_rule("/test/shared", "shared", roles_required(UserRole.AUTHOR, UserRole.ADMIN)(identity))


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def account(app, client):
    credentials = {"email": f"{uuid4().hex}@example.org", "password": token_urlsafe(24)}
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


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def headers(client, account):
    return bearer(client.post(LOGIN, json=account[0]).json["access_token"])


def assert_error(response, status=401, code="UNAUTHORIZED"):
    assert response.status_code == status
    assert set(response.json) == {"error"}
    assert response.json["error"]["code"] == code
    assert response.json["error"]["message"]
    if status != 400:
        assert set(response.json["error"]) == {"code", "message"}


def test_login_and_me(app, client, account, caplog):
    credentials, profile = account
    response = client.post(LOGIN, json=dict(credentials, email=f" {credentials['email'].upper()} "))
    assert response.status_code == 200 and response.cache_control.no_store
    result = response.json
    assert set(result) == {"user", "access_token", "token_type"}
    assert result["user"] == profile
    assert result["token_type"] == "Bearer"
    token = result["access_token"]
    with app.app_context():
        claims = decode_token(token)
        stored_hash = db.session.scalar(select(User.password_hash).where(User.id == profile["id"]))
    assert get_unverified_header(token)["alg"] == app.config["JWT_ALGORITHM"]
    assert claims["sub"] == str(profile["id"])
    assert claims["jti"] and claims["type"] == "access"
    assert claims["exp"] - claims["iat"] == app.config["JWT_ACCESS_TOKEN_EXPIRES"].total_seconds()
    assert set(claims) <= {"sub", "exp", "iat", "nbf", "jti", "type", "fresh", "csrf"}
    headers = {**bearer(token), "X-User-Id": "0", "X-Role": "ADMIN"}
    me = client.get(ME + "?id=0&role=ADMIN", headers=headers, json={"role": "ADMIN"})
    assert me.status_code == 200 and me.cache_control.no_store
    assert me.json == {"user": profile}
    for private in (credentials["password"], stored_hash, "password_hash", app.config["JWT_SECRET_KEY"]):
        assert private not in response.text + me.text + json.dumps(claims) + caplog.text
    assert token not in caplog.text


def test_indistinguishable_failures(client, account, monkeypatch, caplog):
    credentials, _ = account
    checked = []
    original = User.check_password

    def check(user, password):
        checked.append(user.password_hash)
        return original(user, password)

    monkeypatch.setattr(User, "check_password", check)
    wrong = token_urlsafe(16)
    invalid = client.post(LOGIN, json=dict(credentials, password=wrong))
    assert_error(invalid, 401, "INVALID_CREDENTIALS")
    for _ in range(2):
        missing = client.post(LOGIN, json=dict(credentials, email=f"{uuid4().hex}@example.org"))
        assert_error(missing, 401, "INVALID_CREDENTIALS")
        assert invalid.data == missing.data
    assert len(checked) == 3 and checked[0] != checked[1] == checked[2]
    assert all(value.startswith("scrypt:") for value in checked)
    for value in [*checked, wrong, credentials["password"]]:
        assert value not in caplog.text + invalid.text


@pytest.mark.parametrize("body", [
    {}, {"email": "a@example.org"}, {"password": "x"}, [],
    {"email": "a@example.org", "password": "x", "role": "ADMIN"},
    {"email": "a@example.org", "password": "x" * 129},
])
def test_invalid_body(client, body):
    assert_error(client.post(LOGIN, json=body), 400, "VALIDATION_ERROR")


def test_invalid_json(client):
    assert_error(client.post(LOGIN, data="{", content_type="application/json"), 400, "VALIDATION_ERROR")


@pytest.mark.parametrize("headers", [{}, bearer("invalid"), {"Authorization": "Basic abc"}])
@pytest.mark.parametrize("path", [ME, "/test/ADMIN"])
def test_unauthorized(client, path, headers):
    assert_error(client.get(path, headers=headers))


def test_changed_signed_payload(app, client, headers, account):
    with app.app_context():
        other = create_access_token(identity=str(account[1]["id"]))
    header, _, signature = headers["Authorization"].split()[1].split(".")
    altered = ".".join([header, other.split(".")[1], signature])
    assert_error(client.get(ME, headers=bearer(altered)))


def test_expired(app, client, account):
    with app.app_context():
        token = create_access_token(identity=str(account[1]["id"]), expires_delta=timedelta(seconds=-1))
    assert_error(client.get(ME, headers=bearer(token)), 401, "TOKEN_EXPIRED")


@pytest.mark.parametrize("identity", ["", "0", "-1", "01", "1.0", "abc", "2147483648", 1, None])
def test_invalid_subject(app, client, identity, monkeypatch):
    def unexpected(*args):
        pytest.fail("Invalid identity reached the repository")

    monkeypatch.setattr(UserRepository, "get_by_id", unexpected)
    with app.app_context():
        token = create_access_token(identity=identity)
    assert_error(client.get(ME, headers=bearer(token)))


@pytest.mark.parametrize("claims", [{"type": "refresh"}, {"jti": ""}])
def test_invalid_claims(app, client, account, claims):
    with app.app_context():
        token = create_access_token(identity=str(account[1]["id"]), additional_claims=claims)
    assert_error(client.get(ME, headers=bearer(token)))


def test_no_expiration(app, client, account):
    with app.app_context():
        token = create_access_token(identity=str(account[1]["id"]), expires_delta=False)
    assert_error(client.get(ME, headers=bearer(token)))


def test_deleted_user(app, client, account, headers):
    with app.app_context(), db.engine.begin() as connection:
        connection.execute(delete(User).where(User.id == account[1]["id"]))
    assert_error(client.get(ME, headers=headers))
    assert_error(client.get("/test/HIKER", headers=headers))


def test_role_changes_same_token(app, client, account, headers):
    user_id = account[1]["id"]
    for role in (UserRole.HIKER, UserRole.AUTHOR, UserRole.ADMIN, UserRole.HIKER):
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(update(User).where(User.id == user_id).values(role=role))
        assert client.get(ME, headers=headers).json["user"]["role"] == role.value
        for path in ("HIKER", "AUTHOR", "ADMIN", "shared"):
            response = client.get("/test/" + path, headers=headers)
            if path == role.value or (path == "shared" and role in (UserRole.AUTHOR, UserRole.ADMIN)):
                assert response.status_code == 200 and response.json == {"id": user_id}
            else:
                assert_error(response, 403, "FORBIDDEN")


def test_stale_claim_ignored(app, client, account):
    with app.app_context():
        token = create_access_token(identity=str(account[1]["id"]), additional_claims={"role": "ADMIN"})
    assert_error(client.get("/test/ADMIN", headers=bearer(token)), 403, "FORBIDDEN")


@pytest.mark.parametrize("roles", [(), ("ADMIN",)])
def test_invalid_role_configuration(roles):
    with pytest.raises(ValueError):
        roles_required(*roles)


@pytest.mark.parametrize("status,code", [(503, "SERVICE_UNAVAILABLE"), (500, "INTERNAL_ERROR")])
def test_repository_failure(client, account, headers, monkeypatch, caplog, status, code):
    def fail(*args):
        if status == 503:
            raise OperationalError("private SQL", {}, Exception("private details"))
        raise RuntimeError("private details")

    monkeypatch.setattr(UserRepository, "get_by_email", fail)
    monkeypatch.setattr(UserRepository, "get_by_id", fail)
    for response in (client.post(LOGIN, json=account[0]), client.get(ME, headers=headers)):
        assert_error(response, status, code)
        assert "private" not in response.text + caplog.text
