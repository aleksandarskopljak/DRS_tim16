from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import OperationalError, TimeoutError

from app.schemas.auth_schema import ValidationError, validate_registration
from app.services.auth_service import EmailAlreadyExists, register_user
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
