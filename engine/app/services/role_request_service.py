from psycopg2.errorcodes import UNIQUE_VIOLATION
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import User, UserRole, RoleRequest

from app.repositories.role_request_repository import (
    RoleRequestRepository,
)

from app.schemas.role_request_schema import (
    serialize_role_request,
)


class PendingRoleRequestExists(Exception):
    pass


class RoleRequestNotAllowed(Exception):
    pass


def submit_role_request(user: User) -> dict:
    repository = RoleRequestRepository()

    try:
        query = (
            select(User)
            .where(User.id == user.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        current_user = db.session.scalar(query)

        if (
            current_user is None
            or current_user.role != UserRole.HIKER
        ):
            raise RoleRequestNotAllowed

        existing_request = repository.get_pending_for_user(
            current_user.id
        )

        if existing_request is not None:
            raise PendingRoleRequestExists

        role_request = RoleRequest(
            user_id=current_user.id
        )

        repository.add(role_request)

        db.session.flush()

        result = serialize_role_request(role_request)

        db.session.commit()

        return result

    except IntegrityError as exc:
        db.session.rollback()

        diag = getattr(exc.orig, "diag", None)

        if (
            getattr(exc.orig, "pgcode", None)
            == UNIQUE_VIOLATION

            and getattr(diag, "constraint_name", None)
            == "uq_role_requests_pending_user"
        ):
            raise PendingRoleRequestExists from None

        raise

    except Exception:
        db.session.rollback()
        raise


def get_user_role_requests(user: User) -> list[dict]:
    repository = RoleRequestRepository()

    requests = repository.list_for_user(user.id)

    return [
        serialize_role_request(role_request)
        for role_request in requests
    ]