import pytest

from app.repositories.user_repository import UserRepository


def test_add_and_find(session, user):
    repo = UserRepository(session)
    repo.add(user)
    assert user in session.new
    assert user.id is None
    session.flush()
    user_id = user.id
    session.expunge_all()
    assert repo.get_by_id(user_id).email == "ana@example.org"
    assert repo.get_by_id(-1) is None
    session.rollback()
    assert repo.get_by_id(user_id) is None


@pytest.mark.parametrize("email", ["ana@example.org", "  ANA@EXAMPLE.ORG "])
def test_email(session, user, email):
    repo = UserRepository(session)
    assert not repo.email_exists(email)
    assert repo.get_by_email(email) is None
    repo.add(user)
    session.flush()
    assert repo.email_exists(email)
    assert repo.get_by_email(email) is user
