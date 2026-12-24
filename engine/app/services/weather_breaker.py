"""One Open-Meteo circuit shared by every location and application process."""

from os import getenv
from uuid import uuid4

from flask import current_app
from redis.exceptions import RedisError

from app.services.weather_service import WeatherError, WeatherUnavailable, get_forecast

STATE = "weather:{open-meteo}:breaker"
LEASE = "weather:{open-meteo}:lease"

# Keep the state marker after expiry so callers must compete for a probe.
# A CLOSED generation fences off requests started before a recovery.
_ADMIT = """
local state = redis.call('HGET', KEYS[1], 'state') or 'CLOSED'
if state == 'CLOSED' then
    return redis.call('HGET', KEYS[1], 'generation') or 'initial'
end
if redis.call('SET', KEYS[2], ARGV[1], 'NX', 'EX', ARGV[2]) then
    redis.call('HSET', KEYS[1], 'state', 'HALF_OPEN')
    return ARGV[1]
end
return false
"""

_FINISH = """
local state = redis.call('HGET', KEYS[1], 'state') or 'CLOSED'
if state == 'HALF_OPEN' then
    if redis.call('GET', KEYS[2]) ~= ARGV[1] then return 0 end
    if ARGV[2] == 'success' then
        redis.call('DEL', KEYS[2])
        redis.call('HSET', KEYS[1], 'state', 'CLOSED', 'generation', ARGV[1], 'failures', 0)
        return 1
    end
elseif state == 'CLOSED' then
    local generation = redis.call('HGET', KEYS[1], 'generation') or 'initial'
    if generation ~= ARGV[1] then return 0 end
    if ARGV[2] == 'success' then
        redis.call('HSET', KEYS[1], 'state', 'CLOSED', 'failures', 0)
        return 1
    end
    redis.call('HSET', KEYS[1], 'state', 'CLOSED')
    if redis.call('HINCRBY', KEYS[1], 'failures', 1) < tonumber(ARGV[3]) then
        return 1
    end
else
    return 0
end
redis.call('SET', KEYS[2], 'blocked', 'EX', ARGV[4])
redis.call('HSET', KEYS[1], 'state', 'OPEN')
return 1
"""


def _setting(name, default):
    value = int(getenv(name, default))
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def guarded_forecast(redis, trail, fetch=get_forecast):
    threshold = _setting("WEATHER_BREAKER_THRESHOLD", 5)
    cooldown = _setting("WEATHER_BREAKER_OPEN_SECONDS", 60)
    lease = _setting("WEATHER_BREAKER_PROBE_SECONDS", 30)
    try:
        ticket = redis.eval(_ADMIT, 2, STATE, LEASE, uuid4().hex, lease)
    except RedisError as exc:
        current_app.logger.warning("Weather breaker unavailable")
        raise WeatherUnavailable("Cannot verify Open-Meteo circuit") from exc
    if ticket is None:
        raise WeatherUnavailable("Open-Meteo circuit is open")

    def finish(outcome):
        try:
            redis.eval(_FINISH, 2, STATE, LEASE, ticket, outcome, threshold, cooldown)
        except RedisError:
            current_app.logger.warning("Weather breaker update failed")

    try:
        forecast = fetch(trail)
    except WeatherError:
        finish("failure")
        raise
    finish("success")
    return forecast
