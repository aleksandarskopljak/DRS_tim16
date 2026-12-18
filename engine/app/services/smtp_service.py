import os
import ssl
import smtplib

from dataclasses import dataclass, field
from datetime import datetime, UTC
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid

from app.models import EmailOutbox


def positive_env_int(name: str, default: int) -> int:

    value = int(os.getenv(name, str(default)))

    if value <= 0:
        raise ValueError(f"{name} must be positive")

    return value


@dataclass(frozen=True)
class SMTPSettings:

    host: str
    port: int
    security: str
    username: str
    password: str = field(repr=False)
    sender: str
    timeout: int

    @classmethod
    def from_environment(cls):

        settings = cls(
            host=os.getenv("SMTP_HOST", "mailpit"),
            port=positive_env_int("SMTP_PORT", 1025),
            security=os.getenv(
                "SMTP_SECURITY", "none"
            ).lower(),
            username=os.getenv("SMTP_USERNAME", ""),
            password=os.getenv("SMTP_PASSWORD", ""),
            sender=os.getenv(
                "SMTP_FROM", "no-reply@drs.local"
            ),
            timeout=positive_env_int(
                "SMTP_TIMEOUT_SECONDS", 10
            ),
        )

        if settings.security not in (
            "none", "starttls", "ssl"
        ):
            raise ValueError("Invalid SMTP_SECURITY")

        if not settings.host or not settings.sender:
            raise ValueError("SMTP host and sender are required")

        if settings.port > 65535:
            raise ValueError("Invalid SMTP port")

        if bool(settings.username) != bool(settings.password):
            raise ValueError(
                "SMTP username and password must be configured together"
            )

        if settings.security == "none":

            if settings.username:
                raise ValueError(
                    "SMTP authentication requires TLS"
                )

            if settings.host not in (
                "mailpit", "localhost", "127.0.0.1", "::1"
            ):
                raise ValueError(
                    "Unencrypted SMTP is allowed only for local testing"
                )

        return settings


def send_email(
    email: EmailOutbox,
    settings: SMTPSettings,
) -> None:

    message = EmailMessage()

    message["From"] = settings.sender
    message["To"] = email.recipient_email
    message["Subject"] = email.subject
    message["Date"] = format_datetime(datetime.now(UTC))
    message["Message-ID"] = make_msgid()

    message.set_content(email.body)

    tls_context = ssl.create_default_context()

    if settings.security == "ssl":

        connection = smtplib.SMTP_SSL(
            settings.host,
            settings.port,
            timeout=settings.timeout,
            context=tls_context,
        )

    else:

        connection = smtplib.SMTP(
            settings.host,
            settings.port,
            timeout=settings.timeout,
        )

    with connection as smtp:

        if settings.security == "starttls":

            smtp.ehlo()
            smtp.starttls(context=tls_context)
            smtp.ehlo()

        if settings.username:

            smtp.login(
                settings.username,
                settings.password,
            )

        smtp.send_message(
            message,
            from_addr=settings.sender,
            to_addrs=[email.recipient_email],
        )