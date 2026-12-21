from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError
from werkzeug.exceptions import RequestEntityTooLarge

from app.middleware.auth import get_current_user, roles_required
from app.models import UserRole
from app.schemas.auth_schema import ValidationError
from app.schemas.comment_schema import validate_comment
from app.services.comment_service import (
    CommentNotAllowed,
    CommentNotFound,
    CommentTrailNotFound,
    create_comment,
    delete_comment,
    get_trail_comments,
    update_comment,
)
from app.utils.responses import (
    error_response,
    validation_error_response,
)


comment_bp = Blueprint(
    "comments",
    __name__,
    url_prefix="/api",
)


@comment_bp.get("/trails/<int:trail_id>/comments")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def get_comments(trail_id):
    try:
        result = get_trail_comments(trail_id)

    except CommentTrailNotFound:
        return error_response("TRAIL_NOT_FOUND")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Comment retrieval failed (%s)",
            type(exc).__name__,
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(comments=result)
    response.cache_control.no_store = True

    return response, 200


def _save_comment(operation, resource_id, status):
    try:
        request.max_content_length = 32768

        content = validate_comment(
            request.get_json(silent=True)
        )

        user = get_current_user()

        result = operation(
            resource_id,
            user.id,
            content,
        )

    except ValidationError as exc:
        return validation_error_response(exc.fields)

    except CommentTrailNotFound:
        return error_response("TRAIL_NOT_FOUND")

    except CommentNotFound:
        return error_response("COMMENT_NOT_FOUND")

    except CommentNotAllowed:
        return error_response("FORBIDDEN")

    except RequestEntityTooLarge:
        return error_response("REQUEST_TOO_LARGE")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Comment save failed (%s)",
            type(exc).__name__,
        )

        return error_response("INTERNAL_ERROR")

    response = jsonify(comment=result)
    response.cache_control.no_store = True

    return response, status


@comment_bp.post("/trails/<int:trail_id>/comments")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def post_comment(trail_id):
    return _save_comment(
        create_comment,
        trail_id,
        201,
    )


@comment_bp.patch("/comments/<int:comment_id>")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def patch_comment(comment_id):
    return _save_comment(
        update_comment,
        comment_id,
        200,
    )


@comment_bp.delete("/comments/<int:comment_id>")
@roles_required(UserRole.HIKER, UserRole.AUTHOR)
def remove_comment(comment_id):
    try:
        user = get_current_user()

        delete_comment(
            comment_id,
            user.id,
        )

    except CommentNotFound:
        return error_response("COMMENT_NOT_FOUND")

    except CommentNotAllowed:
        return error_response("FORBIDDEN")

    except (OperationalError, TimeoutError):
        return error_response("SERVICE_UNAVAILABLE")

    except Exception as exc:
        current_app.logger.error(
            "Comment deletion failed (%s)",
            type(exc).__name__,
        )

        return error_response("INTERNAL_ERROR")

    response = current_app.response_class(status=204)
    response.cache_control.no_store = True

    return response