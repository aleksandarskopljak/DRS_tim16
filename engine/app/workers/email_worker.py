import logging
import smtplib
import signal
import threading

from datetime import datetime, timedelta, UTC

from app import create_app
from app.extensions import db

from app.repositories.email_outbox_repository import (
    EmailOutboxRepository,
)

from app.services.smtp_service import (
    SMTPSettings,
    positive_env_int,
    send_email,
)


logger = logging.getLogger(__name__)


def process_next_email(
    settings: SMTPSettings,
    max_attempts: int = 5,
    retry_seconds: int = 30,
) -> bool:

    repository = EmailOutboxRepository()

    try:

        email = repository.get_next_ready()

        if email is None:
            db.session.rollback()
            return False

        email.attempts += 1

        try:

            send_email(email, settings)

        except (smtplib.SMTPException, OSError, ValueError) as exc:

            now = datetime.now(UTC)

            email.last_error = type(exc).__name__

            if email.attempts >= max_attempts:

                email.failed_at = now

                logger.warning(
                    "Email %s permanently failed",
                    email.id,
                )

            else:

                email.next_attempt_at = (
                    now + timedelta(seconds=retry_seconds)
                )

                logger.warning(
                    "Email %s failed. Attempt %s of %s",
                    email.id,
                    email.attempts,
                    max_attempts,
                )

        else:

            email.sent_at = datetime.now(UTC)
            email.last_error = None

            logger.info(
                "Email %s successfully sent",
                email.id,
            )

        db.session.commit()

        return True

    except Exception:

        db.session.rollback()
        raise


def main():

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    app = create_app()

    settings = SMTPSettings.from_environment()

    poll_seconds = positive_env_int(
        "EMAIL_WORKER_POLL_SECONDS", 2
    )

    max_attempts = positive_env_int(
        "EMAIL_MAX_ATTEMPTS", 5
    )

    retry_seconds = positive_env_int(
        "EMAIL_RETRY_SECONDS", 30
    )

    stop_event = threading.Event()

    def stop_worker(signum, frame):
        stop_event.set()

    signal.signal(signal.SIGTERM, stop_worker)
    signal.signal(signal.SIGINT, stop_worker)

    logger.info("Email worker started")

    while not stop_event.is_set():

        try:

            with app.app_context():

                processed = process_next_email(
                    settings,
                    max_attempts,
                    retry_seconds,
                )

        except Exception as exc:

            logger.error(
                "Email worker error: %s",
                type(exc).__name__,
            )

            processed = False

        if not processed:
            stop_event.wait(poll_seconds)

    logger.info("Email worker stopped")


if __name__ == "__main__":
    main()