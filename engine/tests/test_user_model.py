from datetime import timedelta
from secrets import token_urlsafe

import pytest
from sqlalchemy import insert, text, update
from sqlalchemy.exc import IntegrityError

from app.models import User, UserRole


def save(session, user):
    session.add(user)
    session.flush()
    session.refresh(user)


def test_create_user(session, user):
    save(session, user)
    assert isinstance(user.id, int)
    assert user.email == "ana@example.org"
    assert user.role is UserRole.HIKER
    assert user.profile_image is None
    assert user.profile_image_content_type is None
    assert user.created_at.utcoffset() == user.updated_at.utcoffset() == timedelta(0)


def test_password(user):
    password = token_urlsafe()
    user.set_password(password)
    assert user.password_hash.startswith("scrypt:")
    assert password not in user.password_hash
    assert password not in repr(user)
    assert user.password_hash not in repr(user)
    assert user.check_password(password)
    assert not user.check_password(token_urlsafe())


@pytest.mark.parametrize("role", list(UserRole))
def test_role(session, user, role):
    user.role = role
    save(session, user)
    assert user.role is role


def test_image(session, user):
    user.profile_image = b"\x89PNG\r\n\x1a\n\x00\xff"
    user.profile_image_content_type = "image/png"
    save(session, user)
    assert user.profile_image == b"\x89PNG\r\n\x1a\n\x00\xff"
    assert user.profile_image_content_type == "image/png"


def test_update(session, user):
    save(session, user)
    created, updated = user.created_at, user.updated_at
    user.first_name = "Mila"
    save(session, user)
    assert user.created_at == created
    assert user.updated_at > updated


@pytest.mark.parametrize("email", ["ana@example.org", "ANA@EXAMPLE.ORG", " Ana@Example.org "])
def test_duplicate_email_without_orm(session, user, email):
    save(session, user)
    values = {c.name: getattr(user, c.name) for c in User.__table__.columns if c.name != "id"}
    values["email"] = email
    with pytest.raises(IntegrityError) as error:
        session.execute(insert(User.__table__).values(**values))
    assert error.value.orig.pgcode == "23505"


@pytest.mark.parametrize("field", [
    "first_name", "last_name", "email", "password_hash", "date_of_birth",
    "gender", "country", "street", "street_number", "role", "created_at", "updated_at",
])
def test_required_fields(session, user, field):
    save(session, user)
    with pytest.raises(IntegrityError) as error:
        session.execute(update(User.__table__).where(User.id == user.id).values({field: None}))
    assert error.value.orig.pgcode == "23502"
    assert error.value.orig.diag.column_name == field


def test_database_defaults_and_normalization(session, user):
    row = session.execute(text("""
        INSERT INTO users (first_name, last_name, email, password_hash, date_of_birth,
                           gender, country, street, street_number)
        VALUES ('Ana', 'Ivić', '  ANA@Example.Org  ', :password_hash, '2000-01-02',
                'FEMALE', 'Srbija', 'Glavna', '12A')
        RETURNING id, email, role, created_at, updated_at
    """), {"password_hash": user.password_hash}).one()
    assert row.email == "ana@example.org"
    assert row.role == "HIKER"
    assert row.created_at == row.updated_at
    changed = session.execute(text("""
        UPDATE users SET email = '  NEW@Example.Org ' WHERE id = :id
        RETURNING email, created_at, updated_at
    """), {"id": row.id}).one()
    assert changed.email == "new@example.org"
    assert changed.created_at == row.created_at
    assert changed.updated_at > row.updated_at
