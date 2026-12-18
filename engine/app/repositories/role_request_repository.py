from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.models import User
from app.extensions import db
from app.models import RoleRequest, RoleRequestStatus


class RoleRequestRepository:
    def __init__(self, session=None):
        self.session = db.session if session is None else session

    def get_pending_for_user(
        self,
        user_id: int
    ) -> RoleRequest | None:

        query = select(RoleRequest).where(
            RoleRequest.user_id == user_id,
            RoleRequest.status == RoleRequestStatus.PENDING
        )

        return self.session.scalar(query)

    def list_for_user(
        self,
        user_id: int
    ) -> list[RoleRequest]:

        query = (
            select(RoleRequest)
            .where(RoleRequest.user_id == user_id)
            .order_by(
                RoleRequest.created_at.desc(),
                RoleRequest.id.desc()
            )
        )

        return list(self.session.scalars(query).all())

    def add(self, role_request: RoleRequest) -> None:
        self.session.add(role_request)

    def get_by_id(
        self,
        request_id: int
    ) -> RoleRequest | None:

        return self.session.get(RoleRequest, request_id)

    def get_by_id_for_update(
        self,
        request_id: int
    ) -> RoleRequest | None:

        query = (
            select(RoleRequest)
            .where(RoleRequest.id == request_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )

        return self.session.scalar(query)

    def list_all(
        self,
        status: RoleRequestStatus | None = None
    ) -> list[RoleRequest]:

        query = select(RoleRequest).options(
            joinedload(RoleRequest.user).load_only(
                User.id,
                User.first_name,
                User.last_name,
                User.email,
                User.role
            )
        )

        if status is not None:
            query = query.where(
                RoleRequest.status == status
            )

        query = query.order_by(
            RoleRequest.created_at.desc(),
            RoleRequest.id.desc()
        )

        return list(self.session.scalars(query).all())