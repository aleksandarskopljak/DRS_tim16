from dataclasses import replace
from datetime import datetime, timedelta, UTC
from unittest.mock import Mock, MagicMock

import pytest

from sqlalchemy import select

from app.extensions import db

from app.models import (
    User,
    UserRole,
    RoleRequest,
    RoleRequestStatus,
    EmailOutbox,
)

from app.services.email_service import (
    queue_role_request_email,
)

from app.services import smtp_service

from app.services.smtp_service import SMTPSettings

from app.workers import email_worker


@pytest.fixture
def settings():

    return SMTPSettings(
        host="mailpit",
        port=1025,
        security="none",
        username="",
        password="",
        sender="no-reply@drs.local",
        timeout=10,
    )


@pytest.fixture
def queued_email(app, account):

    _, user_data = account

    with app.app_context():

        user = db.session.get(
            User,
            user_data["id"],
        )

        user.role = UserRole.AUTHOR

        role_request = RoleRequest(
            user_id=user.id,
            status=RoleRequestStatus.APPROVED,
            reviewed_at=datetime.now(UTC),
        )

        db.session.add(role_request)
        db.session.flush()

        queue_role_request_email(
            user,
            role_request,
        )

        db.session.flush()

        email = db.session.scalar(
            select(EmailOutbox).where(
                EmailOutbox.role_request_id == role_request.id
            )
        )

        email_id = email.id

        db.session.commit()

        return email_id


def test_worker_sends_email(
    app,
    queued_email,
    settings,
    monkeypatch,
):
    sender = Mock()

    monkeypatch.setattr(
        email_worker,
        "send_email",
        sender,
    )

    with app.app_context():

        assert email_worker.process_next_email(
            settings
        ) is True

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        assert email.sent_at is not None
        assert email.attempts == 1
        assert email.failed_at is None
        assert email.last_error is None

        sender.assert_called_once_with(
            email,
            settings,
        )


def test_worker_schedules_retry(
    app,
    queued_email,
    settings,
    monkeypatch,
):
    sender = Mock(
        side_effect=OSError("Simulated SMTP failure")
    )

    monkeypatch.setattr(
        email_worker,
        "send_email",
        sender,
    )

    with app.app_context():

        assert email_worker.process_next_email(
            settings,
            retry_seconds=30,
        ) is True

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        assert email.attempts == 1
        assert email.sent_at is None
        assert email.failed_at is None
        assert email.last_error == "OSError"
        assert email.next_attempt_at > datetime.now(UTC)

        sender.assert_called_once()


def test_worker_stops_after_max_attempts(
    app,
    queued_email,
    settings,
    monkeypatch,
):
    sender = Mock(
        side_effect=OSError("Simulated SMTP failure")
    )

    monkeypatch.setattr(
        email_worker,
        "send_email",
        sender,
    )

    with app.app_context():

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        email.attempts = 4

        db.session.commit()

        assert email_worker.process_next_email(
            settings,
            max_attempts=5,
        ) is True

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        assert email.attempts == 5
        assert email.sent_at is None
        assert email.failed_at is not None

        sender.assert_called_once()


@pytest.mark.parametrize(
    "state",
    ["future", "sent", "failed"]
)
def test_worker_skips_unavailable_email(
    app,
    queued_email,
    settings,
    monkeypatch,
    state,
):
    sender = Mock()

    monkeypatch.setattr(
        email_worker,
        "send_email",
        sender,
    )

    with app.app_context():

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        if state == "future":

            email.next_attempt_at = (
                datetime.now(UTC) + timedelta(minutes=5)
            )

        elif state == "sent":

            email.sent_at = datetime.now(UTC)

        else:

            email.failed_at = datetime.now(UTC)

        db.session.commit()

        assert email_worker.process_next_email(
            settings
        ) is False

        sender.assert_not_called()


def test_worker_retry_succeeds(
    app,
    queued_email,
    settings,
    monkeypatch,
):
    sender = Mock(
        side_effect=[
            OSError("Temporary SMTP error"),
            None,
        ]
    )

    monkeypatch.setattr(
        email_worker,
        "send_email",
        sender,
    )

    with app.app_context():

        assert email_worker.process_next_email(
            settings
        ) is True

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        assert email.attempts == 1
        assert email.sent_at is None

        email.next_attempt_at = (
            datetime.now(UTC) - timedelta(seconds=1)
        )

        db.session.commit()

        assert email_worker.process_next_email(
            settings
        ) is True

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        assert email.attempts == 2
        assert email.sent_at is not None
        assert email.failed_at is None
        assert email.last_error is None

        assert sender.call_count == 2


def test_worker_skips_locked_email(
    app,
    queued_email,
    settings,
    monkeypatch,
):
    sender = Mock()

    monkeypatch.setattr(
        email_worker,
        "send_email",
        sender,
    )

    with app.app_context():

        with db.engine.begin() as connection:

            connection.execute(
                select(EmailOutbox.id)
                .where(
                    EmailOutbox.id == queued_email
                )
                .with_for_update()
            )

            assert email_worker.process_next_email(
                settings
            ) is False

            sender.assert_not_called()


@pytest.mark.parametrize(
    "security",
    ["none", "starttls", "ssl"]
)
def test_smtp_sends_message(
    app,
    queued_email,
    settings,
    monkeypatch,
    security,
):
    smtp = MagicMock()
    smtp.__enter__.return_value = smtp

    constructor = Mock(return_value=smtp)

    if security == "ssl":

        monkeypatch.setattr(
            smtp_service.smtplib,
            "SMTP_SSL",
            constructor,
        )

    else:

        monkeypatch.setattr(
            smtp_service.smtplib,
            "SMTP",
            constructor,
        )

    configured = replace(
        settings,
        security=security,
        username="" if security == "none" else "worker",
        password="" if security == "none" else "test-password",
    )

    with app.app_context():

        email = db.session.get(
            EmailOutbox,
            queued_email,
        )

        smtp_service.send_email(
            email,
            configured,
        )

        smtp.send_message.assert_called_once()

        message = smtp.send_message.call_args.args[0]

        assert message["From"] == configured.sender
        assert message["To"] == email.recipient_email
        assert message["Subject"] == email.subject

        assert (
            message.get_content().strip()
            == email.body.strip()
        )

        if security == "starttls":

            smtp.starttls.assert_called_once()

        else:

            smtp.starttls.assert_not_called()

        if security == "none":

            smtp.login.assert_not_called()

        else:

            smtp.login.assert_called_once_with(
                "worker",
                "test-password",
            )