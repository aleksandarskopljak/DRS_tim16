from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError
from werkzeug.exceptions import RequestEntityTooLarge

from app.routes.socket_events import (notify_role_request_created,)

from app.middleware.auth import roles_required, get_current_user
from app.models import UserRole

from app.services.role_request_service import (
    submit_role_request,
    get_user_role_requests,
    PendingRoleRequestExists,
    RoleRequestNotAllowed,
)

from app.utils.responses import (
    error_response,
    validation_error_response,
)


role_request_bp = Blueprint(
    "role_requests",
    __name__,
    url_prefix="/api/role-requests"
)


@role_request_bp.post("")
@roles_required(UserRole.HIKER)
def create_role_request():
    try:
        request.max_content_length = 4096

        if (
            request.get_data(cache=True)
            and request.get_json(silent=True) != {}
        ):
            return validation_error_response({
                "body": "Zahtjev ne treba sadržavati dodatne podatke."
            })

        user = get_current_user()

        result = submit_role_request(user)

    except PendingRoleRequestExists:
        return error_response("ROLE_REQUEST_ALREADY_PENDING")

    except RoleRequestNotAllowed:
        return error_response("FORBIDDEN")

    except RequestEntityTooLarge:
        return error_response("REQUEST_TOO_LARGE")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Role request creation failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    try:

        notify_role_request_created()

    except Exception as exc:

        current_app.logger.warning(
            "Role request notification failed (%s)",
            type(exc).__name__
        )
        
    response = jsonify(
        message="Zahtjev za ulogu autora je uspješno podnesen.",
        role_request=result
    )

    response.cache_control.no_store = True

    return response, 201


@role_request_bp.get("/me")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def get_my_role_requests():
    try:
        user = get_current_user()

        result = get_user_role_requests(user)

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Role request retrieval failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(role_requests=result)
    response.cache_control.no_store = True

    return response, 200