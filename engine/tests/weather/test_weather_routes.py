from secrets import token_urlsafe
from types import SimpleNamespace
from unittest.mock import patch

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
