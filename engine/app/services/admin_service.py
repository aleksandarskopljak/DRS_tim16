from datetime import datetime, UTC

from psycopg2.errorcodes import FOREIGN_KEY_VIOLATION
from sqlalchemy.exc import IntegrityError

from app.extensions import db

from app.services.email_service import queue_role_request_email

from app.models import (
    User,
    UserRole,
    RoleRequestStatus,
)

from app.repositories.user_repository import UserRepository

from app.repositories.role_request_repository import (
    RoleRequestRepository,
)

from app.schemas.admin_schema import (
    serialize_admin_user,
    serialize_admin_role_request,
)


class ManagedUserNotFound(Exception):
    pass


class AdminDeletionNotAllowed(Exception):
    pass


class UserDeleteConflict(Exception):
    pass


class RoleRequestNotFound(Exception):
    pass


class RoleRequestAlreadyReviewed(Exception):
    pass


class RoleRequestApplicantNotHiker(Exception):
    pass


def list_users() -> list[dict]:
    repository = UserRepository()

    return [
        serialize_admin_user(user)
        for user in repository.list_all()
    ]


def delete_user(user_id: int) -> None:
    repository = UserRepository()

    try:
        user = repository.get_by_id_for_update(user_id)

        if user is None:
            raise ManagedUserNotFound

        if user.role == UserRole.ADMIN:
            raise AdminDeletionNotAllowed

        repository.delete(user)

        db.session.commit()

    except IntegrityError as exc:
        db.session.rollback()

        if (
            getattr(exc.orig, "pgcode", None)
            == FOREIGN_KEY_VIOLATION
        ):
            raise UserDeleteConflict from None

        raise

    except Exception:
        db.session.rollback()
        raise


def list_role_requests(
    status: RoleRequestStatus | None = None
) -> list[dict]:

    repository = RoleRequestRepository()

    return [
        serialize_admin_role_request(role_request)
        for role_request in repository.list_all(status)
    ]


def approve_role_request(
    request_id: int,
    admin: User
) -> dict:

    return _review_role_request(
        request_id,
        admin,
        RoleRequestStatus.APPROVED
    )


def reject_role_request(
    request_id: int,
    admin: User,
    reason: str
) -> dict:

    return _review_role_request(
        request_id,
        admin,
        RoleRequestStatus.REJECTED,
        reason
    )


def _review_role_request(
    request_id: int,
    admin: User,
    decision: RoleRequestStatus,
    reason: str | None = None
) -> dict:

    user_repository = UserRepository()
    request_repository = RoleRequestRepository()

    try:
        existing = request_repository.get_by_id(request_id)

        if existing is None:
            raise RoleRequestNotFound

        user_id = existing.user_id

        user = user_repository.get_by_id_for_update(user_id)

        if user is None:
            raise RoleRequestNotFound

        role_request = request_repository.get_by_id_for_update(
            request_id
        )

        if role_request is None:
            raise RoleRequestNotFound

        if role_request.status != RoleRequestStatus.PENDING:
            raise RoleRequestAlreadyReviewed

        if user.role != UserRole.HIKER:
            raise RoleRequestApplicantNotHiker

        role_request.status = decision
        role_request.reviewed_by_id = admin.id
        role_request.reviewed_at = datetime.now(UTC)

        if decision == RoleRequestStatus.APPROVED:
            user.role = UserRole.AUTHOR
            role_request.rejection_reason = None

        else:
            role_request.rejection_reason = reason

        queue_role_request_email(user, role_request)

        db.session.flush()

        result = serialize_admin_role_request(role_request)

        db.session.commit()

        return result

    except Exception:
        db.session.rollback()
        raise