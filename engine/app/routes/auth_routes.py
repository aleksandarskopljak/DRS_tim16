from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt
from sqlalchemy.exc import OperationalError, TimeoutError

from app.middleware.auth import auth_required, get_current_user
from app.schemas.auth_schema import (
    ValidationError, serialize_auth_user, validate_login, validate_registration,
)
from app.services.auth_service import EmailAlreadyExists, InvalidCredentials, login_user, logout_user, register_user
from app.services.login_protection import LoginBlocked, ProtectionUnavailable
from app.services.token_revocation import AccessExpired, RevocationUnavailable
from app.utils.responses import error_response, validation_error_response


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.post("/register")
def register():
    try:
        data = validate_registration(request.get_json(silent=True))
        user = register_user(data)
    except ValidationError as exc:
        return validation_error_response(exc.fields)
    except EmailAlreadyExists:
        return error_response("EMAIL_ALREADY_EXISTS")
    except (OperationalError, TimeoutError):
        current_app.logger.error("Registration database unavailable")
        return error_response("SERVICE_UNAVAILABLE")
    except Exception as exc:
        # Exception messages can contain SQL parameters or request data.
        current_app.logger.error("Registration failed (%s)", type(exc).__name__)
        return error_response("INTERNAL_ERROR")

    return jsonify(message="Registracija je uspješna.", user=user), 201


@auth_bp.post("/login")
def login():
    try:
        data = validate_login(request.get_json(silent=True))
        token, user = login_user(data)
    except ValidationError as exc:
        return validation_error_response(exc.fields)
    except LoginBlocked as exc:
        response, status = error_response("LOGIN_TEMPORARILY_BLOCKED")
        response.headers["Retry-After"] = str(exc.retry_after)
        return response, status
    except InvalidCredentials:
        return error_response("INVALID_CREDENTIALS")
    except (ProtectionUnavailable, OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")
    except Exception as exc:
        current_app.logger.error("Login failed (%s)", type(exc).__name__)
        return error_response("INTERNAL_ERROR")

    response = jsonify(access_token=token, token_type=current_app.config["JWT_HEADER_TYPE"], user=user)
    response.cache_control.no_store = True
    return response


@auth_bp.get("/me")
@auth_required()
def me():
    try:
        response = jsonify(user=serialize_auth_user(get_current_user()))
    except Exception as exc:
        current_app.logger.error("User serialization failed (%s)", type(exc).__name__)
        return error_response("INTERNAL_ERROR")
    response.cache_control.no_store = True
    return response


@auth_bp.post("/logout")
@auth_required()
def logout():
    try:
        if not logout_user(get_jwt()):
            return error_response("TOKEN_REVOKED")
    except AccessExpired:
        return error_response("TOKEN_EXPIRED")
    except RevocationUnavailable:
        return error_response("SERVICE_UNAVAILABLE")
    except Exception as exc:
        current_app.logger.error("Logout failed (%s)", type(exc).__name__)
        return error_response("INTERNAL_ERROR")
    response = jsonify(message="Odjava je uspješna.")
    response.cache_control.no_store = True
    return response
