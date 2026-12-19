from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError
from werkzeug.exceptions import RequestEntityTooLarge

from app.middleware.auth import roles_required, get_current_user
from app.models import UserRole

from app.schemas.auth_schema import ValidationError

from app.schemas.admin_schema import (
    validate_rejection,
    validate_role_request_status,
)

from app.services.admin_service import (
    list_users,
    delete_user,
    list_role_requests,
    approve_role_request,
    reject_role_request,
    ManagedUserNotFound,
    AdminDeletionNotAllowed,
    UserDeleteConflict,
    RoleRequestNotFound,
    RoleRequestAlreadyReviewed,
    RoleRequestApplicantNotHiker,
)

from app.utils.responses import (
    error_response,
    validation_error_response,
)


admin_bp = Blueprint(
    "admin",
    __name__,
    url_prefix="/api/admin"
)


@admin_bp.get("/users")
@roles_required(UserRole.ADMIN)
def get_users():
    try:
        users = list_users()

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "User listing failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(users=users)
    response.cache_control.no_store = True

    return response, 200


@admin_bp.delete("/users/<int:user_id>")
@roles_required(UserRole.ADMIN)
def remove_user(user_id):
    if not 0 < user_id <= 2**31 - 1:
        return error_response("USER_NOT_FOUND")

    try:
        delete_user(user_id)

    except ManagedUserNotFound:
        return error_response("USER_NOT_FOUND")

    except AdminDeletionNotAllowed:
        return error_response("ADMIN_DELETION_NOT_ALLOWED")

    except UserDeleteConflict:
        return error_response("USER_DELETE_CONFLICT")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "User deletion failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    return "", 204


@admin_bp.get("/role-requests")
@roles_required(UserRole.ADMIN)
def get_role_requests():
    try:
        status = validate_role_request_status(
            request.args.get("status")
        )

        requests = list_role_requests(status)

    except ValidationError as exc:
        return validation_error_response(exc.fields)

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Role request listing failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(role_requests=requests)
    response.cache_control.no_store = True

    return response, 200


@admin_bp.post("/role-requests/<int:request_id>/approve")
@roles_required(UserRole.ADMIN)
def approve_request(request_id):
    return _review_request(request_id, approve=True)


@admin_bp.post("/role-requests/<int:request_id>/reject")
@roles_required(UserRole.ADMIN)
def reject_request(request_id):
    return _review_request(request_id, approve=False)


def _review_request(request_id: int, approve: bool):
    if not 0 < request_id <= 2**31 - 1:
        return error_response("ROLE_REQUEST_NOT_FOUND")

    try:
        request.max_content_length = 16384

        admin = get_current_user()

        if approve:
            if (
                request.get_data(cache=True)
                and request.get_json(silent=True) != {}
            ):
                return validation_error_response({
                    "body": "Odobravanje ne zahtijeva dodatne podatke."
                })

            result = approve_role_request(
                request_id,
                admin
            )

            message = "Zahtjev je uspješno odobren."

        else:
            reason = validate_rejection(
                request.get_json(silent=True)
            )

            result = reject_role_request(
                request_id,
                admin,
                reason
            )

            message = "Zahtjev je uspješno odbijen."

    except ValidationError as exc:
        return validation_error_response(exc.fields)

    except RequestEntityTooLarge:
        return error_response("REQUEST_TOO_LARGE")

    except RoleRequestNotFound:
        return error_response("ROLE_REQUEST_NOT_FOUND")

    except RoleRequestAlreadyReviewed:
        return error_response("ROLE_REQUEST_ALREADY_REVIEWED")

    except RoleRequestApplicantNotHiker:
        return error_response("ROLE_REQUEST_APPLICANT_NOT_HIKER")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Role request review failed (%s)",
            type(exc).__name__
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(
        message=message,
        role_request=result
    )

    response.cache_control.no_store = True

    return response, 200