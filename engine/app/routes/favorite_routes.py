from functools import wraps

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError
from werkzeug.exceptions import RequestEntityTooLarge

from app.middleware.auth import roles_required, get_current_user
from app.models import UserRole
from app.services.favorite_service import (
    FavoriteService,
    FavoriteTrailNotFound,
    FavoriteNotAllowed,
)
from app.utils.responses import (
    error_response,
    validation_error_response,
)


favorite_bp = Blueprint(
    "favorites",
    __name__,
    url_prefix="/api",
)


def _handle_favorite_errors(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        try:
            return view(*args, **kwargs)

        except FavoriteTrailNotFound:
            return error_response("TRAIL_NOT_FOUND")

        except FavoriteNotAllowed:
            return error_response("FORBIDDEN")

        except RequestEntityTooLarge:
            return error_response("REQUEST_TOO_LARGE")

        except (OperationalError, TimeoutError):
            return error_response("SERVICE_UNAVAILABLE")

        except Exception as exc:
            current_app.logger.error(
                "Favorite operation failed (%s)",
                type(exc).__name__,
            )

            return error_response("INTERNAL_ERROR")

    return wrapped


@favorite_bp.get("/trails/<int:trail_id>/favorite")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
@_handle_favorite_errors
def get_favorite_status(trail_id):
    user = get_current_user()

    result = FavoriteService().get_status(
        user.id,
        trail_id,
    )

    response = jsonify(result)
    response.cache_control.no_store = True

    return response, 200


@favorite_bp.post("/trails/<int:trail_id>/favorite")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
@_handle_favorite_errors
def post_favorite(trail_id):
    request.max_content_length = 4096

    if (
        request.get_data(cache=True)
        and request.get_json(silent=True) != {}
    ):
        return validation_error_response({
            "body": "Zahtjev ne treba sadržavati dodatne podatke.",
        })

    user = get_current_user()

    result, created = FavoriteService().add_favorite(
        user.id,
        trail_id,
    )

    response = jsonify(result)
    response.cache_control.no_store = True

    return response, 201 if created else 200


@favorite_bp.delete("/trails/<int:trail_id>/favorite")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
@_handle_favorite_errors
def remove_favorite(trail_id):
    user = get_current_user()

    FavoriteService().remove_favorite(
        user.id,
        trail_id,
    )

    response = current_app.response_class(status=204)
    response.cache_control.no_store = True

    return response


@favorite_bp.get("/users/me/favorites")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
@_handle_favorite_errors
def get_my_favorites():
    user = get_current_user()

    result = FavoriteService().list_favorites(
        user.id,
    )

    response = jsonify(result)
    response.cache_control.no_store = True

    return response, 200