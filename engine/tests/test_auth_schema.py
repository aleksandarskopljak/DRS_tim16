import json
from datetime import UTC, date, datetime, timedelta, timezone

import pytest

from app.models import User, UserRole
from app.schemas.auth_schema import (
    ValidationError, serialize_auth_user, validate_login, validate_registration,
)


DATA = {
    "first_name": "Ђорђе", "last_name": "Ivić", "email": " Ana@Example.ORG ",
    "password": "  Secret Abc  ", "date_of_birth": "2000-02-29", "gender": "OTHER",
    "country": "Srbija", "street": "Glavna", "street_number": "12A",
}


@pytest.mark.parametrize("gender", ["MALE", "FEMALE", "OTHER"])
def test_registration(gender):
    data = dict(DATA, gender=gender)
    assert validate_registration(data) == {
        **data, "email": "ana@example.org", "date_of_birth": date(2000, 2, 29),
    }


@pytest.mark.parametrize("field", DATA)
@pytest.mark.parametrize("value", [None, 1, False, [], {}, "   "])
def test_invalid_field(field, value):
    with pytest.raises(ValidationError) as error:
        validate_registration({**DATA, field: value})
    assert field in error.value.fields


@pytest.mark.parametrize("field", DATA)
def test_missing(field):
    data = DATA.copy()
    del data[field]
    with pytest.raises(ValidationError) as error:
        validate_registration(data)
    assert field in error.value.fields


@pytest.mark.parametrize("field,limit", [
    ("first_name", 100), ("last_name", 100), ("country", 100),
    ("street", 150), ("street_number", 20), ("password", 128),
])
def test_limits(field, limit):
    validate_registration({**DATA, field: "x" * limit})
    with pytest.raises(ValidationError):
        validate_registration({**DATA, field: "x" * (limit + 1)})


@pytest.mark.parametrize("field,value", [
    ("password", "x" * 11), ("gender", "male"), ("date_of_birth", "2001-02-29"),
    ("date_of_birth", "20001231"), ("date_of_birth", "2020-1-01"),
    ("date_of_birth", datetime.now(UTC).date().isoformat()), ("date_of_birth", "9999-12-31"),
    ("role", "ADMIN"), ("role", "HIKER"), ("id", 2), ("password_hash", "secret"),
    ("is_admin", True), ("unknown", None),
])
def test_rejected(field, value):
    with pytest.raises(ValidationError):
        validate_registration({**DATA, field: value})


@pytest.mark.parametrize("body", [None, [], 12, "text", False])
def test_object_required(body):
    for validate in (validate_registration, validate_login):
        with pytest.raises(ValidationError):
            validate(body)


@pytest.mark.parametrize("email", [
    "abc", "@test.org", "a@b", "a b@c.de", ".a@test.org", "a..a@test.org",
    "a@-example.org", "a@b@c.org", "a" * 64 + "@" + ("b" * 63 + ".") * 3 + "org",
])
def test_email(email):
    for validate, data in (
        (validate_registration, dict(DATA, email=email)),
        (validate_login, {"email": email, "password": "x"}),
    ):
        with pytest.raises(ValidationError) as error:
            validate(data)
        assert "email" in error.value.fields


def test_password_and_age():
    yesterday = datetime.now(UTC).date() - timedelta(days=1)
    validate_registration(dict(DATA, password="x" * 12, date_of_birth=yesterday.isoformat()))
    assert validate_login({"email": DATA["email"], "password": " A "}) == {
        "email": "ana@example.org", "password": " A ",
    }


@pytest.mark.parametrize("change", [{"password": "x"*129}, {"password": None}, {"role": "ADMIN"},
                                    {"email": 42}, {"password": "  "}])
def test_invalid_login(change):
    with pytest.raises(ValidationError):
        validate_login({"email": DATA["email"], "password": "x", **change})


@pytest.mark.parametrize("role", list(UserRole))
@pytest.mark.parametrize("image", [None, b"private bytes"])
def test_auth_user(role, image):
    user = User(id=4, first_name="Ana", last_name="Ivić", email="a@example.org", role=role,
                profile_image=image, street="private", password_hash="private hash",
                created_at=datetime(2025, 1, 1, 1, tzinfo=timezone(timedelta(hours=1))))
    output = serialize_auth_user(user)
    assert output == {
        "id": 4, "first_name": "Ana", "last_name": "Ivić", "email": "a@example.org",
        "role": role.value, "created_at": "2025-01-01T00:00:00Z",
        "profile_image": "/api/users/4/profile-image" if image else None,
    }
    assert "private" not in json.dumps(output)
