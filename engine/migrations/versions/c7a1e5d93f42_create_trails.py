"""create trails

Revision ID: c7a1e5d93f42
Revises: b4e8d27f61a0
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "c7a1e5d93f42"
down_revision = "b4e8d27f61a0"
branch_labels = None
depends_on = None


_ENUMS = {
    "trail_type": ("CIRCULAR", "ONE_WAY", "SUMMIT", "RIDGE", "RIVERSIDE"),
    "trail_season": ("SPRING", "SUMMER", "AUTUMN", "WINTER"),
    "time_of_day": ("MORNING", "AFTERNOON", "EVENING", "NIGHT"),
    "trail_difficulty": ("EASY", "MEDIUM", "HARD"),
}


def _enum(name):
    return postgresql.ENUM(*_ENUMS[name], name=name, create_type=False)


def upgrade():
    bind = op.get_bind()
    for name in _ENUMS:
        _enum(name).create(bind, checkfirst=True)

    op.create_table(
        "trails",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("author_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("mountain_range", sa.String(length=150), nullable=False),
        sa.Column("trail_type", _enum("trail_type"), nullable=False),
        sa.Column("length_km", sa.Numeric(6, 2), nullable=False),
        sa.Column("elevation_gain_m", sa.Integer(), nullable=False),
        sa.Column("highest_point_m", sa.Integer(), nullable=False),
        sa.Column("highest_point_lat", sa.Numeric(9, 6), nullable=False),
        sa.Column("highest_point_lng", sa.Numeric(9, 6), nullable=False),
        sa.Column("recommended_season", _enum("trail_season"), nullable=False),
        sa.Column("recommended_time_of_day", _enum("time_of_day"), nullable=False),
        sa.Column("estimated_duration_minutes", sa.Integer(), nullable=False),
        sa.Column("difficulty", _enum("trail_difficulty"), nullable=False),
        sa.Column("max_group_size", sa.Integer(), nullable=False),
        sa.Column("equipment", sa.Text(), nullable=False),
        sa.Column("route_description", sa.Text(), nullable=False),
        sa.Column("is_marked", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("has_water_source", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("has_mountain_hut", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("kid_friendly", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("pet_friendly", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("image", sa.LargeBinary(), nullable=True),
        sa.Column("image_content_type", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="CASCADE"),
        sa.CheckConstraint("length(trim(name)) > 0", name="ck_trails_name"),
        sa.CheckConstraint("length(trim(mountain_range)) > 0", name="ck_trails_mountain_range"),
        sa.CheckConstraint("length_km > 0", name="ck_trails_length"),
        sa.CheckConstraint("elevation_gain_m >= 0", name="ck_trails_elevation_gain"),
        sa.CheckConstraint(
            "highest_point_lat BETWEEN -90 AND 90"
            " AND highest_point_lng BETWEEN -180 AND 180",
            name="ck_trails_coordinates",
        ),
        sa.CheckConstraint("estimated_duration_minutes > 0", name="ck_trails_duration"),
        sa.CheckConstraint("max_group_size >= 1", name="ck_trails_group_size"),
        sa.CheckConstraint(
            "(image IS NULL) = (image_content_type IS NULL)",
            name="ck_trails_image",
        ),
    )

    op.create_index("ix_trails_author_id", "trails", ["author_id"], unique=False)
    op.create_index("ix_trails_created_at", "trails", ["created_at"], unique=False)


def downgrade():
    op.drop_index("ix_trails_created_at", table_name="trails")
    op.drop_index("ix_trails_author_id", table_name="trails")
    op.drop_table("trails")

    bind = op.get_bind()
    for name in reversed(list(_ENUMS)):
        postgresql.ENUM(name=name).drop(bind, checkfirst=True)
