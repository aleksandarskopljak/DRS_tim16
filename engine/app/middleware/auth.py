import re
from functools import wraps

from flask import current_app
from flask_jwt_extended import get_current_user, verify_jwt_in_request
from flask_jwt_extended.exceptions import JWTExtendedException
from jwt.exceptions import InvalidTokenError
from sqlalchemy.exc import OperationalError, TimeoutError

from app.extensions import jwt
from app.models import UserRole
from app.repositories.user_repository import UserRepository
from app.services.token_revocation import InvalidAccessClaims, RevocationUnavailable, is_revoked
from app.utils.responses import error_response


def register_jwt_callbacks():
    @jwt.unauthorized_loader
    @jwt.invalid_token_loader
    def unauthorized(reason):
        return error_response("UNAUTHORIZED")

    @jwt.expired_token_loader
    def expired(header, claims):
        return error_response("TOKEN_EXPIRED")

    @jwt.token_in_blocklist_loader
    def blocked(header, claims):
        return is_revoked(claims)

    @jwt.revoked_token_loader
    def revoked(header, claims):
        return error_response("TOKEN_REVOKED")

    @jwt.user_lookup_error_loader
    def missing_user(header, claims):
        return error_response("UNAUTHORIZED")

    @jwt.user_lookup_loader
    def lookup_user(header, claims):
        identity = claims.get("sub")
        if not isinstance(identity, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", identity):
            return None
        # users.id is a PostgreSQL INTEGER. Reject out-of-range IDs before querying.
        if int(identity) > 2**31 - 1:
            return None
        return UserRepository().get_by_id(int(identity))


def auth_required():
    def decorate(view):
        @wraps(view)
        def protected(*args, **kwargs):
            try:
                verify_jwt_in_request()
            except (JWTExtendedException, InvalidTokenError):
                raise  # Flask-JWT-Extended dispatches to the callbacks above.
            except InvalidAccessClaims:
                return error_response("UNAUTHORIZED")
            except (RevocationUnavailable, OperationalError, TimeoutError):
                return error_response("SERVICE_UNAVAILABLE")
            except Exception as exc:
                current_app.logger.error("Authentication failed (%s)", type(exc).__name__)
                return error_response("INTERNAL_ERROR")
            return current_app.ensure_sync(view)(*args, **kwargs)

        return protected

    return decorate


def roles_required(*roles: UserRole):
    if not roles or not all(isinstance(role, UserRole) for role in roles):
        raise ValueError("Specify at least one UserRole")

    def decorate(view):
        @auth_required()
        @wraps(view)
        def authorized(*args, **kwargs):
            if get_current_user().role not in roles:
                return error_response("FORBIDDEN")
            return current_app.ensure_sync(view)(*args, **kwargs)

        return authorized

    return decorate
