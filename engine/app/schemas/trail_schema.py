import math
from datetime import UTC
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum

from app.models import (
    TimeOfDay,
    Trail,
    TrailDifficulty,
    TrailSeason,
    TrailType,
)
from app.schemas.auth_schema import ValidationError


_TEXT = {
    "name": 150,
    "mountain_range": 150,
    "equipment": 2000,
    "route_description": 10000,
}

_ENUMS: dict[str, type[Enum]] = {
    "trail_type": TrailType,
    "recommended_season": TrailSeason,
    "recommended_time_of_day": TimeOfDay,
    "difficulty": TrailDifficulty,
}

# field: (minimum, maximum)
_INTEGERS = {
    "elevation_gain_m": (0, 9000),
    "highest_point_m": (-500, 9000),
    "estimated_duration_minutes": (1, 10080),
    "max_group_size": (1, 1000),
}

# field: (minimum, maximum, decimal places, minimum is exclusive)
_DECIMALS = {
    "length_km": (Decimal("0"), Decimal("9999.99"), 2, True),
    "highest_point_lat": (Decimal("-90"), Decimal("90"), 6, False),
    "highest_point_lng": (Decimal("-180"), Decimal("180"), 6, False),
}

_FLAGS = (
    "is_marked",
    "has_water_source",
    "has_mountain_hut",
    "kid_friendly",
    "pet_friendly",
)

_REQUIRED = (*_TEXT, *_ENUMS, *_INTEGERS, *_DECIMALS)
_ALLOWED = frozenset((*_REQUIRED, *_FLAGS))


def _text(value, limit):
    if not isinstance(value, str) or not value.strip() or "\x00" in value:
        raise ValueError("Obavezna je neprazna tekstualna vrijednost.")
    value = value.strip()
    if len(value) > limit:
        raise ValueError(f"Dozvoljeno je najviše {limit} karaktera.")
    return value


def _enum(value, enum_type):
    try:
        return enum_type(value)
    except (ValueError, TypeError):
        allowed = ", ".join(item.value for item in enum_type)
        raise ValueError(f"Dozvoljene vrijednosti su {allowed}.") from None


def _integer(value, minimum, maximum):
    # bool is a subclass of int; JSON true/false must not pass as 1/0.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Očekuje se cijeli broj.")
    if not minimum <= value <= maximum:
        raise ValueError(f"Dozvoljeni opseg je od {minimum} do {maximum}.")
    return value


def _decimal(value, minimum, maximum, places, exclusive):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Očekuje se broj.")
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Očekuje se broj.")
    try:
        number = Decimal(str(value)).quantize(
            Decimal(1).scaleb(-places),
            rounding=ROUND_HALF_UP,
        )
    except InvalidOperation:
        raise ValueError("Očekuje se broj.") from None
    too_low = number <= minimum if exclusive else number < minimum
    if too_low or number > maximum:
        bound = "veće od" if exclusive else "od"
        raise ValueError(f"Dozvoljene su vrijednosti {bound} {minimum} do {maximum}.")
    return number


def _flag(value):
    if not isinstance(value, bool):
        raise ValueError("Očekuje se true ili false.")
    return value


def _parse(field, value):
    if field in _TEXT:
        return _text(value, _TEXT[field])
    if field in _ENUMS:
        return _enum(value, _ENUMS[field])
    if field in _INTEGERS:
        return _integer(value, *_INTEGERS[field])
    if field in _DECIMALS:
        return _decimal(value, *_DECIMALS[field])
    return _flag(value)


def _validate(data, required):
    if not isinstance(data, dict):
        raise ValidationError({"body": "Očekuje se JSON objekat."})

    errors = {}

    if data.keys() - _ALLOWED:
        errors["body"] = "Zahtjev sadrži nedozvoljena polja."

    result = {}

    for field in sorted(_ALLOWED & data.keys()):
        try:
            result[field] = _parse(field, data[field])
        except ValueError as exc:
            errors[field] = str(exc)

    for field in required:
        if field not in data:
            errors[field] = "Polje je obavezno."

    if errors:
        raise ValidationError(errors)

    return result


def validate_trail_create(data) -> dict:
    result = _validate(data, _REQUIRED)
    for flag in _FLAGS:
        result.setdefault(flag, False)
    return result


def validate_trail_update(data) -> dict:
    if isinstance(data, dict) and not data:
        raise ValidationError({
            "body": "Potrebno je navesti najmanje jedno polje."
        })
    return _validate(data, ())


def _timestamp(value):
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def serialize_trail_summary(trail: Trail) -> dict:
    author = trail.author

    return {
        "id": trail.id,
        "name": trail.name,
        "mountain_range": trail.mountain_range,
        "trail_type": trail.trail_type.value,
        "difficulty": trail.difficulty.value,
        "length_km": float(trail.length_km),
        "elevation_gain_m": trail.elevation_gain_m,
        "estimated_duration_minutes": trail.estimated_duration_minutes,
        "image": (
            f"/api/trails/{trail.id}/image"
            if trail.image_content_type is not None
            else None
        ),
        "author": {
            "id": author.id,
            "first_name": author.first_name,
            "last_name": author.last_name,
        },
        "created_at": _timestamp(trail.created_at),
    }


def serialize_trail(trail: Trail) -> dict:
    return {
        **serialize_trail_summary(trail),
        "highest_point_m": trail.highest_point_m,
        "highest_point_lat": float(trail.highest_point_lat),
        "highest_point_lng": float(trail.highest_point_lng),
        "recommended_season": trail.recommended_season.value,
        "recommended_time_of_day": trail.recommended_time_of_day.value,
        "max_group_size": trail.max_group_size,
        "equipment": trail.equipment,
        "route_description": trail.route_description,
        **{flag: getattr(trail, flag) for flag in _FLAGS},
        "updated_at": _timestamp(trail.updated_at),
    }
