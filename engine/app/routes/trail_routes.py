from dataclasses import asdict

from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError
from werkzeug.exceptions import RequestEntityTooLarge

from app.middleware.auth import auth_required, get_current_user, roles_required
from app.models import UserRole
from app.schemas.auth_schema import ValidationError
from app.schemas.image_schema import MAX_IMAGE_SIZE, validate_trail_image
from app.schemas.trail_schema import validate_trail_create, validate_trail_update
from app.services.trail_service import (
    TrailNotFound,
    TrailNotOwner,
    create_trail,
    delete_trail,
    get_trail,
    require_trail,
    get_trail_image,
    list_my_trails,
    list_trails,
    save_trail_image,
    update_trail,
)
from app.services.weather_service import WeatherError, get_forecast
from app.utils.responses import error_response, validation_error_response


MAX_JSON_SIZE = 65536

trail_bp = Blueprint(
    "trails",
    __name__,
    url_prefix="/api/trails"
)


def _valid_id(trail_id: int) -> bool:
    # trails.id is a PostgreSQL INTEGER.
    return 0 < trail_id <= 2**31 - 1


def _no_store(response, status):
    response.cache_control.no_store = True
    return response, status


def _failure(exc: Exception, action: str):
    if isinstance(exc, ValidationError):
        return validation_error_response(exc.fields)
    if isinstance(exc, TrailNotFound):
        return error_response("TRAIL_NOT_FOUND")
    if isinstance(exc, TrailNotOwner):
        return error_response("FORBIDDEN")
    if isinstance(exc, (OperationalError, TimeoutError)):
        return error_response("SERVICE_UNAVAILABLE")

    current_app.logger.error(
        "Trail %s failed (%s)",
        action,
        type(exc).__name__
    )

    return error_response("INTERNAL_ERROR")


def _json_body():
    request.max_content_length = MAX_JSON_SIZE
    return request.get_json(silent=True)


@trail_bp.get("")
@auth_required()
def get_trails():
    try:
        trails = list_trails()
    except Exception as exc:
        return _failure(exc, "listing")

    return _no_store(jsonify(trails=trails), 200)


@trail_bp.get("/me")
@roles_required(UserRole.AUTHOR)
def get_my_trails():
    try:
        trails = list_my_trails(get_current_user())
    except Exception as exc:
        return _failure(exc, "author listing")

    return _no_store(jsonify(trails=trails), 200)


@trail_bp.get("/<int:trail_id>")
@auth_required()
def get_trail_details(trail_id):
    if not _valid_id(trail_id):
        return error_response("TRAIL_NOT_FOUND")

    try:
        trail = get_trail(trail_id)
    except Exception as exc:
        return _failure(exc, "retrieval")

    return _no_store(jsonify(trail=trail), 200)


@trail_bp.get("/<int:trail_id>/weather")
@auth_required()
def get_trail_weather(trail_id):
    if not _valid_id(trail_id):
        return error_response("TRAIL_NOT_FOUND")

    try:
        forecast = get_forecast(require_trail(trail_id))
    except WeatherError:
        return error_response("SERVICE_UNAVAILABLE")
    except Exception as exc:
        return _failure(exc, "weather")

    weather = asdict(forecast)
    weather["current"]["time"] = forecast.current.time.isoformat()
    for day in weather["days"]:
        day["day"] = day["day"].isoformat()
    return _no_store(jsonify(weather=weather), 200)


@trail_bp.post("")
@roles_required(UserRole.AUTHOR)
def post_trail():
    try:
        data = validate_trail_create(_json_body())
        trail = create_trail(get_current_user(), data)
    except RequestEntityTooLarge:
        return error_response("REQUEST_TOO_LARGE")
    except Exception as exc:
        return _failure(exc, "creation")

    return _no_store(
        jsonify(message="Staza je uspješno kreirana.", trail=trail),
        201
    )


@trail_bp.patch("/<int:trail_id>")
@roles_required(UserRole.AUTHOR)
def patch_trail(trail_id):
    if not _valid_id(trail_id):
        return error_response("TRAIL_NOT_FOUND")

    try:
        data = validate_trail_update(_json_body())
        trail = update_trail(trail_id, get_current_user(), data)
    except RequestEntityTooLarge:
        return error_response("REQUEST_TOO_LARGE")
    except Exception as exc:
        return _failure(exc, "update")

    return _no_store(
        jsonify(message="Staza je uspješno ažurirana.", trail=trail),
        200
    )


@trail_bp.delete("/<int:trail_id>")
@roles_required(UserRole.AUTHOR)
def remove_trail(trail_id):
    if not _valid_id(trail_id):
        return error_response("TRAIL_NOT_FOUND")

    try:
        delete_trail(trail_id, get_current_user())
    except Exception as exc:
        return _failure(exc, "deletion")

    return "", 204


@trail_bp.post("/<int:trail_id>/image")
@roles_required(UserRole.AUTHOR)
def upload_trail_image(trail_id):
    if not _valid_id(trail_id):
        return error_response("TRAIL_NOT_FOUND")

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

        image_data, content_type = validate_trail_image(
            request.files.get("image")
        )

        trail = save_trail_image(
            trail_id,
            get_current_user(),
            image_data,
            content_type
        )
    except RequestEntityTooLarge:
        return error_response("TRAIL_IMAGE_TOO_LARGE")
    except Exception as exc:
        return _failure(exc, "image upload")

    return _no_store(
        jsonify(message="Slika staze je uspješno sačuvana.", trail=trail),
        200
    )


@trail_bp.get("/<int:trail_id>/image")
@auth_required()
def download_trail_image(trail_id):
    if not _valid_id(trail_id):
        return error_response("TRAIL_IMAGE_NOT_FOUND")

    try:
        result = get_trail_image(trail_id)
    except Exception as exc:
        return _failure(exc, "image download")

    if result is None:
        return error_response("TRAIL_IMAGE_NOT_FOUND")

    image_data, content_type = result

    response = current_app.response_class(
        image_data,
        mimetype=content_type
    )
    response.headers["X-Content-Type-Options"] = "nosniff"

    return _no_store(response, 200)
