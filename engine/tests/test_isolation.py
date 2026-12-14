from unittest.mock import patch

import pytest

from tests.conftest import isolated_app


@pytest.fixture
def redis_command(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("TEST_REDIS_URL", "redis://127.0.0.1:56379/0")
    monkeypatch.setenv("TEST_REDIS_RUN_ID", "a" * 40)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg2://localhost/dev")
    monkeypatch.setenv("TEST_DATABASE_URL", "postgresql+psycopg2://localhost/drs_test")
    with patch("redis.Redis.execute_command", return_value={"run_id": "a" * 40}) as command:
        yield command


@pytest.mark.parametrize("name,value", [
    ("TEST_REDIS_URL", None),
    ("TEST_REDIS_URL", ""),
    ("TEST_REDIS_URL", "invalid"),
    ("TEST_REDIS_URL", "redis://127.0.0.1:6379/0"),
    ("TEST_REDIS_URL", "redis://127.0.0.1:65536/0"),
    ("TEST_REDIS_URL", "redis://127.0.0.1:56379/0?db=1"),
    ("TEST_REDIS_URL", "redis://redis:6379/0"),
    ("REDIS_URL", "redis://localhost:56379/0"),
    ("REDIS_URL", "redis://[::1]:56379/3"),
    ("TEST_REDIS_RUN_ID", None),
    ("TEST_DATABASE_URL", "postgresql+psycopg2://localhost/dev"),
    ("TEST_DATABASE_URL", "postgresql+psycopg2://localhost/drs_test?dbname=dev"),
    ("DATABASE_URL", "postgresql+psycopg2://127.0.0.1/drs_test"),
])
def test_rejected_before_any_command(monkeypatch, redis_command, name, value):
    if value is None:
        monkeypatch.delenv(name)
    else:
        monkeypatch.setenv(name, value)
    with pytest.raises(pytest.fail.Exception, match="REDIS|DATABASE|PostgreSQL"):
        isolated_app()
    redis_command.assert_not_called()


def test_wrong_server_only_reads_identity(redis_command):
    redis_command.return_value = {"run_id": "b" * 40}
    with pytest.raises(pytest.fail.Exception, match="TEST_REDIS_RUN_ID"):
        isolated_app()
    redis_command.assert_called_once()
    assert redis_command.call_args.args == ("INFO", "server")


def test_verified_server(redis_command):
    instance = isolated_app()
    options = instance.extensions["redis"].connection_pool.connection_kwargs
    assert (options["host"], options["port"], options["db"]) == ("127.0.0.1", 56379, 0)
    redis_command.assert_called_once()
    assert redis_command.call_args.args == ("INFO", "server")
