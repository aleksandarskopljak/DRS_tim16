"""Periodic storm checks. No subscription data is stored by this process."""

import logging
import math
import os
import signal
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from threading import Event
from typing import Iterable, Protocol

from flask import current_app
from sqlalchemy import select

from app import create_app
from app.extensions import db
from app.models import Trail
from app.services.weather_cache import get_cached_hours, location_key
from app.services.weather_service import WeatherError

log = logging.getLogger(__name__)
INTERVAL = 1800


@dataclass(frozen=True)
class Thresholds:
    wind_kmh: float
    rain_mm: float

    @classmethod
    def from_env(cls):
        wind = float(os.getenv("WEATHER_WIND_KMH", "60"))
        rain = float(os.getenv("WEATHER_RAIN_MM_H", "10"))
        if not all(math.isfinite(n) and n > 0 for n in (wind, rain)):
            raise ValueError("Weather thresholds must be finite and positive")
        return cls(wind, rain)


@dataclass(frozen=True)
class WarningEvent:
    trail_id: int
    hazard: str
    first_hour: int
    last_hour: int


class NotificationResult(Enum):
    PREVIEW = "preview"
    COMMITTED = "committed"


class Tracking(Protocol):
    def followed_trail_ids(self) -> Iterable[int]: ...
    def notify_followers(self, event: WarningEvent) -> NotificationResult: ...


class PreviewTracking:
    """Test adapter until the tracking module provides private delivery."""

    def __init__(self, trail_ids: Iterable[int] = ()):
        # Only tests inject IDs. No environment or database fallback.
        self._ids = tuple(sorted(set(trail_ids)))

    def followed_trail_ids(self):
        return self._ids

    def notify_followers(self, event):
        log.info("Preview only: trail=%s hazard=%s first=%s last=%s",
                 event.trail_id, event.hazard,
                 datetime.fromtimestamp(event.first_hour, timezone.utc),
                 datetime.fromtimestamp(event.last_hour, timezone.utc))
        return NotificationResult.PREVIEW


def detect(trail_id, hours, limits, now):
    window = [hour for hour in hours if now < hour.timestamp <= now + 86400]
    if len(window) != 24:
        return
    rules = {
        "thunderstorm": lambda h: h.code in (95, 96, 99),
        "wind": lambda h: h.wind_kmh >= limits.wind_kmh,
        "precipitation": lambda h: h.precipitation_mm >= limits.rain_mm,
    }
    for hazard, matches in rules.items():
        start = None
        for hour in window:
            if matches(hour):
                if start is None:
                    start = hour.timestamp
                end = hour.timestamp
            elif start is not None:
                yield WarningEvent(trail_id, hazard, start, end)
                start = None
        if start is not None:
            yield WarningEvent(trail_id, hazard, start, end)


def check_trail(trail, tracking, limits):
    redis = current_app.extensions["redis"]
    prefix = f"{location_key(trail)}:alerts:{trail.id}"
    # Serialize checks across replicas. The lock expires if a process dies.
    lock = redis.lock(prefix + ":lock", timeout=120, blocking=False)
    if not lock.acquire():
        return
    try:
        hours = get_cached_hours(trail)
        for event in detect(trail.id, hours, limits, time.time()):
            # Remember overlapping hours even if the forecast shifts or extends.
            keys = [f"{prefix}:{event.hazard}:{hour}"
                    for hour in range(event.first_hour, event.last_hour + 1, 3600)]
            if not lock.owned():
                return
            if not redis.exists(*keys):
                result = tracking.notify_followers(event)
                if result is not NotificationResult.COMMITTED:
                    continue
            # An expired owner cannot mark a successor's episode.
            with redis.pipeline(transaction=True) as pipe:
                pipe.watch(lock.name)
                if not lock.owned():
                    return
                pipe.multi()
                for key in keys:
                    pipe.set(key, "1", ex=90000, nx=True)
                pipe.execute()
    finally:
        if lock.owned():
            lock.release()


def load_trail(trail_id):
    # Materialize the coordinates and release the DB connection before HTTP.
    with db.engine.connect() as conn:
        return conn.execute(select(
            Trail.id, Trail.highest_point_lat, Trail.highest_point_lng
        ).where(Trail.id == trail_id)).one_or_none()


def run_once(tracking, limits, stop):
    for trail_id in tracking.followed_trail_ids():
        if stop.is_set():
            break
        try:
            trail = load_trail(trail_id)
            if trail is not None:
                check_trail(trail, tracking, limits)
        except WeatherError:
            log.warning("No fresh forecast for trail %s", trail_id)
        except Exception:
            log.exception("Weather check failed for trail %s", trail_id)


def main():
    logging.basicConfig(level=logging.INFO)
    app = create_app()
    limits = Thresholds.from_env()
    tracking = PreviewTracking()
    stop = Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    log.info("Weather worker idle until a tracking adapter is connected")
    while not stop.is_set():
        started = time.monotonic()
        try:
            with app.app_context():
                run_once(tracking, limits, stop)
        except Exception:
            log.exception("Weather cycle failed")
        stop.wait(max(1, INTERVAL - (time.monotonic() - started)))


if __name__ == "__main__":
    main()
