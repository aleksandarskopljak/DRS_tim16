import warnings
from getpass import GetPassWarning

import click
from flask.cli import with_appcontext
from sqlalchemy.exc import OperationalError, TimeoutError

from app.schemas.auth_schema import ValidationError
from app.services.auth_service import EmailAlreadyExists, create_admin


_FIELDS = {
    "first_name": "Ime",
    "last_name": "Prezime",
    "email": "Email",
    "date_of_birth": "Datum rođenja (YYYY-MM-DD)",
    "gender": "Pol (MALE, FEMALE, OTHER)",
    "country": "Država",
    "street": "Ulica",
    "street_number": "Broj",
}


@click.command("create-admin")
@with_appcontext
def create_admin_command():
    """Kreiraj novi administratorski nalog bez izmjene postojećih naloga."""
    click.echo("Unos svih polja je skriven.")
    try:
        with warnings.catch_warnings():
            # Refuse getpass fallback to visible input on unsupported terminals.
            warnings.simplefilter("error", GetPassWarning)
            data = {key: click.prompt(label, hide_input=True) for key, label in _FIELDS.items()}
            data["password"] = click.prompt("Lozinka", hide_input=True)
            if click.prompt("Potvrdite lozinku", hide_input=True) != data["password"]:
                raise click.ClickException("Lozinke se ne podudaraju.")
    except GetPassWarning:
        raise click.ClickException("Potreban je terminal sa skrivenim unosom.") from None

    try:
        create_admin(data)
    except ValidationError as exc:
        raise click.ClickException("Neispravna polja: " + ", ".join(exc.fields)) from None
    except EmailAlreadyExists:
        raise click.ClickException("Email je već zauzet.") from None
    except (OperationalError, TimeoutError):
        raise click.ClickException("Baza podataka nije dostupna.") from None
    except Exception:
        raise click.ClickException("Kreiranje administratora nije potvrđeno.") from None
    click.echo("Administratorski nalog je kreiran.")
