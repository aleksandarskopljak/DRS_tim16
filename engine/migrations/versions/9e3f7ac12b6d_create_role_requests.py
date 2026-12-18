"""create role requests

Revision ID: 9e3f7ac12b6d
Revises: 7c466b99e408
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "9e3f7ac12b6d"
down_revision = "7c466b99e408"
branch_labels = None
depends_on = None


def upgrade():
    role_request_status = postgresql.ENUM(
        "PENDING",
        "APPROVED",
        "REJECTED",
        name="role_request_status",
        create_type=False
    )

    role_request_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "role_requests",

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False
        ),

        sa.Column(
            "user_id",
            sa.Integer(),
            nullable=False
        ),

        sa.Column(
            "status",
            role_request_status,
            server_default="PENDING",
            nullable=False
        ),

        sa.Column(
            "rejection_reason",
            sa.String(length=1000),
            nullable=True
        ),

        sa.Column(
            "reviewed_by_id",
            sa.Integer(),
            nullable=True
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False
        ),

        sa.Column(
            "reviewed_at",
            sa.DateTime(timezone=True),
            nullable=True
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            ondelete="CASCADE"
        ),

        sa.ForeignKeyConstraint(
            ["reviewed_by_id"],
            ["users.id"],
            ondelete="SET NULL"
        ),

        sa.CheckConstraint(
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
        )
    )

    op.create_index(
        "ix_role_requests_user_id",
        "role_requests",
        ["user_id"],
        unique=False
    )

    op.create_index(
        "ix_role_requests_reviewed_by_id",
        "role_requests",
        ["reviewed_by_id"],
        unique=False
    )

    op.create_index(
        "uq_role_requests_pending_user",
        "role_requests",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'PENDING'")
    )


def downgrade():
    op.drop_table("role_requests")

    role_request_status = postgresql.ENUM(
        name="role_request_status"
    )

    role_request_status.drop(
        op.get_bind(),
        checkfirst=True
    )