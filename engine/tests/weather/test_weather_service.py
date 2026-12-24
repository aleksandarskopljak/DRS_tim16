from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

import pytest
import requests

from app.services.weather_service import (
    Conditions, DailyForecast, InvalidForecast, WeatherUnavailable, get_forecast,
)


@pytest.fixture
def trail():
    return SimpleNamespace(highest_point_lat=Decimal("43.123456"),
                           highest_point_lng=Decimal("18.987654"))


def test_forecast(trail, http, monkeypatch):
    monkeypatch.setenv("OPEN_METEO_TIMEOUT_SECONDS", "2.5")
    result = get_forecast(trail)
    http.assert_called_once()
    assert http.call_args.args == ("https://api.open-meteo.com/v1/forecast",)
    assert http.call_args.kwargs["timeout"] == 2.5
    params = http.call_args.kwargs["params"]
    assert (params["latitude"], params["longitude"]) == (43.123456, 18.987654)
    assert params["forecast_days"] == 4
    assert params["timezone"] == "auto"
    assert result.timezone == "Europe/Sarajevo"
    assert result.current == Conditions(datetime(2026, 1, 31, 23, 45), -2, 15, 0, 750)
    assert result.days == (
        DailyForecast(date(2026, 2, 1), -4, 2, 25, 1.5),
        DailyForecast(date(2026, 2, 2), -3, 3, 20, 2),
        DailyForecast(date(2026, 2, 3), -2, 4, 15, 3),
    )


@pytest.mark.parametrize("error", [requests.Timeout, requests.ConnectionError])
def test_network_failure(trail, http, error):
    http.side_effect = error()
    with pytest.raises(WeatherUnavailable):
        get_forecast(trail, timeout=1)
    assert http.call_args.kwargs["timeout"] == 1


def test_http_error(trail, http):
    http.return_value.raise_for_status.side_effect = requests.HTTPError("503")
    with pytest.raises(WeatherUnavailable):
        get_forecast(trail)
    http.return_value.json.assert_not_called()


def test_invalid_json(trail, http):
    http.return_value.json.side_effect = ValueError()
    with pytest.raises(InvalidForecast):
        get_forecast(trail)


@pytest.mark.parametrize("section,field,value", [
    ("current", "temperature_2m", float("nan")),
    ("current", "visibility", -1),
    ("current", "wind_speed_10m", True),
    ("current", "precipitation", None),
    ("current", "time", "2026-01-31"),
    ("daily", "time", ["2026-01-31"] * 4),
    ("daily", "temperature_2m_max", [0, -10, 2, 3]),
    ("daily", "precipitation_sum", [1, 2]),
])
def test_invalid_payload(trail, http, section, field, value):
    http.return_value.json.return_value[section][field] = value
    with pytest.raises(InvalidForecast):
        get_forecast(trail)


@pytest.mark.parametrize("timeout", [0, -1, float("inf")])
def test_invalid_timeout(trail, http, timeout):
    with pytest.raises(ValueError):
        get_forecast(trail, timeout=timeout)
    http.assert_not_called()


def test_invalid_coordinates(trail, http):
    trail.highest_point_lat = 91
    with pytest.raises(ValueError):
        get_forecast(trail)
    http.assert_not_called()
