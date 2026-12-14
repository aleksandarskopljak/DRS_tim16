from datetime import timedelta
from math import ceil
from time import time
from uuid import UUID

from flask import current_app
from redis.exceptions import RedisError


class RevocationUnavailable(Exception):
    pass


class InvalidAccessClaims(Exception):
    pass


class AccessExpired(Exception):
    pass


def _record(claims):
    jti, exp = claims.get("jti"), claims.get("exp")
    if claims.get("type") != "access" or type(exp) is not int or not 0 < exp < 2**53:
        raise InvalidAccessClaims
    if not isinstance(jti, str) or len(jti) != 36:
        raise InvalidAccessClaims
    try:
        identifier = UUID(jti)
    except ValueError:
        raise InvalidAccessClaims from None
    if identifier.version != 4 or str(identifier) != jti:
        raise InvalidAccessClaims
    leeway = current_app.config["JWT_DECODE_LEEWAY"]
    if isinstance(leeway, timedelta):
        leeway = leeway.total_seconds()
    return f"auth:revoked:{jti}", exp + leeway


def is_revoked(claims):
    key, _ = _record(claims)
    try:
        result = current_app.extensions["redis"].exists(key)
    except RedisError:
        raise RevocationUnavailable from None
    if result not in (0, 1):
        raise RevocationUnavailable
    return bool(result)


def revoke(claims):
    key, deadline = _record(claims)
    if time() >= deadline:
        raise AccessExpired
    try:
        # NX selects a single winner among requests that passed the earlier check.
        result = current_app.extensions["redis"].set(key, "1", nx=True, exat=ceil(deadline))
    except RedisError:
        raise RevocationUnavailable from None
    if result is None:  # Redis nil for an existing key.
        return False
    if result is not True:
        raise RevocationUnavailable
    return True
