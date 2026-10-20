"""Exercise the shared policy through redis-py's real command/retry machinery.

Only the connection's wire I/O is replaced. The simulated server commits a
mutation before losing its first reply, so an SDK replay becomes observable.
These tests do not claim to exercise a live Redis server or Lua interpreter.
"""
from collections import Counter
from types import SimpleNamespace

import pytest
import redis
from redis.backoff import NoBackoff
from redis.retry import Retry

from src.services.action_queue_worker import (
    ActionQueueWorker,
    PROCESSING_KEY,
    QUEUE_KEY,
)
from src.utils import redis_client


@pytest.fixture
def transport(monkeypatch):
    state = SimpleNamespace(
        commands=Counter(),
        lists={QUEUE_KEY: [], PROCESSING_KEY: []},
        fail_command=None,
        error_type=redis.exceptions.TimeoutError,
        mutations=0,
        disconnects=0,
        connections=[],
    )

    class WireConnection(redis.Connection):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            state.connections.append(self)

        def connect(self):
            # No socket, handshake, DNS lookup, or external service is involved.
            pass

        def can_read(self, timeout=0):
            return False

        def disconnect(self, *args, **kwargs):
            state.disconnects += 1

        def send_command(self, *args, **kwargs):
            command = str(args[0]).upper()
            state.commands[command] += 1
            if command == "PING":
                self.response = "PONG"
            elif command == "BRPOPLPUSH":
                source, target = state.lists[args[1]], state.lists[args[2]]
                self.response = source.pop() if source else None
                if self.response is not None:
                    target.insert(0, self.response)
                    state.mutations += 1
            elif command == "LPUSH":
                target = state.lists.setdefault(args[1], [])
                target.insert(0, args[2])
                state.mutations += 1
                self.response = len(target)
            elif command == "LREM":
                target = state.lists[args[1]]
                self.response = int(args[3] in target)
                if self.response:
                    target.remove(args[3])
                    state.mutations += 1
            elif command == "EVAL":
                # Model a non-idempotent script's effect, not Lua execution.
                state.mutations += 1
                self.response = state.mutations
            elif command == "HGETALL":
                self.response = ["field", "value"]
            else:
                raise AssertionError(f"Unexpected transport command: {command}")
            self.lose_reply = (
                command == state.fail_command and state.commands[command] == 1
            )

        def read_response(self, **kwargs):
            if self.lose_reply:
                raise state.error_type("synthetic reply lost after server commit")
            return self.response

    from_url = redis.ConnectionPool.from_url

    def pool_with_wire_transport(url, **kwargs):
        return from_url(url, connection_class=WireConnection, **kwargs)

    monkeypatch.setattr(redis.ConnectionPool, "from_url", pool_with_wire_transport)
    monkeypatch.setenv("REDIS_URL", "redis://redis.invalid:6379/0")
    monkeypatch.setattr(redis_client, "_redis_client", None)

    # Fail immediately if a future transport change accidentally tries networking.
    def reject_network(*args, **kwargs):
        raise AssertionError("Redis policy tests must not open network sockets")

    monkeypatch.setattr(redis.Connection, "_connect", reject_network)
    yield state
    if redis_client._redis_client is not None:
        redis_client._redis_client.close()
        redis_client._redis_client.connection_pool.disconnect()


def test_shared_client_preserves_resp2_text_and_legacy_mapping_shapes(transport):
    client = redis_client.get_redis_client()
    assert isinstance(client, redis.Redis)
    assert client is redis_client.get_redis_client()
    assert transport.commands["PING"] == 1
    assert isinstance(client.get_retry(), Retry)
    assert client.get_retry().get_retries() == 0
    connection = transport.connections[0]
    assert connection.protocol == 2
    assert connection.legacy_responses is True
    assert connection.socket_connect_timeout == 3
    assert connection.socket_timeout == 6
    assert connection.encoder.decode_responses is True
    assert connection.encoder.decode(b"payload") == "payload"
    assert client.hgetall("existing-hash") == {"field": "value"}


@pytest.mark.parametrize(
    "error_type", [redis.exceptions.TimeoutError, redis.exceptions.ConnectionError]
)
@pytest.mark.parametrize("url_options", ["", "?retry_on_timeout=True"])
def test_lost_queue_claim_reply_never_claims_a_second_job(
    transport, error_type, url_options, monkeypatch
):
    monkeypatch.setenv("REDIS_URL", f"redis://redis.invalid:6379/0{url_options}")
    first = '{"action_id": 101, "attempt": 1}'
    second = '{"action_id": 102, "attempt": 1}'
    transport.lists[QUEUE_KEY] = [second, first]
    transport.fail_command = "BRPOPLPUSH"
    transport.error_type = error_type
    worker = ActionQueueWorker(redis_client.get_redis_client())

    assert worker.dequeue() is None
    assert transport.commands["BRPOPLPUSH"] == 1
    assert transport.mutations == 1
    assert transport.lists[PROCESSING_KEY] == [first]
    assert transport.lists[QUEUE_KEY] == [second]


@pytest.mark.parametrize("command", ["LPUSH", "LREM", "EVAL"])
@pytest.mark.parametrize(
    "error_type", [redis.exceptions.TimeoutError, redis.exceptions.ConnectionError]
)
def test_lost_mutation_reply_is_surfaced_without_replay(
    transport, command, error_type
):
    client = redis_client.get_redis_client()
    transport.fail_command = command
    transport.error_type = error_type
    transport.lists[PROCESSING_KEY] = ["same-payload", "same-payload"]
    arguments = {
        "LPUSH": (QUEUE_KEY, "payload"),
        "LREM": (PROCESSING_KEY, 1, "same-payload"),
        "EVAL": ("return redis.call('INCR', KEYS[1])", 1, "counter"),
    }

    with pytest.raises(error_type, match="reply lost after server commit"):
        client.execute_command(command, *arguments[command])
    assert transport.commands[command] == 1
    assert transport.mutations == 1
    assert transport.disconnects >= 1


def test_transport_control_exposes_replay_when_sdk_retries_are_enabled(transport):
    """Prove the lost-reply transport does not itself suppress SDK replays."""
    client = redis_client.get_redis_client()
    client.set_retry(Retry(NoBackoff(), 1))
    transport.fail_command = "LPUSH"
    assert client.lpush(QUEUE_KEY, "payload") == 2
    assert transport.commands["LPUSH"] == 2
    assert transport.mutations == 2
    assert transport.lists[QUEUE_KEY] == ["payload", "payload"]


def test_healthy_queue_claim_retains_raw_text_for_acknowledgement(transport):
    raw = '{"action_id": 101, "attempt": 1}'
    transport.lists[QUEUE_KEY] = [raw]
    worker = ActionQueueWorker(redis_client.get_redis_client())
    payload = worker.dequeue()
    assert payload == {"action_id": 101, "attempt": 1}
    assert payload.raw == raw
    assert worker.acknowledge(payload) is True
    assert transport.lists[PROCESSING_KEY] == []


@pytest.mark.parametrize(
    "error_type", [redis.exceptions.TimeoutError, redis.exceptions.ConnectionError]
)
def test_lost_initial_ping_reply_does_not_cache_or_retry_client(transport, error_type):
    transport.fail_command = "PING"
    transport.error_type = error_type
    assert redis_client.get_redis_client() is None
    assert redis_client._redis_client is None
    assert transport.commands["PING"] == 1


def test_absent_redis_url_creates_no_connection(transport, monkeypatch):
    monkeypatch.delenv("REDIS_URL")
    assert redis_client.get_redis_client() is None
    assert transport.connections == []


@pytest.fixture
def policy_url(monkeypatch):
    """Inspect real SDK effective configuration, without sending even PING."""
    state = SimpleNamespace(pings=0)
    monkeypatch.setattr(redis_client, "_redis_client", None)

    def ping(_client):
        state.pings += 1
        return True

    def reject_network(*_args, **_kwargs):
        raise AssertionError("URL policy tests must not open network sockets")

    monkeypatch.setattr(redis.Redis, "ping", ping)
    monkeypatch.setattr(redis.Connection, "_connect", reject_network)
    yield state
    if redis_client._redis_client is not None:
        redis_client._redis_client.close()
        redis_client._redis_client.connection_pool.disconnect()


@pytest.mark.parametrize("query", [
    "protocol=3",
    "legacy_responses=False",
    "decode_responses=False",
    "socket_timeout=600",
    "socket_connect_timeout=600",
    "socket_timeout=0",
    "socket_connect_timeout=0",
    "socket_timeout=None",
    "socket_connect_timeout=None",
    "socket_timeout=nan",
    "socket_connect_timeout=inf",
    "retry=None",
])
def test_policy_url_conflicts_fail_before_ping_without_logging_credentials(
    policy_url, monkeypatch, caplog, query,
):
    url = f"rediss://synthetic-user:synthetic-password@redis.invalid:6380/4?{query}"
    monkeypatch.setenv("REDIS_URL", url)
    assert redis_client.get_redis_client() is None
    assert redis_client._redis_client is None
    assert policy_url.pings == 0
    assert "synthetic-password" not in caplog.text
    assert "synthetic-user" not in caplog.text
    assert "redis.invalid" not in caplog.text
    assert url not in caplog.text


@pytest.mark.parametrize("url", [
    "redis://synthetic-user:synthetic-password@redis.invalid:6381/7",
    "rediss://synthetic-user:synthetic-password@redis.invalid:6381/7?ssl_cert_reqs=required&ssl_check_hostname=True",
    "rediss://synthetic-user:synthetic-password@redis.invalid:6381/7?protocol=2&legacy_responses=True&decode_responses=True&socket_timeout=6&socket_connect_timeout=3",
    "redis://synthetic-user:synthetic-password@redis.invalid:6381/7?protocol=2&legacy_responses=yes&decode_responses=yes&retry_on_timeout=True",
])
def test_policy_url_preserves_safe_identical_settings_and_tls_auth_db_routing(
    policy_url, monkeypatch, url,
):
    monkeypatch.setenv("REDIS_URL", url)
    client = redis_client.get_redis_client()
    assert client is not None
    assert policy_url.pings == 1
    assert client is redis_client.get_redis_client()
    assert policy_url.pings == 1
    pool = client.connection_pool
    config = pool.connection_kwargs
    assert config["host"] == "redis.invalid"
    assert config["port"] == 6381
    assert config["db"] == 7
    assert config["username"] == "synthetic-user"
    assert config["password"] == "synthetic-password"
    assert config["protocol"] == 2
    assert config["legacy_responses"] is True
    assert config["socket_timeout"] == 6
    assert config["socket_connect_timeout"] == 3
    assert client.get_retry().get_retries() == 0
    if url.startswith("rediss:"):
        assert pool.connection_class is redis.SSLConnection
    else:
        assert pool.connection_class is redis.Connection
    if "ssl_cert_reqs" in url:
        assert config["ssl_cert_reqs"] == "required"
        assert config["ssl_check_hostname"] is True


def test_policy_url_does_not_publish_client_until_ping_succeeds(
    policy_url, monkeypatch,
):
    monkeypatch.setenv("REDIS_URL", "redis://redis.invalid:6379/0")

    def ping(_client):
        assert redis_client._redis_client is None
        return True

    monkeypatch.setattr(redis.Redis, "ping", ping)
    assert redis_client.get_redis_client() is not None
