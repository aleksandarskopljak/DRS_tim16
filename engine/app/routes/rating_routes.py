from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError
from werkzeug.exceptions import RequestEntityTooLarge

from app.middleware.auth import get_current_user, roles_required
from app.models import UserRole
from app.schemas.auth_schema import ValidationError
from app.schemas.rating_schema import validate_rating
from app.services.rating_service import (
    RatingAlreadyExists,
    RatingNotAllowed,
    RatingNotFound,
    RatingTrailNotFound,
    get_rating_summary,
    save_rating,
)
from app.utils.responses import (
    error_response,
    validation_error_response,
)


rating_bp = Blueprint(
    "ratings",
    __name__,
    url_prefix="/api/trails",
)


@rating_bp.get("/<int:trail_id>/ratings")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def get_ratings(trail_id):
    try:
        user = get_current_user()

        result = get_rating_summary(
            trail_id,
            user.id,
        )

    except RatingTrailNotFound:
        return error_response("TRAIL_NOT_FOUND")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Rating retrieval failed (%s)",
            type(exc).__name__,
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(result)
    response.cache_control.no_store = True

    return response, 200


def _save_rating(trail_id, update_existing):
    try:
        request.max_content_length = 4096

        value = validate_rating(
            request.get_json(silent=True)
        )

        user = get_current_user()

        result = save_rating(
            trail_id,
            user.id,
            value,
            update_existing=update_existing,
        )

    except ValidationError as exc:
        return validation_error_response(exc.fields)

    except RatingTrailNotFound:
        return error_response("TRAIL_NOT_FOUND")

    except RatingNotAllowed:
        return error_response("FORBIDDEN")

    except RatingAlreadyExists:
        return error_response("RATING_ALREADY_EXISTS")

    except RatingNotFound:
        return error_response("RATING_NOT_FOUND")

    except RequestEntityTooLarge:
        return error_response("REQUEST_TOO_LARGE")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Rating save failed (%s)",
            type(exc).__name__,
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(result)
    response.cache_control.no_store = True

    return response, 200 if update_existing else 201


@rating_bp.post("/<int:trail_id>/ratings")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def post_rating(trail_id):
    return _save_rating(
        trail_id,
        update_existing=False,
    )


@rating_bp.patch("/<int:trail_id>/ratings/me")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def patch_rating(trail_id):
    return _save_rating(
        trail_id,
        update_existing=True,
    )