from werkzeug.exceptions import RequestEntityTooLarge

from app.middleware.auth import auth_required

from app.schemas.image_schema import (
    validate_profile_image,
    MAX_IMAGE_SIZE,
)

from app.services.user_service import (
    save_profile_image,
    get_profile_image,
)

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

@user_bp.post("/me/profile-image")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def upload_profile_image():
    try:
        request.max_content_length = MAX_IMAGE_SIZE + 65536

        if (
            set(request.files.keys()) - {"image"}
            or len(request.files.getlist("image")) > 1
            or request.form
        ):
            raise ValidationError({
                "image": "Dozvoljeno je poslati samo jednu sliku."
            })

        file = request.files.get("image")

        image_data, content_type = validate_profile_image(file)

        user = get_current_user()

        profile = save_profile_image(
            user,
            image_data,
            content_type
        )

    except RequestEntityTooLarge:
        return error_response("PROFILE_IMAGE_TOO_LARGE")

    except ValidationError as exc:
        return validation_error_response(exc.fields)

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Profile image upload failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(
        message="Profilna slika je uspješno sačuvana.",
        user=profile
    )

    response.cache_control.no_store = True

    return response, 200


@user_bp.get("/<int:user_id>/profile-image")
@auth_required()
def download_profile_image(user_id):
    if not 0 < user_id <= 2**31 - 1:
        return error_response("PROFILE_IMAGE_NOT_FOUND")

    try:
        result = get_profile_image(user_id)

        if result is None:
            return error_response("PROFILE_IMAGE_NOT_FOUND")

        image_data, content_type = result

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Profile image download failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = current_app.response_class(
        image_data,
        mimetype=content_type
    )

    response.cache_control.no_store = True
    response.headers["X-Content-Type-Options"] = "nosniff"

    return response, 200