"""Location-based forecast cache shared by trails, never by user identity."""

import json
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from flask import current_app
from redis.exceptions import RedisError

from app.services.weather_breaker import guarded_forecast
from app.services.weather_service import (
    Conditions, DailyForecast, WeatherError, get_hourly, validate_hours,
)

PRIMARY_TTL = 1800
BACKUP_TTL = 21600


def _coordinate(value):
    rounded = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return str(rounded) if rounded else "0.00"


def _read(redis, key, hourly=False):
    try:
        raw = redis.get(key)
        if raw is None:
            return None
        data = json.loads(raw)
        if hourly:
            return validate_hours(data)
        if not data["timezone"] or len(data["days"]) != 3:
            return None
        current = Conditions(**data["current"])
        datetime.fromisoformat(current.time)
        for item in data["days"]:
            date.fromisoformat(DailyForecast(**item).day)
        return data
    except (RedisError, ValueError, KeyError, TypeError, OverflowError):
        current_app.logger.warning("Weather cache read failed")
        return None


def location_key(trail):
    lat = _coordinate(trail.highest_point_lat)
    lng = _coordinate(trail.highest_point_lng)
    return f"weather:v1:{lat}:{lng}"


def get_cached_hours(trail):
    """Only read the primary entry. A backup is never safe for warnings."""
    redis = current_app.extensions["redis"]
    key = location_key(trail) + ":hourly"
    hours = _read(redis, key, hourly=True)
    if hours is None:
        hours = guarded_forecast(redis, trail, get_hourly)
        data = [(h.timestamp, h.code, h.wind_kmh, h.precipitation_mm) for h in hours]
        redis.set(key, json.dumps(data), ex=PRIMARY_TTL)
    return hours


def get_cached_weather(trail):
    redis = current_app.extensions["redis"]
    key = location_key(trail)
    backup = f"{key}:backup"

    cached = _read(redis, key)
    if cached is not None:
        return {**cached, "stale": False}

    try:
        forecast = guarded_forecast(redis, trail)
    except WeatherError:
        cached = _read(redis, backup)
        if cached is None:
            raise
        return {**cached, "stale": True}

    weather = asdict(forecast)
    weather["current"]["time"] = forecast.current.time.isoformat()
    for day in weather["days"]:
        day["day"] = day["day"].isoformat()

    payload = json.dumps(weather)
    try:
        with redis.pipeline(transaction=True) as pipe:
            pipe.set(key, payload, ex=PRIMARY_TTL)
            pipe.set(backup, payload, ex=BACKUP_TTL)
            pipe.execute()
    except RedisError:
        current_app.logger.warning("Weather cache write failed")
    return {**weather, "stale": False}
