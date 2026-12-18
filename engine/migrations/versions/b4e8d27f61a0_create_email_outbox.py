"""create email outbox

Revision ID: b4e8d27f61a0
Revises: 9e3f7ac12b6d
"""

from alembic import op
import sqlalchemy as sa


revision = "b4e8d27f61a0"
down_revision = "9e3f7ac12b6d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "email_outbox",

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "role_request_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "recipient_email",
            sa.String(length=320),
            nullable=False,
        ),

        sa.Column(
            "subject",
            sa.String(length=255),
            nullable=False,
        ),

        sa.Column(
            "body",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "attempts",
            sa.Integer(),
            server_default=sa.text("0"),
            nullable=False,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "next_attempt_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "failed_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "last_error",
            sa.Text(),
            nullable=True,
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.ForeignKeyConstraint(
            ["role_request_id"],
            ["role_requests.id"],
            name="fk_email_outbox_role_request_id",
            ondelete="CASCADE",
        ),

        sa.UniqueConstraint(
            "role_request_id",
            name="uq_email_outbox_role_request",
        ),

        sa.CheckConstraint(
            "attempts >= 0",
            name="ck_email_outbox_attempts",
        ),

        sa.CheckConstraint(
            "sent_at IS NULL OR failed_at IS NULL",
            name="ck_email_outbox_delivery_status",
        ),
    )

    op.create_index(
        "ix_email_outbox_pending",
        "email_outbox",
        ["next_attempt_at"],
        unique=False,
        postgresql_where=sa.text(
            "sent_at IS NULL AND failed_at IS NULL"
        ),
    )


def downgrade():
    op.drop_index(
        "ix_email_outbox_pending",
        table_name="email_outbox",
    )

    op.drop_table("email_outbox")