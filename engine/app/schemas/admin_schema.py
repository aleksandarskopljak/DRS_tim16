from datetime import UTC

from app.models import User, RoleRequest, RoleRequestStatus
from app.schemas.auth_schema import ValidationError

from app.schemas.role_request_schema import (
    serialize_role_request,
)


def serialize_admin_user(user: User) -> dict:
    return {
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "role": user.role.value,

        "created_at": user.created_at.astimezone(
            UTC
        ).isoformat().replace("+00:00", "Z"),
    }


def serialize_admin_role_request(
    role_request: RoleRequest
) -> dict:

    user = role_request.user

    return {
        **serialize_role_request(role_request),

        "reviewed_by_id": role_request.reviewed_by_id,

        "user": {
            "id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "email": user.email,
            "role": user.role.value,
        }
    }


def validate_rejection(data) -> str:
    if not isinstance(data, dict):
        raise ValidationError({
            "body": "Očekuje se JSON objekat."
        })

    if set(data.keys()) - {"rejection_reason"}:
        raise ValidationError({
            "body": "Zahtjev sadrži nedozvoljena polja."
        })

    reason = data.get("rejection_reason")

    if (
        not isinstance(reason, str)
        or not reason.strip()
        or "\x00" in reason
    ):
        raise ValidationError({
            "rejection_reason": "Razlog odbijanja je obavezan."
        })

    reason = reason.strip()

    if len(reason) > 1000:
        raise ValidationError({
            "rejection_reason": (
                "Maksimalna dužina razloga je 1000 karaktera."
            )
        })

    return reason


def validate_role_request_status(
    value
) -> RoleRequestStatus | None:

    if value is None:
        return None

    try:
        return RoleRequestStatus(value)

    except ValueError:
        raise ValidationError({
            "status": (
                "Dozvoljeni statusi su PENDING, "
                "APPROVED i REJECTED."
            )
        }) from None