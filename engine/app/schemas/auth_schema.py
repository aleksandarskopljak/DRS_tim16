import re
from datetime import UTC, date, datetime

from app.models import User


_LOGIN = {"email": 255, "password": 128}
_REGISTER = {
    **_LOGIN, "first_name": 100, "last_name": 100, "date_of_birth": 10,
    "gender": 6, "country": 100, "street": 150, "street_number": 20,
}
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_EMAIL = re.compile(rf"[a-z0-9!#$%&'*+/=?^_`{{|}}~.-]+@(?:{_LABEL}\.)+[a-z]{{2,63}}")


class ValidationError(ValueError):
    def __init__(self, fields):
        super().__init__("Podaci nisu ispravni.")
        self.fields = fields


def _validate(data, limits):
    if not isinstance(data, dict):
        raise ValidationError({"body": "Očekuje se JSON objekat."})
    errors = {}
    if data.keys() - limits.keys():
        errors["body"] = "Zahtjev sadrži nedozvoljena polja."
    result = {}
    for field, limit in limits.items():
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or "\x00" in value:
            errors[field] = "Obavezna je neprazna tekstualna vrijednost."
            continue
        if field != "password":
            value = value.strip()
        if len(value) > limit:
            errors[field] = f"Dozvoljeno je najviše {limit} karaktera."
            continue
        if field == "email":
            value = value.lower()
            local = value.partition("@")[0]
            if (not _EMAIL.fullmatch(value) or len(local) > 64
                    or local.startswith(".") or local.endswith(".") or ".." in local):
                errors[field] = "Email adresa nije ispravna."
        elif field == "date_of_birth":
            try:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                    raise ValueError
                value = date.fromisoformat(value)
                if value >= datetime.now(UTC).date():
                    raise ValueError
            except ValueError:
                errors[field] = "Unesite datum u prošlosti u formatu YYYY-MM-DD."
        elif field == "gender" and value not in ("MALE", "FEMALE", "OTHER"):
            errors[field] = "Dozvoljene vrijednosti su MALE, FEMALE i OTHER."
        result[field] = value
    if errors:
        raise ValidationError(errors)
    return result


def validate_registration(data):
    result = _validate(data, _REGISTER)
    if len(result["password"]) < 12:
        raise ValidationError({"password": "Lozinka mora imati najmanje 12 karaktera."})
    return result


def validate_login(data):
    return _validate(data, _LOGIN)


def serialize_auth_user(user: User) -> dict:
    return {
        "id": user.id,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "role": user.role.value,
        "profile_image": f"/api/users/{user.id}/profile-image" if user.profile_image is not None else None,
        "created_at": user.created_at.astimezone(UTC).isoformat().replace("+00:00", "Z"),
    }

def validate_profile_update(data):
    if not isinstance(data, dict):
        raise ValidationError({
            "body": "Očekuje se JSON objekat."
        })

    if not data:
        raise ValidationError({
            "body": "Potrebno je navesti najmanje jedno polje."
        })

    allowed_fields = {
        field: limit
        for field, limit in _REGISTER.items()
        if field != "password"
    }

    selected_fields = {
        field: limit
        for field, limit in allowed_fields.items()
        if field in data
    }

    return _validate(data, selected_fields)


def serialize_user_profile(user: User) -> dict:
    return {
        **serialize_auth_user(user),

        "date_of_birth": user.date_of_birth.isoformat(),
        "gender": user.gender,
        "country": user.country,
        "street": user.street,
        "street_number": user.street_number,

        "updated_at": user.updated_at.astimezone(
            UTC
        ).isoformat().replace("+00:00", "Z"),
    }