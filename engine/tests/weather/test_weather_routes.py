from secrets import token_urlsafe
from types import SimpleNamespace
from unittest.mock import patch

from fakeredis import FakeRedis
from redis.exceptions import ConnectionError as RedisConnectionError
import pytest
import requests
from flask_jwt_extended import create_access_token

from app import create_app


@pytest.fixture
def client():
    app = create_app({
        "TESTING": True,
        "JWT_SECRET_KEY": token_urlsafe(64),
        "SQLALCHEMY_DATABASE_URI": "sqlite://",
    })
    app.extensions["redis"] = FakeRedis(decode_responses=True)
    with app.app_context():
        token = create_access_token(identity="1")
    with patch("app.middleware.auth.is_revoked", return_value=False), \
            patch("app.middleware.auth.UserRepository.get_by_id", return_value=object()):
        client = app.test_client()
        client.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
        yield client


@pytest.fixture
def lookup():
    with patch("app.repositories.trail_repository.TrailRepository.get_by_id") as find:
        find.return_value = SimpleNamespace(highest_point_lat=44.12, highest_point_lng=17.34)
        yield find


@pytest.mark.parametrize("authorization", ["", "Bearer invalid"])
def test_requires_jwt(client, lookup, authorization):
    response = client.get("/api/trails/1/weather", headers={"Authorization": authorization})
    assert response.status_code == 401
    assert response.json["error"]["code"] == "UNAUTHORIZED"
    lookup.assert_not_called()


@pytest.mark.parametrize("trail_id", [0, 42, 2147483648])
def test_missing_trail(client, lookup, http, trail_id):
    lookup.return_value = None
    response = client.get(f"/api/trails/{trail_id}/weather")
    assert response.status_code == 404
    assert response.json["error"]["code"] == "TRAIL_NOT_FOUND"
    http.assert_not_called()


def test_weather_uses_database_coordinates(client, lookup, http):
    response = client.get("/api/trails/7/weather?latitude=0&longitude=0")
    assert response.status_code == 200
    lookup.assert_called_once_with(7)
    params = http.call_args.kwargs["params"]
    assert (params["latitude"], params["longitude"]) == (44.12, 17.34)
    weather = response.json["weather"]
    assert weather["timezone"] == "Europe/Sarajevo"
    assert weather["current"] == {
        "time": "2026-01-31T23:45:00", "temperature_c": -2,
        "wind_kmh": 15, "precipitation_mm": 0, "visibility_m": 750,
    }
    assert [item["day"] for item in weather["days"]] == [
        "2026-02-01", "2026-02-02", "2026-02-03",
    ]
    assert response.cache_control.no_store


@pytest.mark.parametrize("failure", [requests.Timeout(), None])
def test_provider_failure(client, lookup, http, failure):
    http.side_effect = failure
    http.return_value.json.return_value = {}
    response = client.get("/api/trails/7/weather")
    assert response.status_code == 503
    assert response.json == {"error": {
        "code": "SERVICE_UNAVAILABLE", "message": "Servis je privremeno nedostupan.",
    }}


URL = "/api/trails/7/weather"
KEY = "weather:v1:44.12:17.34"
BACKUP = KEY + ":backup"


def test_shared_location_and_ttls(client, lookup, http):
    cache = client.application.extensions["redis"]
    cache.set("auth:sentinel", "untouched")
    first = client.get(URL).json["weather"]
    assert first["stale"] is False
    assert 1799 <= cache.ttl(KEY) <= 1800
    assert 21599 <= cache.ttl(BACKUP) <= 21600
    lookup.return_value = SimpleNamespace(highest_point_lat=44.124, highest_point_lng=17.339)
    assert client.get("/api/trails/8/weather").json["weather"] == first
    http.assert_called_once()
    assert cache.get("auth:sentinel") == "untouched"


def test_backup_only_on_failure_and_no_ttl_extension(client, lookup, http):
    cache = client.application.extensions["redis"]
    first = client.get(URL).json["weather"]
    cache.delete(KEY)
    cache.expire(BACKUP, 60)
    http.side_effect = requests.Timeout()
    assert client.get(URL).json["weather"] == {**first, "stale": True}
    assert http.call_count == 2
    assert not cache.exists(KEY)
    assert 0 < cache.ttl(BACKUP) <= 60
    cache.delete(BACKUP)
    assert client.get(URL).status_code == 503


def test_new_location_cannot_use_old_backup(client, lookup, http):
    assert client.get(URL).status_code == 200
    lookup.return_value.highest_point_lat = -44.125
    http.side_effect = requests.Timeout()
    assert client.get(URL).status_code == 503
    http.side_effect = None
    assert client.get(URL).status_code == 200
    cache = client.application.extensions["redis"]
    assert cache.exists(KEY, "weather:v1:-44.13:17.34") == 2


def test_refresh_replaces_backup(client, lookup, http):
    cache = client.application.extensions["redis"]
    client.get(URL)
    cache.set(KEY, "broken")
    http.return_value.json.return_value["current"]["temperature_2m"] = 10
    fresh = client.get(URL).json["weather"]
    assert fresh["current"]["temperature_c"] == 10
    cache.delete(KEY)
    http.return_value.json.return_value = {}
    assert client.get(URL).json["weather"] == {**fresh, "stale": True}


def test_redis_failure_after_authentication(client, lookup, http):
    cache = client.application.extensions["redis"]
    with patch.object(cache, "get", side_effect=RedisConnectionError()), \
            patch.object(cache, "eval", side_effect=RedisConnectionError()):
        assert client.get(URL).status_code == 503
        http.assert_not_called()


def test_open_circuit_respects_cache_and_skips_provider(client, lookup, http):
    from app.services.weather_breaker import STATE, LEASE

    cache = client.application.extensions["redis"]
    first = client.get(URL).json["weather"]
    lookup.return_value.highest_point_lat = 40
    http.side_effect = requests.Timeout()
    for _ in range(5):
        assert client.get(URL).status_code == 503
    assert cache.hget(STATE, "state") == "OPEN"
    assert 59 <= cache.ttl(LEASE) <= 60
    assert client.get(URL).status_code == 503
    lookup.return_value.highest_point_lat = 44.12
    assert client.get(URL).json["weather"] == first
    cache.delete(KEY)
    assert client.get(URL).json["weather"] == {**first, "stale": True}
    assert http.call_count == 6
    cache.delete(LEASE)
    http.side_effect = None
    assert client.get(URL).json["weather"] == first
    assert cache.hget(STATE, "state") == "CLOSED"
    assert cache.hget(STATE, "failures") == "0"


def test_breaker_redis_errors_preserve_provider_result(client, lookup, http):
    cache = client.application.extensions["redis"]
    first = client.get(URL).json["weather"]
    with patch.object(cache, "eval", side_effect=RedisConnectionError()):
        assert client.get(URL).json["weather"] == first
        cache.delete(KEY)
        assert client.get(URL).json["weather"] == {**first, "stale": True}
        cache.delete(BACKUP)
        assert client.get(URL).status_code == 503
        http.assert_called_once()
    client.get(URL)
    cache.delete(KEY)
    with patch.object(cache, "eval", side_effect=["initial", RedisConnectionError()]):
        http.side_effect = requests.Timeout()
        assert client.get(URL).json["weather"]["stale"] is True
    with patch.object(cache, "eval", side_effect=["initial", RedisConnectionError()]):
        http.side_effect = None
        assert client.get(URL).json["weather"]["stale"] is False


def test_success_interrupts_failure_streak(client, lookup, http, monkeypatch):
    from app.services.weather_breaker import STATE

    monkeypatch.setenv("WEATHER_BREAKER_THRESHOLD", "2")
    cache = client.application.extensions["redis"]
    http.side_effect = requests.Timeout()
    assert client.get(URL).status_code == 503
    http.side_effect = None
    assert client.get(URL).status_code == 200
    cache.delete(KEY)
    http.side_effect = requests.Timeout()
    assert client.get(URL).status_code == 200
    assert cache.hget(STATE, "failures") == "1"
    assert cache.hget(STATE, "state") == "CLOSED"
    assert client.get(URL).status_code == 200
    assert cache.hget(STATE, "state") == "OPEN"
