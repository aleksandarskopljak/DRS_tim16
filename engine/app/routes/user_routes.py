from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError

from app.middleware.auth import roles_required, get_current_user
from app.models import UserRole

from app.schemas.auth_schema import (
    ValidationError,
    validate_profile_update,
)

from app.services.auth_service import EmailAlreadyExists

from app.services.user_service import (
    get_user_profile,
    update_user_profile,
)

from app.utils.responses import (
    error_response,
    validation_error_response,
)


user_bp = Blueprint(
    "users",
    __name__,
    url_prefix="/api/users"
)


@user_bp.get("/me")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def get_me():
    try:
        user = get_current_user()
        profile = get_user_profile(user)

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Profile retrieval failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(user=profile)
    response.cache_control.no_store = True

    return response, 200


@user_bp.patch("/me")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def update_me():
    try:
        data = validate_profile_update(
            request.get_json(silent=True)
        )

        user = get_current_user()

        profile = update_user_profile(user, data)

    except ValidationError as exc:
        return validation_error_response(exc.fields)

    except EmailAlreadyExists:
        return error_response("EMAIL_ALREADY_EXISTS")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Profile update failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(
        message="Profil je uspješno ažuriran.",
        user=profile
    )

    response.cache_control.no_store = True

    return response, 200