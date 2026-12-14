import pytest
from flask import Flask

from app.utils.responses import error_response, validation_error_response


@pytest.mark.parametrize("code,status", [
    ("VALIDATION_ERROR", 400), ("EMAIL_ALREADY_EXISTS", 409), ("INVALID_CREDENTIALS", 401),
    ("UNAUTHORIZED", 401), ("FORBIDDEN", 403), ("USER_NOT_FOUND", 404),
    ("LOGIN_TEMPORARILY_BLOCKED", 429), ("TOKEN_REVOKED", 401), ("TOKEN_EXPIRED", 401),
    ("SERVICE_UNAVAILABLE", 503), ("INTERNAL_ERROR", 500),
])
def test_errors(code, status):
    with Flask(__name__).app_context():
        response, actual = error_response(code)
    assert actual == status
    error = response.get_json()["error"]
    assert set(error) == {"code", "message"}
    assert error["code"] == code
    assert error["message"]


def test_fields():
    fields = {"email": "Email adresa nije ispravna."}
    with Flask(__name__).app_context():
        response, status = validation_error_response(fields)
    assert status == 400
    assert response.get_json() == {"error": {
        "code": "VALIDATION_ERROR", "message": "Podaci nisu ispravni.", "fields": fields,
    }}


def test_unknown_error():
    with Flask(__name__).app_context():
        response, status = error_response("private details")
    assert status == 500
    assert "private" not in response.get_data(as_text=True)
    assert response.get_json()["error"]["code"] == "INTERNAL_ERROR"
