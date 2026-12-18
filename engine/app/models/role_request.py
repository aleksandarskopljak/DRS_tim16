from app.extensions import db
from app.models.role_request_status import RoleRequestStatus


class RoleRequest(db.Model):
    __tablename__ = "role_requests"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    status = db.Column(
        db.Enum(
            RoleRequestStatus,
            name="role_request_status"
        ),
        nullable=False,
        default=RoleRequestStatus.PENDING,
        server_default=RoleRequestStatus.PENDING.value
    )

    rejection_reason = db.Column(
        db.String(1000),
        nullable=True
    )

    reviewed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        server_default=db.func.now()
    )

    reviewed_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    user = db.relationship(
        "User",
        foreign_keys=[user_id]
    )

    reviewed_by = db.relationship(
        "User",
        foreign_keys=[reviewed_by_id]
    )

    __table_args__ = (
        db.Index(
            "uq_role_requests_pending_user",
            "user_id",
            unique=True,
            postgresql_where=db.text("status = 'PENDING'")
        ),

        db.CheckConstraint(
            """
            (
                status = 'PENDING'
                AND reviewed_at IS NULL
                AND reviewed_by_id IS NULL
                AND rejection_reason IS NULL
            )
            OR
            (
                status = 'APPROVED'
                AND reviewed_at IS NOT NULL
                AND rejection_reason IS NULL
            )
            OR
            (
                status = 'REJECTED'
                AND reviewed_at IS NOT NULL
                AND rejection_reason IS NOT NULL
                AND length(trim(rejection_reason)) > 0
            )
            """,
            name="ck_role_requests_decision"
        ),
    )

    def __repr__(self):
        return f"<RoleRequest id={self.id}>"