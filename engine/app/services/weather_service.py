"""Forecast at the trail's highest point. All timestamps use local trail time."""

import math
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from os import getenv

import requests

_URL = "https://api.open-meteo.com/v1/forecast"
_DAILY = ("temperature_2m_min", "temperature_2m_max",
          "wind_speed_10m_max", "precipitation_sum")


class WeatherError(Exception):
    """Base exception for forecast provider failures."""


class WeatherUnavailable(WeatherError):
    """Network or HTTP failure."""


class InvalidForecast(WeatherError):
    """The provider returned unusable data."""


@dataclass(frozen=True)
class Conditions:
    time: datetime
    temperature_c: float
    wind_kmh: float
    precipitation_mm: float
    visibility_m: float


@dataclass(frozen=True)
class DailyForecast:
    day: date
    low_c: float
    high_c: float
    max_wind_kmh: float
    precipitation_mm: float


@dataclass(frozen=True)
class Forecast:
    timezone: str
    current: Conditions
    days: tuple[DailyForecast, ...]


def _number(value, minimum=-math.inf, maximum=math.inf):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("Expected a number")
    value = float(value)
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError("Number out of range")
    return value


def _parse(data):
    zone = data["timezone"]
    if not isinstance(zone, str) or not zone.strip():
        raise ValueError("Missing timezone")
    now = data["current"]
    if "T" not in now["time"]:
        raise ValueError("Missing current time")
    current = Conditions(
        datetime.fromisoformat(now["time"]),
        _number(now["temperature_2m"]),
        _number(now["wind_speed_10m"], 0),
        _number(now["precipitation"], 0),
        _number(now["visibility"], 0),
    )
    daily = data["daily"]
    for field in ("time", *_DAILY):
        if not isinstance(daily[field], list) or len(daily[field]) != 4:
            raise ValueError("Expected today and three following days")

    days = []
    for index, raw_day in enumerate(daily["time"]):
        day = date.fromisoformat(raw_day)
        if day != current.time.date() + timedelta(days=index):
            raise ValueError("Unexpected forecast date")
        if index == 0:
            continue
        low = _number(daily["temperature_2m_min"][index])
        days.append(DailyForecast(
            day, low, _number(daily["temperature_2m_max"][index], low),
            _number(daily["wind_speed_10m_max"][index], 0),
            _number(daily["precipitation_sum"][index], 0),
        ))
    return Forecast(zone, current, tuple(days))


def get_forecast(trail, *, timeout=None) -> Forecast:
    """Use full precision for HTTP. Only future cache keys round coordinates."""
    if timeout is None:
        timeout = float(getenv("OPEN_METEO_TIMEOUT_SECONDS", "5"))
    timeout = _number(timeout)
    if timeout <= 0:
        raise ValueError("Timeout must be positive")

    params = {
        "latitude": _number(trail.highest_point_lat, -90, 90),
        "longitude": _number(trail.highest_point_lng, -180, 180),
        "current": "temperature_2m,wind_speed_10m,precipitation,visibility",
        "daily": ",".join(_DAILY),
        "timezone": "auto",
        "forecast_days": 4,  # Open-Meteo includes today.
        "temperature_unit": "celsius",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }
    try:
        response = requests.get(_URL, params=params, timeout=timeout)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise WeatherUnavailable("Open-Meteo request failed") from exc

    try:
        return _parse(response.json())
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise InvalidForecast("Invalid Open-Meteo forecast") from exc
