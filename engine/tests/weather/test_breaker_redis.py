"""Integration tests use an ephemeral server with no network listener."""

import shutil
import subprocess
import time
from concurrent.futures import ProcessPoolExecutor
from uuid import uuid4

import pytest
from redis import Redis
from redis.exceptions import ConnectionError

from app.services.weather_breaker import STATE, LEASE, _ADMIT, _FINISH


@pytest.fixture
def server(tmp_path):
    binary = shutil.which("redis-server")
    if not binary:
        pytest.skip("redis-server required for integration tests")
    socket = str(tmp_path / "r.sock")
    process = subprocess.Popen([
        binary, "--port", "0", "--unixsocket", socket, "--unixsocketperm", "700",
        "--save", "", "--appendonly", "no", "--dir", str(tmp_path),
    ])
    try:
        with Redis(unix_socket_path=socket, decode_responses=True) as client:
            for _ in range(100):
                try:
                    if client.ping():
                        break
                except ConnectionError:
                    time.sleep(0.02)
            else:
                pytest.fail("Isolated Redis failed to start")
            yield client, socket
    finally:
        process.terminate()
        process.wait(timeout=5)


def admit(client, ttl=30):
    return client.eval(_ADMIT, 2, STATE, LEASE, uuid4().hex, ttl)


def finish(client, ticket, outcome, threshold=5):
    return client.eval(_FINISH, 2, STATE, LEASE, ticket, outcome, threshold, 1)


def compete(socket):
    with Redis(unix_socket_path=socket, decode_responses=True) as client:
        return admit(client)


def fail_request(socket):
    with Redis(unix_socket_path=socket, decode_responses=True) as client:
        return finish(client, "initial", "failure")


def test_distributed_recovery(server):
    client, socket = server
    old = admit(client)
    with ProcessPoolExecutor(max_workers=6) as pool:
        assert sum(pool.map(fail_request, [socket] * 12)) == 5
        assert client.hget(STATE, "failures") == "5"
        assert admit(client) is None
        time.sleep(1.1)
        tickets = list(filter(None, pool.map(compete, [socket] * 24)))
        assert len(tickets) == 1
        assert client.hget(STATE, "state") == "HALF_OPEN"
        assert finish(client, old, "success") == 0
        assert finish(client, tickets[0], "failure") == 1
        assert client.hget(STATE, "state") == "OPEN"
        assert admit(client) is None
        time.sleep(1.1)
        probe = admit(client)
        assert finish(client, probe, "success") == 1
        assert finish(client, old, "failure") == 0
        assert client.hmget(STATE, "state", "failures") == ["CLOSED", "0"]
        assert admit(client) == probe


def test_abandoned_probe_expires(server):
    client, _ = server
    finish(client, admit(client), "failure", threshold=1)
    client.delete(LEASE)
    abandoned = admit(client, ttl=1)
    assert admit(client) is None
    time.sleep(1.1)
    replacement = admit(client)
    assert replacement and replacement != abandoned
    assert finish(client, abandoned, "success") == 0
    assert admit(client) is None
    assert finish(client, replacement, "success") == 1
