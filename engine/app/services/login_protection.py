from hashlib import sha256

from flask import current_app
from redis.exceptions import RedisError


class LoginBlocked(Exception):
    def __init__(self, retry_after: int):
        self.retry_after = retry_after
        super().__init__("Login temporarily blocked")


class ProtectionUnavailable(Exception):
    pass


def login_key(email: str) -> str:
    digest = sha256(email.strip().lower().encode("utf-8")).hexdigest()
    return f"auth:login:{digest}"


# One key transitions from a fixed-window counter to a fresh lockout TTL.
# Return 0 for an allowed operation, remaining seconds for a lock, -1 for invalid state.
_DECIDE = """
local key = KEYS[1]
local action = ARGV[1]
local state = redis.call('GET', key)
if state then
    local ttl = redis.call('PTTL', key)
    if ttl < 0 then return -1 end
    if state == 'locked' then
        return math.max(1, math.ceil(ttl / 1000))
    end
    if not string.match(state, '^[1-9][0-9]*$') then return -1 end
end

if action == 'check' then return 0 end
if action == 'success' then
    redis.call('DEL', key)
    return 0
end
if action ~= 'failure' then return -1 end

local attempts = tonumber(state or '0') + 1
if attempts >= tonumber(ARGV[2]) then
    redis.call('SET', key, 'locked', 'EX', ARGV[3])
    return tonumber(ARGV[3])
end
if state then
    redis.call('INCR', key)
else
    redis.call('SET', key, 1, 'EX', ARGV[4])
end
return 0
"""


def _decide(email: str, action: str) -> None:
    config = current_app.config
    try:
        remaining = current_app.extensions["redis"].eval(
            _DECIDE, 1, login_key(email), action,
            config["AUTH_MAX_FAILED_ATTEMPTS"],
            config["AUTH_LOCKOUT_SECONDS"],
            config["AUTH_FAILED_ATTEMPTS_WINDOW_SECONDS"],
        )
    except RedisError:
        raise ProtectionUnavailable from None
    if type(remaining) is not int or remaining < 0:
        raise ProtectionUnavailable
    if remaining:
        raise LoginBlocked(remaining)


def check_lockout(email: str) -> None:
    _decide(email, "check")


def finish_attempt(email: str, *, successful: bool) -> None:
    _decide(email, "success" if successful else "failure")
