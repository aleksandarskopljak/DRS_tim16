from sqlalchemy import select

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