from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Barrier, Event
from time import monotonic, sleep
from unittest.mock import patch

import pytest
from redis.exceptions import ConnectionError
from sqlalchemy.exc import OperationalError

from app.models import User
from app.repositories.user_repository import UserRepository
from app.services.login_protection import login_key


LOGIN = "/api/auth/login"


@pytest.fixture
def cache(app):
    return app.extensions["redis"]


@pytest.fixture
def credentials(account):
    return account[0]


def fail(client, email):
    return client.post(LOGIN, json={"email": email, "password": "wrong"})


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.json["error"]["code"] == code
    assert set(response.json) == {"error"}
    assert "access_token" not in response.text


def blocked(response):
    assert_error(response, 429, "LOGIN_TEMPORARILY_BLOCKED")
    return int(response.headers["Retry-After"])


def expire(cache, key):
    assert cache.pexpire(key, 50)
    deadline = monotonic() + 2
    while cache.exists(key) and monotonic() < deadline:
        sleep(0.01)
    assert cache.pttl(key) == -2


def test_window_and_lockout(client, credentials, cache, caplog):
    email = credentials["email"]
    key = login_key(email)
    assert key == "auth:login:" + sha256(email.encode()).hexdigest()
    assert_error(fail(client, email), 401, "INVALID_CREDENTIALS")
    assert cache.get(key) == "1"
    assert 895 < cache.ttl(key) <= 900
    cache.pexpire(key, 60000)
    assert_error(fail(client, f"  {email.upper()} "), 401, "INVALID_CREDENTIALS")
    assert cache.get(key) == "2" and 0 < cache.pttl(key) <= 60000
    response = fail(client, email)
    assert blocked(response) == 900
    assert cache.get(key) == "locked" and 895 < cache.ttl(key) <= 900
    cache.pexpire(key, 40700)
    deadline = cache.pexpiretime(key)
    with patch.object(UserRepository, "get_by_email") as lookup:
        for password in (credentials["password"], "wrong"):
            response = client.post(LOGIN, json={"email": email.upper(), "password": password})
            assert blocked(response) == 41
            assert cache.pexpiretime(key) == deadline
            for secret in (email, credentials["password"], key, "scrypt:"):
                assert secret not in response.text + caplog.text
        lookup.assert_not_called()
    expire(cache, key)
    assert client.post(LOGIN, json=credentials).status_code == 200


def test_success_resets(client, credentials, cache):
    email = credentials["email"]
    for _ in range(2):
        assert fail(client, email).status_code == 401
    assert client.post(LOGIN, json=credentials).status_code == 200
    assert not cache.exists(login_key(email))
    assert fail(client, email).status_code == 401
    assert cache.get(login_key(email)) == "1"


def test_counter_expires(client, login_email, cache):
    email = login_email()
    assert fail(client, email).status_code == 401
    expire(cache, login_key(email))
    assert fail(client, email).status_code == 401
    assert cache.get(login_key(email)) == "1"


def test_independent_and_identical(client, credentials, login_email, cache):
    first, second = credentials["email"], login_email()
    for attempt, status in enumerate((401, 401, 429, 429), 1):
        a = fail(client, first)
        if attempt == 3:
            assert cache.get(login_key(second)) == "2"
            assert cache.get(login_key(first)) == "locked"
        b = fail(client, second)
        assert a.status_code == b.status_code == status
        assert a.data == b.data
        if status == 429:
            assert 0 < blocked(a) <= 900 and 0 < blocked(b) <= 900


def test_invalid_requests(client, credentials, cache):
    email = credentials["email"]
    for body in ({"email": email}, {**credentials, "role": "ADMIN"}, dict(credentials, password=" ")):
        assert client.post(LOGIN, json=body).status_code == 400
    assert client.post(LOGIN, data="{", content_type="application/json").status_code == 400
    assert not cache.exists(login_key(email))


def test_configuration(app, client, login_email, cache, monkeypatch):
    email = login_email()
    monkeypatch.setitem(app.config, "AUTH_MAX_FAILED_ATTEMPTS", 2)
    monkeypatch.setitem(app.config, "AUTH_LOCKOUT_SECONDS", 13)
    monkeypatch.setitem(app.config, "AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS", 24)
    assert fail(client, email).status_code == 401
    assert 22 <= cache.ttl(login_key(email)) <= 24
    assert blocked(fail(client, email)) == 13
    assert 11 <= cache.ttl(login_key(email)) <= 13


@pytest.mark.parametrize("state,ttl", [("locked", None), ("1", None), ("unknown", 60)])
def test_unreliable_state(client, credentials, cache, state, ttl):
    cache.set(login_key(credentials["email"]), state, ex=ttl)
    assert_error(client.post(LOGIN, json=credentials), 503, "SERVICE_UNAVAILABLE")


@pytest.mark.parametrize("action", ["check", "success", "failure"])
def test_redis_failure(client, credentials, cache, monkeypatch, action, caplog):
    real_eval = cache.eval

    def unavailable(script, count, key, operation, *args):
        if action == operation:
            raise ConnectionError("private connection details")
        return real_eval(script, count, key, operation, *args)

    monkeypatch.setattr(cache, "eval", unavailable)
    body = credentials if action != "failure" else dict(credentials, password="wrong")
    with patch("app.services.auth_service.create_access_token") as issue:
        response = client.post(LOGIN, json=body)
        assert_error(response, 503, "SERVICE_UNAVAILABLE")
        issue.assert_not_called()
    assert "private connection details" not in caplog.text + response.text


@pytest.mark.parametrize("error,status", [
    (OperationalError("sql", {}, Exception()), 503), (RuntimeError(), 500),
])
def test_server_errors_not_counted(client, credentials, cache, error, status):
    email = credentials["email"]
    assert fail(client, email).status_code == 401
    with patch.object(UserRepository, "get_by_email", side_effect=error):
        assert client.post(LOGIN, json=credentials).status_code == status
    assert cache.get(login_key(email)) == "1"


def test_parallel_failures(app, credentials, cache, monkeypatch):
    email = credentials["email"]
    barrier = Barrier(5, timeout=15)
    original = User.check_password

    def synchronized(user, password):
        result = original(user, password)
        barrier.wait()
        return result

    def attempt(_):
        with app.test_client() as client:
            response = fail(client, email)
            if response.status_code == 429:
                blocked(response)
            return response.status_code, cache.pexpiretime(login_key(email))

    monkeypatch.setattr(User, "check_password", synchronized)
    with ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(attempt, range(5)))
    assert sorted(status for status, _ in results) == [401, 401, 429, 429, 429]
    assert len({deadline for status, deadline in results if status == 429}) == 1
    assert cache.get(login_key(email)) == "locked"


def test_lock_wins_during_valid_password_check(app, client, credentials, cache, monkeypatch):
    email = credentials["email"]
    for _ in range(2):
        assert fail(client, email).status_code == 401
    checked, resume = Event(), Event()
    original = User.check_password

    def pause_valid(user, password):
        result = original(user, password)
        if result:
            checked.set()
            assert resume.wait(10)
        return result

    def valid_login():
        with app.test_client() as other:
            return other.post(LOGIN, json=credentials)

    monkeypatch.setattr(User, "check_password", pause_valid)
    with patch("app.services.auth_service.create_access_token") as issue:
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(valid_login)
            try:
                assert checked.wait(10)
                assert blocked(fail(client, email)) == 900
                deadline = cache.pexpiretime(login_key(email))
            finally:
                resume.set()
            assert blocked(pending.result()) > 0
        issue.assert_not_called()
    assert cache.get(login_key(email)) == "locked"
    assert cache.pexpiretime(login_key(email)) == deadline


def test_success_before_pending_failure(app, client, credentials, cache, monkeypatch):
    email = credentials["email"]
    for _ in range(2):
        assert fail(client, email).status_code == 401
    checked, resume = Event(), Event()
    original = User.check_password

    def pause_failure(user, password):
        result = original(user, password)
        if not result:
            checked.set()
            assert resume.wait(10)
        return result

    def invalid_login():
        with app.test_client() as other:
            return fail(other, email)

    monkeypatch.setattr(User, "check_password", pause_failure)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(invalid_login)
        try:
            assert checked.wait(10)
            response = client.post(LOGIN, json=credentials)
            assert response.status_code == 200 and response.json["access_token"]
            assert not cache.exists(login_key(email))
        finally:
            resume.set()
        assert_error(pending.result(), 401, "INVALID_CREDENTIALS")
    assert cache.get(login_key(email)) == "1"


def test_retry_after_cors(app, client, credentials):
    origin = app.config["CLIENT_URL"]
    for status in (401, 401, 429):
        response = client.post(LOGIN, headers={"Origin": origin},
                               json=dict(credentials, password="wrong"))
        assert response.status_code == status
    assert blocked(response) == 900
    assert response.headers["Access-Control-Allow-Origin"] == origin
    assert "Retry-After" in response.headers["Access-Control-Expose-Headers"]
    denied = client.post(LOGIN, headers={"Origin": "https://other.invalid"}, json=credentials)
    assert blocked(denied) > 0
    assert "Access-Control-Allow-Origin" not in denied.headers
    assert "Access-Control-Expose-Headers" not in denied.headers
