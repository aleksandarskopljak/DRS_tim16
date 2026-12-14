"""create users

Revision ID: 7c466b99e408
Revises:
Create Date: 2026-12-14 18:05:06.497682

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7c466b99e408'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('users',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('first_name', sa.String(length=100), nullable=False),
        sa.Column('last_name', sa.String(length=100), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('password_hash', sa.String(length=512), nullable=False),
        sa.Column('date_of_birth', sa.Date(), nullable=False),
        sa.Column('gender', sa.String(length=30), nullable=False),
        sa.Column('country', sa.String(length=100), nullable=False),
        sa.Column('street', sa.String(length=150), nullable=False),
        sa.Column('street_number', sa.String(length=20), nullable=False),
        sa.Column('role', sa.Enum('HIKER', 'AUTHOR', 'ADMIN', name='user_role'), server_default='HIKER', nullable=False),
        sa.Column('profile_image', sa.LargeBinary(), nullable=True),
        sa.Column('profile_image_content_type', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email')
    )
    op.execute("""
        CREATE FUNCTION users_before_write() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            NEW.email := lower(btrim(NEW.email, E'\\t\\n\\r\\f '));
            IF TG_OP = 'UPDATE' AND NEW.updated_at IS NOT NULL THEN
                NEW.updated_at := clock_timestamp();
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER users_before_write
        BEFORE INSERT OR UPDATE ON users
        FOR EACH ROW EXECUTE FUNCTION users_before_write()
    """)


def downgrade():
    op.drop_table('users')
    op.execute("DROP FUNCTION users_before_write()")
    sa.Enum(name="user_role").drop(op.get_bind())
