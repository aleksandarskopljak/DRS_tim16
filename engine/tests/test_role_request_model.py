from datetime import datetime, UTC

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import RoleRequest, RoleRequestStatus


@pytest.fixture
def saved_user(session, user):
    session.add(user)
    session.flush()
    return user


def test_create_role_request(session, saved_user):
    request = RoleRequest(user_id=saved_user.id)

    session.add(request)
    session.flush()

    assert request.id is not None
    assert request.status == RoleRequestStatus.PENDING
    assert request.created_at is not None
    assert request.reviewed_at is None
    assert request.rejection_reason is None


def test_duplicate_pending_request(session, saved_user):
    first_request = RoleRequest(user_id=saved_user.id)

    session.add(first_request)
    session.flush()

    with pytest.raises(IntegrityError):
        with session.begin_nested():
            second_request = RoleRequest(
                user_id=saved_user.id
            )

            session.add(second_request)
            session.flush()


def test_new_request_after_rejection(session, saved_user):
    rejected_request = RoleRequest(
        user_id=saved_user.id,
        status=RoleRequestStatus.REJECTED,
        rejection_reason="Nedovoljno iskustva.",
        reviewed_at=datetime.now(UTC)
    )

    session.add(rejected_request)
    session.flush()

    new_request = RoleRequest(
        user_id=saved_user.id
    )

    session.add(new_request)
    session.flush()

    assert rejected_request.status == RoleRequestStatus.REJECTED
    assert new_request.status == RoleRequestStatus.PENDING


@pytest.mark.parametrize(
    "reason",
    [None, "", "   "]
)
def test_rejection_requires_reason(
    session,
    saved_user,
    reason
):
    with pytest.raises(IntegrityError):
        with session.begin_nested():
            request = RoleRequest(
                user_id=saved_user.id,
                status=RoleRequestStatus.REJECTED,
                rejection_reason=reason,
                reviewed_at=datetime.now(UTC)
            )

            session.add(request)
            session.flush()


def test_approval_requires_review_time(
    session,
    saved_user
):
    with pytest.raises(IntegrityError):
        with session.begin_nested():
            request = RoleRequest(
                user_id=saved_user.id,
                status=RoleRequestStatus.APPROVED
            )

            session.add(request)
            session.flush()


def test_delete_user_removes_requests(
    session,
    saved_user
):
    request = RoleRequest(user_id=saved_user.id)

    session.add(request)
    session.flush()

    request_id = request.id

    session.delete(saved_user)
    session.flush()

    result = session.scalar(
        select(RoleRequest.id).where(
            RoleRequest.id == request_id
        )
    )

    assert result is None