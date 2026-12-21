from flask import jsonify


_ERRORS = {
    "VALIDATION_ERROR": (400, "Podaci nisu ispravni."),
    "EMAIL_ALREADY_EXISTS": (409, "Email adresa je već registrovana."),
    "INVALID_CREDENTIALS": (401, "Email ili lozinka nisu ispravni."),
    "UNAUTHORIZED": (401, "Potrebna je prijava."),
    "FORBIDDEN": (403, "Nemate pravo pristupa."),
    "USER_NOT_FOUND": (404, "Korisnik nije pronađen."),
    "LOGIN_TEMPORARILY_BLOCKED": (429, "Prijava je privremeno blokirana."),
    "TOKEN_REVOKED": (401, "Token je opozvan."),
    "TOKEN_EXPIRED": (401, "Token je istekao."),
    "SERVICE_UNAVAILABLE": (503, "Servis je privremeno nedostupan."),
    "INTERNAL_ERROR": (500, "Došlo je do interne greške."),
    "PROFILE_IMAGE_NOT_FOUND": (404,"Profilna slika nije pronađena."),
    "PROFILE_IMAGE_TOO_LARGE": (413,"Profilna slika je prevelika."),
    "ROLE_REQUEST_ALREADY_PENDING": (409,"Već imate zahtjev koji čeka odluku administratora."),
    "REQUEST_TOO_LARGE": (413,"Zahtjev je prevelik."),
    "ADMIN_DELETION_NOT_ALLOWED": (403,"Administratorski nalog nije moguće obrisati."),
    "USER_DELETE_CONFLICT": (409,"Korisnik ima povezane podatke koji sprečavaju brisanje."),
    "ROLE_REQUEST_NOT_FOUND": (404,"Zahtjev za ulogu autora nije pronađen."),
    "ROLE_REQUEST_ALREADY_REVIEWED": (409,"Zahtjev je već obrađen."),
    "ROLE_REQUEST_APPLICANT_NOT_HIKER": (409,"Podnosilac zahtjeva više nema ulogu planinara."),
    "TRAIL_NOT_FOUND": (404,"Staza nije pronađena."),
    "TRAIL_IMAGE_NOT_FOUND": (404,"Slika staze nije pronađena."),
    "TRAIL_IMAGE_TOO_LARGE": (413,"Slika staze je prevelika."),
    "RATING_ALREADY_EXISTS": (409, "Već ste ocenili ovu stazu."),
    "RATING_NOT_FOUND": (404, "Ocena nije pronađena."),
    "COMMENT_NOT_FOUND": (404, "Komentar nije pronađen."),
}


def error_response(code: str):
    if code not in _ERRORS:
        code = "INTERNAL_ERROR"
    status, message = _ERRORS[code]
    return jsonify(error={"code": code, "message": message}), status


def validation_error_response(fields: dict[str, str]):
    status, message = _ERRORS["VALIDATION_ERROR"]
    error = {"code": "VALIDATION_ERROR", "message": message}
    if fields:
        error["fields"] = fields
    return jsonify(error=error), status