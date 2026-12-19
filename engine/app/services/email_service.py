from app.models import (
    EmailOutbox,
    RoleRequest,
    RoleRequestStatus,
    User,
)

from app.repositories.email_outbox_repository import (
    EmailOutboxRepository,
)


def queue_role_request_email(
    user: User,
    role_request: RoleRequest,
) -> None:

    if role_request.status == RoleRequestStatus.APPROVED:

        subject = "Zahtjev za ulogu autora je odobren"

        body = (
            f"Pozdrav {user.first_name},\n\n"
            "Vaš zahtjev za ulogu autora je odobren.\n"
            "Sada možete koristiti funkcionalnosti "
            "namijenjene autorima planinarskih staza.\n\n"
            "Srdačan pozdrav,\n"
            "DRS Tim 16"
        )

    elif role_request.status == RoleRequestStatus.REJECTED:

        reason = role_request.rejection_reason

        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("Rejection reason is required")

        subject = "Zahtjev za ulogu autora je odbijen"

        body = (
            f"Pozdrav {user.first_name},\n\n"
            "Vaš zahtjev za ulogu autora je odbijen.\n\n"
            f"Razlog odbijanja: {reason}\n\n"
            "Srdačan pozdrav,\n"
            "DRS Tim 16"
        )

    else:
        raise ValueError(
            "Email can only be queued for reviewed requests"
        )

    email = EmailOutbox(
        role_request_id=role_request.id,
        recipient_email=user.email,
        subject=subject,
        body=body,
    )

    repository = EmailOutboxRepository()
    repository.add(email)