from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import sleep, time
from unittest.mock import patch

import pytest
from flask_jwt_extended import create_access_token, decode_token
from redis.exceptions import ConnectionError
from sqlalchemy.exc import OperationalError

from app.middleware.auth import auth_required, roles_required
from app.models import UserRole
from app.repositories.user_repository import UserRepository


OUT = "/api/auth/logout"
ME = "/api/auth/me"


@pytest.fixture(scope="module", autouse=True)
def views(app):
    def ok():
        return {"ok": True}

    app.add_url_rule("/private", "private", auth_required()(ok))
    app.add_url_rule("/hiker", "hiker", roles_required(UserRole.HIKER)(ok))


@pytest.fixture
def cache(app):
    return app.extensions["redis"]


@pytest.fixture
def issued(app, client, account, cache):
    keys = []

    def issue(claims=None, user_id=None):
        with app.app_context():
            if claims is None:
                result = client.post("/api/auth/login", json=account[0])
                assert result.status_code == 200
                token = result.json["access_token"]
            else:
                token = create_access_token(identity=str(user_id or account[1]["id"]), additional_claims=claims)
            data = decode_token(token, allow_expired=True)
        key = "auth:revoked:" + data["jti"]
        assert not cache.exists(key)
        keys.append(key)
        return {"Authorization": "Bearer " + token}, key, data["exp"]

    yield issue
    if keys:
        cache.delete(*keys)


def error(response, status, code):
    assert response.status_code == status
    assert response.json["error"]["code"] == code
    assert set(response.json) == {"error"}


def test_logout(client, issued, cache, caplog, account):
    headers, key, exp = issued()
    other, other_key, _ = issued()
    assert client.get(ME, headers=headers).status_code == 200
    response = client.post(OUT + "?sub=0", headers={**headers, "X-User-Id": "0"},
                           json={"jti": other_key.split(":")[-1]})
    assert response.status_code == 200 and response.cache_control.no_store
    assert response.json == {"message": "Odjava je uspješna."}
    assert cache.get(key) == "1" and cache.expiretime(key) == exp
    assert 0 < cache.ttl(key) <= 1800
    for secret in [*account[0].values(), headers["Authorization"].split()[1], key]:
        assert secret not in caplog.text + response.text + cache.get(key)
    for path in (ME, "/private", "/hiker"):
        error(client.get(path, headers=headers), 401, "TOKEN_REVOKED")
    error(client.post(OUT, headers=headers), 401, "TOKEN_REVOKED")
    assert cache.expiretime(key) == exp
    for valid in (other, issued()[0]):
        assert client.get(ME, headers=valid).status_code == 200


def test_other_user(client, issued, login_email, account, app):
    from sqlalchemy import delete
    from app.extensions import db
    from app.models import User

    email = login_email()
    result = client.post("/api/auth/register", json={
        **account[0], "email": email, "first_name": "Ana", "last_name": "Ivić",
        "date_of_birth": "2000-02-29", "gender": "FEMALE", "country": "Srbija",
        "street": "Glavna", "street_number": "12A",
    })
    assert result.status_code == 201
    try:
        other = issued({}, result.json["user"]["id"])[0]
        assert client.post(OUT, headers=issued()[0]).status_code == 200
        assert client.get(ME, headers=other).json["user"]["email"] == email
    finally:
        with app.app_context(), db.engine.begin() as connection:
            connection.execute(delete(User).where(User.email == email))


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer invalid"}])
def test_invalid(client, headers):
    error(client.post(OUT, headers=headers), 401, "UNAUTHORIZED")


@pytest.mark.parametrize("claims,code", [
    ({"exp": 1}, "TOKEN_EXPIRED"), ({"jti": "bad"}, "UNAUTHORIZED"),
    ({"exp": "9999999999"}, "UNAUTHORIZED"), ({"type": "refresh"}, "UNAUTHORIZED"),
])
def test_claims(client, app, claims, code):
    with app.app_context():
        token = create_access_token(identity="1", additional_claims=claims)
    error(client.post(OUT, headers={"Authorization": "Bearer " + token}), 401, code)


def test_expiring(client, issued, cache, app, monkeypatch):
    monkeypatch.setitem(app.config, "JWT_DECODE_LEEWAY", 2)
    headers, key, exp = issued({"exp": int(time())})
    assert client.post(OUT, headers=headers).status_code == 200
    assert cache.expiretime(key) == exp + 2
    error(client.get(ME, headers=headers), 401, "TOKEN_REVOKED")
    sleep(max(0, exp + 2.1 - time()))
    assert not cache.exists(key)
    error(client.get(ME, headers=headers), 401, "TOKEN_EXPIRED")


def test_expiry_during_logout(client, issued, cache):
    headers, key, exp = issued()
    with patch("app.services.token_revocation.time", return_value=exp):
        error(client.post(OUT, headers=headers), 401, "TOKEN_EXPIRED")
    assert not cache.exists(key)


def test_concurrent(app, issued, cache, monkeypatch):
    headers, key, exp = issued()
    barrier = Barrier(4, timeout=10)
    write = cache.set

    def synchronized(*args, **kwargs):
        barrier.wait()
        return write(*args, **kwargs)

    def attempt(_):
        with app.test_client() as client:
            response = client.post(OUT, headers=headers)
            if response.status_code != 200:
                error(response, 401, "TOKEN_REVOKED")
            return response.status_code

    monkeypatch.setattr(cache, "set", synchronized)
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(attempt, range(4))) == [200, 401, 401, 401]
    assert cache.expiretime(key) == exp
    error(app.test_client().get(ME, headers=headers), 401, "TOKEN_REVOKED")


@pytest.mark.parametrize("method", ["exists", "set", "lost", "database"])
def test_unavailable(client, issued, cache, method, caplog):
    headers, key, _ = issued()
    write = cache.set

    def fail(*args, **kwargs):
        if method == "lost":
            write(*args, **kwargs)
        if method == "database":
            raise OperationalError("private", {}, Exception())
        raise ConnectionError("private")

    target = (UserRepository, "get_by_id") if method == "database" else (cache, "set" if method == "lost" else method)
    with patch.object(*target, side_effect=fail):
        response = client.post(OUT, headers=headers)
        error(response, 503, "SERVICE_UNAVAILABLE")
        if method == "exists":
            error(client.get(ME, headers=headers), 503, "SERVICE_UNAVAILABLE")
    assert "private" not in caplog.text + response.text
    assert bool(cache.exists(key)) == (method == "lost")
