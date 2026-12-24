from concurrent.futures import ThreadPoolExecutor
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
import requests
from fakeredis import FakeRedis
from flask import Flask
from redis.exceptions import ConnectionError

from app.services.weather_breaker import LEASE, STATE
from app.services.weather_cache import location_key
from app.services.weather_service import Hour, InvalidForecast, WeatherUnavailable
from app.workers import weather_worker as worker

START = 1800000000
LIMITS = worker.Thresholds(60, 10)


@pytest.fixture
def setup(http):
    app = Flask(__name__)
    redis = app.extensions["redis"] = FakeRedis(decode_responses=True)
    trail = SimpleNamespace(id=7, highest_point_lat=44.123, highest_point_lng=18.45)
    data = {
        "time": [START + i * 3600 for i in range(26)],
        "weather_code": [0] * 26,
        "wind_speed_10m": [0] * 26,
        "precipitation": [0] * 26,
    }
    data["weather_code"][1:3] = [95, 96]
    http.return_value.json.return_value = {"hourly": data}
    tracking = Mock()
    tracking.notify_followers.return_value = worker.NotificationResult.COMMITTED
    with app.app_context(), patch.object(worker, "time", wraps=worker.time) as clock:
        clock.time.return_value = START + 60
        yield SimpleNamespace(app=app, redis=redis, trail=trail, data=data,
                              tracking=tracking, clock=clock, http=http)


def check(s):
    worker.check_trail(s.trail, s.tracking, LIMITS)


def test_window_and_inclusive_limits():
    hours = [Hour(START + i * 3600, 0, 59, 9) for i in range(26)]
    hours[0] = Hour(START, 95, 90, 30)
    hours[25] = Hour(START + 90000, 95, 90, 30)
    assert not list(worker.detect(7, hours, LIMITS, START))
    hours[24] = Hour(START + 86400, 99, 60, 10)
    events = list(worker.detect(7, hours, LIMITS, START))
    assert {e.hazard for e in events} == {"thunderstorm", "wind", "precipitation"}
    assert all(e.first_hour == START + 86400 for e in events)
    assert not list(worker.detect(7, hours, LIMITS, START + 7200))


def test_settings(monkeypatch):
    monkeypatch.setenv("WEATHER_RAIN_MM_H", "4.5")
    monkeypatch.setenv("WEATHER_WIND_KMH", "80")
    assert worker.Thresholds.from_env() == worker.Thresholds(80, 4.5)
    monkeypatch.setenv("WEATHER_WIND_KMH", "nan")
    with pytest.raises(ValueError):
        worker.Thresholds.from_env()


def test_shared_hourly_cache_and_separate_trail_alerts(setup):
    s = setup
    check(s)
    check(s)
    s.trail.id = 8
    check(s)
    s.http.assert_called_once()
    params = s.http.call_args.kwargs["params"]
    assert params["latitude"] == 44.123 and params["forecast_hours"] == 26
    assert params["timezone"] == "GMT"
    assert 1799 <= s.redis.ttl(location_key(s.trail) + ":hourly") <= 1800
    assert [call.args[0].trail_id for call in s.tracking.notify_followers.call_args_list] == [7, 8]


def test_extended_storm_and_distinct_second_event(setup):
    s = setup
    check(s)
    s.clock.time.return_value = START + 3610
    s.redis.delete(location_key(s.trail) + ":hourly")
    s.data["weather_code"][3] = 99
    s.data["weather_code"][6] = 95
    check(s)
    assert s.tracking.notify_followers.call_count == 2
    assert s.tracking.notify_followers.call_args.args[0].first_hour == START + 21600


def test_open_breaker_skips_backup(setup):
    s = setup
    s.redis.hset(STATE, "state", "OPEN")
    s.redis.set(LEASE, "blocked", ex=60)
    s.redis.set(location_key(s.trail) + ":hourly:backup", "old")
    with pytest.raises(WeatherUnavailable):
        check(s)
    s.http.assert_not_called()
    s.tracking.notify_followers.assert_not_called()


def test_timeout_and_bad_hourly_count_for_breaker(setup):
    s = setup
    s.http.side_effect = requests.Timeout()
    with pytest.raises(WeatherUnavailable):
        check(s)
    s.http.side_effect = None
    s.data["time"][2] = START
    with pytest.raises(InvalidForecast):
        check(s)
    assert s.redis.hget(STATE, "failures") == "2"
    s.tracking.notify_followers.assert_not_called()


def test_delivery_failure_releases_lock_and_retries(setup):
    s = setup
    s.tracking.notify_followers.side_effect = [RuntimeError(), worker.NotificationResult.COMMITTED]
    with pytest.raises(RuntimeError):
        check(s)
    check(s)
    check(s)
    assert s.tracking.notify_followers.call_count == 2


def test_failure_does_not_stop_cycle(setup):
    s = setup
    s.tracking.followed_trail_ids.return_value = [1, 2, 7]
    with patch.object(worker, "load_trail", side_effect=[ConnectionError(), None, s.trail]):
        worker.run_once(s.tracking, LIMITS, Event())
    s.tracking.notify_followers.assert_called_once()


def test_concurrent_checks(setup, server):
    s = setup
    s.app.extensions["redis"] = server[0]
    entered, release = Event(), Event()

    def deliver(event):
        entered.set()
        assert release.wait(5)
        return worker.NotificationResult.COMMITTED

    def run():
        with s.app.app_context():
            check(s)

    s.tracking.notify_followers.side_effect = deliver
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(run)
        assert entered.wait(5)
        prefix = location_key(s.trail) + ":alerts:7"
        assert 115 <= server[0].ttl(prefix + ":lock") <= 120
        try:
            pool.submit(run).result(timeout=3)
        finally:
            release.set()
        first.result()
    assert not server[0].exists(prefix + ":lock")
    marker = f"{prefix}:thunderstorm:{START + 3600}"
    assert 89995 <= server[0].ttl(marker) <= 90000
    check(s)
    s.tracking.notify_followers.assert_called_once()


def test_redis_outage_skips_http(setup):
    with patch.object(setup.redis, "set", side_effect=ConnectionError()):
        with pytest.raises(ConnectionError):
            check(setup)
    setup.http.assert_not_called()


def test_default_worker_ignores_environment_ids(setup, monkeypatch):
    monkeypatch.setenv("WEATHER_TEST_TRAIL_IDS", "7,3")
    with patch.object(worker, "load_trail") as load:
        worker.run_once(worker.PreviewTracking(), LIMITS, Event())
        load.assert_not_called()
    setup.http.assert_not_called()


def test_preview_does_not_suppress_real_notification(setup, caplog):
    s = setup
    preview = worker.PreviewTracking([7, 7])
    assert preview.followed_trail_ids() == (7,)
    with caplog.at_level("INFO"):
        worker.check_trail(s.trail, preview, LIMITS)
    assert "Preview only" in caplog.text
    assert not list(s.redis.scan_iter("*:alerts:*"))
    check(s)
    s.tracking.notify_followers.assert_called_once()


def test_unconfirmed_notification_is_retried(setup):
    setup.tracking.notify_followers.return_value = None
    check(setup)
    check(setup)
    assert setup.tracking.notify_followers.call_count == 2
    assert not list(setup.redis.scan_iter("*:alerts:*"))


def test_expired_owner_cannot_mark_or_release_replacement(setup):
    key = location_key(setup.trail) + ":alerts:7:lock"

    def replace_lock(event):
        setup.redis.set(key, "replacement", ex=120)
        return worker.NotificationResult.COMMITTED

    setup.tracking.notify_followers.side_effect = replace_lock
    check(setup)
    assert setup.redis.get(key) == "replacement"
    assert not list(setup.redis.scan_iter("*:alerts:*:thunderstorm:*"))


def test_stale_hourly_response_is_skipped(setup):
    setup.clock.time.return_value = START + 7200
    check(setup)
    setup.tracking.notify_followers.assert_not_called()


def test_primary_hourly_cache_survives_shared_open_breaker(setup, server):
    redis = setup.app.extensions["redis"] = server[0]
    check(setup)
    key = location_key(setup.trail) + ":hourly"
    assert 1795 <= redis.ttl(key) <= 1800
    redis.hset(STATE, "state", "OPEN")
    redis.set(LEASE, "blocked", ex=60)
    setup.trail.id = 8
    check(setup)
    assert setup.tracking.notify_followers.call_count == 2
    redis.delete(key)
    with pytest.raises(WeatherUnavailable):
        check(setup)
    setup.http.assert_called_once()
