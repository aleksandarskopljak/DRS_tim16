from datetime import UTC

from app.models import RoleRequest


def serialize_role_request(
    role_request: RoleRequest
) -> dict:

    return {
        "id": role_request.id,
        "user_id": role_request.user_id,
        "status": role_request.status.value,
        "rejection_reason": role_request.rejection_reason,

        "created_at": role_request.created_at.astimezone(
            UTC
        ).isoformat().replace("+00:00", "Z"),

        "reviewed_at": (
            role_request.reviewed_at.astimezone(
                UTC
            ).isoformat().replace("+00:00", "Z")
            if role_request.reviewed_at is not None
            else None
        ),
    }