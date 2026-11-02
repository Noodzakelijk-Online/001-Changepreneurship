import base64
import builtins
import smtplib
import socket
import threading
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from src.models import external_connection
from src.models.assessment import User, UserSession, db
from src.models.data_consent_log import (
    CATEGORY_ACCOUNT_CONN,
    CATEGORY_OUTREACH,
    record_consent,
)
from src.models.email_send_log import EmailSendLog
from src.models.external_connection import (
    PERM_DRAFT,
    PERM_SEND,
    STATUS_ACTIVE,
    ExternalConnection,
)
from src.models.user_action import UserAction
from src.routes import safety as safety_routes
from src.services import email_smtp_executor as smtp_executor_module
from src.services.email_smtp_executor import (
    EmailSmtpExecutor,
    validate_smtp_destination,
    validate_smtp_destination_with_deadline,
)
from tests.smtp_process_target import (
    exit_smtp_process,
    report_smtp_process,
    stall_smtp_process,
    stall_smtp_resolver_process,
    stall_smtp_setup_resolver_process,
)

TEST_FERNET_KEY = base64.urlsafe_b64encode(bytes(range(32))).decode("ascii")


def _use_inline_smtp_protocol(monkeypatch):
    """Keep protocol unit tests in-process while production always uses spawn."""

    def run_inline(delivery, timeout):
        data_started = False

        def mark_data_started():
            nonlocal data_started
            data_started = True

        try:
            smtp_executor_module._run_smtp_protocol(
                delivery,
                timeout,
                mark_data_started,
            )
        except Exception as exc:
            raise smtp_executor_module._SmtpDeliveryFailure(
                smtp_executor_module._smtp_failure_code(exc),
                type(exc).__name__,
                smtp_executor_module._smtp_failure_proves_not_accepted(exc),
                data_started,
            ) from None

    monkeypatch.setattr(
        smtp_executor_module,
        "_run_smtp_delivery_with_deadline",
        run_inline,
    )


def _forbid_smtp_delivery(monkeypatch):
    monkeypatch.setattr(
        smtp_executor_module,
        "_run_smtp_delivery_with_deadline",
        lambda *_args, **_kwargs: pytest.fail("SMTP must not be contacted"),
    )


def _grant_smtp_consents(user_id):
    record_consent(user_id, CATEGORY_ACCOUNT_CONN, True)
    record_consent(user_id, CATEGORY_OUTREACH, True)


def _authenticated_connection_owner():
    user = User(
        username="smtp-connection-owner",
        email="smtp-connection-owner@example.test",
        password_hash="hashed",
    )
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(
        user_id=user.id,
        session_token="smtp-connection-owner-token",
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    _grant_smtp_consents(user.id)
    db.session.commit()
    return user, {"Authorization": "Bearer smtp-connection-owner-token"}


def _safe_dns_answer(_host, port, **_kwargs):
    return [
        (
            socket.AF_INET,
            socket.SOCK_STREAM,
            socket.IPPROTO_TCP,
            "",
            ("8.8.8.8", port),
        ),
    ]


def _use_inline_smtp_setup_resolution(monkeypatch):
    """Keep DNS-answer unit tests in-process; production always uses spawn."""

    def resolve_inline(host, port):
        normalized_host, normalized_port, _addresses = (
            validate_smtp_destination(host, port)
        )
        return normalized_host, normalized_port

    monkeypatch.setattr(
        safety_routes,
        "validate_smtp_destination_with_deadline",
        resolve_inline,
    )


def test_production_refuses_plaintext_external_connection_tokens(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    real_import = builtins.__import__

    def missing_cryptography(name, *args, **kwargs):
        if name.startswith('cryptography'):
            raise ImportError('simulated missing cryptography')
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', missing_cryptography)

    with pytest.raises(RuntimeError, match='cryptography must be installed'):
        external_connection._get_fernet()


@pytest.mark.parametrize(
    "host",
    (
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "224.0.0.1",
        "0.0.0.0",
        "240.0.0.1",
        "::1",
        "fe80::1",
        "fc00::1",
        "ff02::1",
        "::",
        "::ffff:127.0.0.1",
        "2002:0808:0808::1",
        "localhost",
        "http://smtp.example.com",
        None,
        587,
        ["smtp.example.com"],
    ),
)
def test_smtp_destination_rejects_non_public_and_ambiguous_literals(host):
    with pytest.raises((TypeError, ValueError)):
        validate_smtp_destination(host, 587)


@pytest.mark.parametrize(
    "port",
    (0, 25, 80, 443, 2525, 65535, "587", True),
)
def test_smtp_destination_rejects_non_submission_ports(port):
    with pytest.raises(ValueError):
        validate_smtp_destination("8.8.8.8", port)


@pytest.mark.parametrize(
    "answer",
    (
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "224.0.0.1",
        "::1",
        "fe80::1",
        "fc00::1",
        "ff02::1",
    ),
)
def test_smtp_destination_rejects_hostname_with_any_unsafe_dns_answer(
    answer,
    monkeypatch,
):
    family = socket.AF_INET6 if ":" in answer else socket.AF_INET
    sockaddr = (answer, 587, 0, 0) if family == socket.AF_INET6 else (answer, 587)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (family, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", sockaddr)
        ],
    )

    with pytest.raises(ValueError, match="non-public"):
        validate_smtp_destination("smtp.safe-looking.example", 587)


def test_smtp_destination_rejects_mixed_public_and_private_dns_answers(monkeypatch):
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("8.8.8.8", 587),
            ),
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("127.0.0.1", 587),
            ),
        ],
    )

    with pytest.raises(ValueError, match="non-public"):
        validate_smtp_destination("smtp.safe-looking.example", 587)


def test_smtp_destination_normalizes_safe_public_host_and_addresses(monkeypatch):
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("8.8.8.8", 465),
            ),
            (
                socket.AF_INET6,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("2606:4700:4700::1111", 465, 0, 0),
            ),
        ],
    )

    assert validate_smtp_destination("SMTP.Example.COM.", 465) == (
        "smtp.example.com",
        465,
        ("8.8.8.8", "2606:4700:4700::1111"),
    )


def test_smtp_destination_rejects_more_addresses_than_can_be_attempted(
    monkeypatch,
):
    public_addresses = (
        "1.1.1.1",
        "1.0.0.1",
        "8.8.8.8",
        "8.8.4.4",
        "9.9.9.9",
        "149.112.112.112",
        "208.67.222.222",
        "208.67.220.220",
        "64.6.64.6",
    )
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                (address, 587),
            )
            for address in public_addresses
        ],
    )

    with pytest.raises(ValueError, match="too many public addresses"):
        validate_smtp_destination("smtp.many-addresses.example", 587)


@pytest.mark.parametrize("port", (465, 587))
@pytest.mark.parametrize(
    ("local_address", "expected_greeting"),
    (("192.0.2.20", "[192.0.2.20]"), ("2001:db8::20", "[IPv6:2001:db8::20]")),
)
def test_smtp_constructor_never_resolves_local_hostname(
    port, local_address, expected_greeting, monkeypatch,
):
    def forbidden_local_dns(*_args, **_kwargs):
        pytest.fail("SMTP initialization must not resolve the worker hostname")

    monkeypatch.setattr(socket, "getfqdn", forbidden_local_dns)
    monkeypatch.setattr(socket, "gethostbyname", forbidden_local_dns)
    client_type = smtplib.SMTP_SSL if port == 465 else smtplib.SMTP

    def connect_numeric(self, address, connected_port):
        assert address == "8.8.8.8" and connected_port == port
        self.sock = SimpleNamespace(
            getsockname=lambda: (local_address, 43210), close=lambda: None,
        )
        return 220, b"ready"

    monkeypatch.setattr(client_type, "connect", connect_numeric)
    server, context = smtp_executor_module._connect_pinned_smtp(
        "smtp.example.test", port, ("8.8.8.8",), timeout=1,
    )
    try:
        assert server.local_hostname == expected_greeting
        assert server._host == "smtp.example.test"
        assert context.check_hostname is True
    finally:
        server.close()


def test_smtp_connection_attempts_share_one_total_deadline(monkeypatch):
    constructor_timeouts = []
    clock = iter((0.0, 0.0, 4.0, 9.5, 10.0))

    class AlwaysTimingOutSmtp:
        def __init__(self, *args, **kwargs):
            assert args == ()
            constructor_timeouts.append(kwargs["timeout"])

        def connect(self, _address, _port):
            raise TimeoutError("simulated address timeout")

        def close(self):
            pass

    monkeypatch.setattr(smtp_executor_module, "monotonic", lambda: next(clock))
    monkeypatch.setattr(
        smtp_executor_module.smtplib,
        "SMTP",
        AlwaysTimingOutSmtp,
    )

    with pytest.raises(TimeoutError, match="deadline exceeded"):
        smtp_executor_module._connect_pinned_smtp(
            "smtp.example.test",
            587,
            ("1.1.1.1", "8.8.8.8", "9.9.9.9"),
            timeout=10,
        )

    assert constructor_timeouts == pytest.approx((10.0, 6.0, 0.5))


def test_smtp_connection_rechecks_absolute_deadline_after_connect(monkeypatch):
    closed_servers = []
    clock = iter((0.0, 0.0, 10.0, 10.0))

    class ConnectedSmtp:
        def __init__(self, *args, **kwargs):
            assert args == ()
            assert kwargs["timeout"] > 0

        def connect(self, _address, _port):
            return 220, b"ready"

        def close(self):
            closed_servers.append(self)

    monkeypatch.setattr(smtp_executor_module, "monotonic", lambda: next(clock))
    monkeypatch.setattr(
        smtp_executor_module.smtplib,
        "SMTP",
        ConnectedSmtp,
    )

    with pytest.raises(TimeoutError, match="deadline exceeded"):
        smtp_executor_module._connect_pinned_smtp(
            "smtp.example.test",
            587,
            ("8.8.8.8",),
            deadline=10.0,
        )

    assert len(closed_servers) == 1


def test_smtp_protocol_operations_use_only_remaining_absolute_budget(monkeypatch):
    applied_timeouts = []
    operations = []
    clock = iter((2.0, 6.5, 10.0))

    class RecordingSocket:
        def settimeout(self, timeout):
            applied_timeouts.append(timeout)

    class ConnectedSmtp:
        sock = RecordingSocket()

    monkeypatch.setattr(smtp_executor_module, "monotonic", lambda: next(clock))

    smtp_executor_module._smtp_operation(
        ConnectedSmtp(),
        10.0,
        lambda: operations.append("ehlo"),
    )
    smtp_executor_module._smtp_operation(
        ConnectedSmtp(),
        10.0,
        lambda: operations.append("login"),
    )
    with pytest.raises(TimeoutError, match="delivery deadline exceeded"):
        smtp_executor_module._smtp_operation(
            ConnectedSmtp(),
            10.0,
            lambda: operations.append("sendmail"),
            on_start=lambda: operations.append("data-started"),
        )

    assert applied_timeouts == pytest.approx((8.0, 3.5))
    assert operations == ["ehlo", "login"]


@pytest.mark.parametrize("stage", ("tls_handshake", "data_write"))
def test_isolated_smtp_process_enforces_wall_clock_cutoff_for_any_blocking_stage(
    stage,
):
    timeout = 1.5
    started_at = time.monotonic()

    with pytest.raises(
        smtp_executor_module._SmtpDeliveryFailure,
    ) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline(
            stage,
            timeout,
            process_target=stall_smtp_process,
        )

    elapsed = time.monotonic() - started_at
    assert elapsed < timeout + 2.0
    assert raised.value.error_code == "SMTP_DELIVERY_TIMEOUT"
    # A forced stop cannot safely inspect a possibly poisoned Event lock.
    # Even a pre-DATA stall must remain unknown rather than authorize retry.
    assert raised.value.data_started is True
    assert raised.value.proves_not_accepted is False


def test_isolated_smtp_process_includes_dns_resolution_in_wall_clock_cutoff():
    timeout = 1.5
    delivery = (
        "smtp.example.test",
        587,
        (),
        "sender@example.test",
        "sender@example.test",
        "recipient@example.test",
        "test-password",
        "Subject: Test\n\nBody",
    )
    started_at = time.monotonic()

    with pytest.raises(
        smtp_executor_module._SmtpDeliveryFailure,
    ) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline(
            delivery,
            timeout,
            process_target=stall_smtp_resolver_process,
        )

    elapsed = time.monotonic() - started_at
    assert elapsed < timeout + 2.0
    assert raised.value.error_code == "SMTP_DELIVERY_TIMEOUT"
    assert raised.value.data_started is True
    assert raised.value.proves_not_accepted is False


def test_isolated_smtp_setup_validation_returns_normalized_public_literal():
    assert validate_smtp_destination_with_deadline(
        "8.8.8.8",
        465,
        timeout=5.0,
    ) == ("8.8.8.8", 465)


def test_isolated_smtp_process_cuts_off_real_makefile_slow_drip():
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5)
    accepted = threading.Event()
    stop = threading.Event()
    drips = []

    def slow_drip():
        try:
            connection, _address = listener.accept()
            accepted.set()
            with connection:
                while not stop.wait(0.02):
                    connection.sendall(b"2")
                    drips.append(True)
        except OSError:
            pass

    server_thread = threading.Thread(target=slow_drip, daemon=True)
    server_thread.start()
    port = listener.getsockname()[1]
    delivery = (
        "localhost",
        port,
        ("127.0.0.1",),
        "sender@example.test",
        "sender@example.test",
        "recipient@example.test",
        "test-password",
        "Subject: Test\n\nBody",
    )
    timeout = 5.0
    started_at = time.monotonic()
    try:
        with pytest.raises(
            smtp_executor_module._SmtpDeliveryFailure,
        ) as raised:
            smtp_executor_module._run_smtp_delivery_with_deadline(
                delivery,
                timeout,
            )
    finally:
        stop.set()
        listener.close()
        server_thread.join(timeout=2)

    elapsed = time.monotonic() - started_at
    assert accepted.is_set(), (
        raised.value.error_code,
        raised.value.error_type,
        elapsed,
    )
    assert len(drips) >= 2
    assert elapsed < timeout + 2.0
    assert raised.value.error_code == "SMTP_DELIVERY_TIMEOUT"
    assert raised.value.data_started is True
    assert raised.value.proves_not_accepted is False


@pytest.mark.parametrize(
    ("instruction", "expected_failure"),
    (
        (
            {
                "data_started": True,
                "result": ("SENT",),
            },
            None,
        ),
        (
            {
                "data_started": False,
                "result": (
                    "FAILED",
                    "SMTP_CONNECTION_FAILED",
                    "OSError",
                    False,
                ),
            },
            ("SMTP_CONNECTION_FAILED", "OSError", False, False),
        ),
        (
            {
                "data_started": True,
                "result": (
                    "FAILED",
                    "SMTP_DELIVERY_FAILED",
                    "SMTPDataError",
                    True,
                ),
            },
            ("SMTP_DELIVERY_FAILED", "SMTPDataError", True, True),
        ),
        (
            {
                "data_started": True,
                "result": (
                    "FAILED",
                    "SMTP_DELIVERY_FAILED",
                    "SMTPDataError",
                    False,
                ),
            },
            ("SMTP_DELIVERY_FAILED", "SMTPDataError", False, True),
        ),
    ),
)
def test_isolated_smtp_process_round_trips_bounded_delivery_result(
    instruction,
    expected_failure,
):
    if expected_failure is None:
        assert (
            smtp_executor_module._run_smtp_delivery_with_deadline(
                instruction,
                5.0,
                process_target=report_smtp_process,
            )
            is None
        )
        return

    with pytest.raises(
        smtp_executor_module._SmtpDeliveryFailure,
    ) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline(
            instruction,
            5.0,
            process_target=report_smtp_process,
        )

    assert (
        raised.value.error_code,
        raised.value.error_type,
        raised.value.proves_not_accepted,
        raised.value.data_started,
    ) == expected_failure


@pytest.mark.parametrize("stage", ("tls_handshake", "data_write"))
def test_isolated_smtp_process_exit_without_result_is_conservative(
    stage,
):
    with pytest.raises(
        smtp_executor_module._SmtpDeliveryFailure,
    ) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline(
            stage,
            5.0,
            process_target=exit_smtp_process,
        )

    assert raised.value.error_code == "SMTP_DELIVERY_FAILED"
    assert raised.value.error_type == "ChildProcessError"
    assert raised.value.proves_not_accepted is False
    # Without a valid completion message there is no safe shared-lock read.
    assert raised.value.data_started is True


@pytest.mark.parametrize("event_readable", (True, False))
def test_isolated_smtp_process_management_error_preserves_data_state(
    monkeypatch,
    event_readable,
):
    class DataStarted:
        @staticmethod
        def is_set():
            if not event_readable:
                raise OSError("simulated shared-event failure")
            return True

    class ResultReceiver:
        @staticmethod
        def poll():
            raise OSError("simulated result-pipe failure")

        @staticmethod
        def close():
            pass

    class ResultSender:
        @staticmethod
        def close():
            pass

    class FinishedProcess:
        @staticmethod
        def start():
            pass

        @staticmethod
        def join(_timeout=None):
            pass

        @staticmethod
        def is_alive():
            return False

        @staticmethod
        def close():
            pass

    class ProcessContext:
        @staticmethod
        def Event():
            return DataStarted()

        @staticmethod
        def Pipe(duplex):
            assert duplex is False
            return ResultReceiver(), ResultSender()

        @staticmethod
        def Process(**_kwargs):
            return FinishedProcess()

    monkeypatch.setattr(
        smtp_executor_module,
        "_smtp_process_context",
        ProcessContext,
    )

    with pytest.raises(
        smtp_executor_module._SmtpDeliveryFailure,
    ) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline(
            "delivery",
            5.0,
        )

    assert raised.value.error_code == "SMTP_DELIVERY_FAILED"
    assert raised.value.error_type == "ChildProcessError"
    assert raised.value.proves_not_accepted is False
    assert raised.value.data_started is True


def test_smtp_process_start_error_cleans_up_partially_started_child(
    monkeypatch,
):
    class DataNotStarted:
        @staticmethod
        def is_set():
            return False

    class PipeEnd:
        @staticmethod
        def close():
            pass

    class PartiallyStartedProcess:
        alive = False
        killed = False
        joined = False
        closed = False

        def start(self):
            self.alive = True
            raise OSError("simulated partial process start")

        def is_alive(self):
            return self.alive

        def kill(self):
            self.killed = True
            self.alive = False

        def join(self, timeout=None):
            assert timeout is not None and 0 <= timeout <= 1.0
            self.joined = True

        def close(self):
            self.closed = True

    process = PartiallyStartedProcess()

    class ProcessContext:
        @staticmethod
        def Event():
            return DataNotStarted()

        @staticmethod
        def Pipe(duplex):
            assert duplex is False
            return PipeEnd(), PipeEnd()

        @staticmethod
        def Process(**_kwargs):
            return process

    monkeypatch.setattr(
        smtp_executor_module,
        "_smtp_process_context",
        ProcessContext,
    )

    with pytest.raises(
        smtp_executor_module._SmtpDeliveryFailure,
    ) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline(
            "delivery",
            5.0,
        )

    assert raised.value.error_code == "SMTP_DELIVERY_FAILED"
    assert raised.value.error_type == "OSError"
    assert raised.value.proves_not_accepted is False
    assert raised.value.data_started is True
    assert process.killed is True
    assert process.joined is True
    assert process.closed is True


def test_smtp_process_kill_tolerates_concurrent_child_exit():
    class ExitedDuringKillProcess:
        alive = True
        joined = False

        def kill(self):
            self.alive = False
            raise ProcessLookupError("child exited before kill")

        def is_alive(self):
            return self.alive

        def join(self, timeout=None):
            assert timeout is not None and 0 <= timeout <= 1.0
            self.joined = True

    process = ExitedDuringKillProcess()

    smtp_executor_module._kill_and_join_smtp_process(process)

    assert process.joined is True


def test_smtp_termination_wait_is_bounded_when_child_ignores_kill(monkeypatch):
    waits = []
    monkeypatch.setattr(smtp_executor_module, "monotonic", lambda: 10.0)

    class UnresponsiveProcess:
        @staticmethod
        def kill():
            pass

        @staticmethod
        def is_alive():
            return True

        @staticmethod
        def join(timeout=None):
            assert timeout is not None, "SMTP cleanup must never join indefinitely"
            assert 0 <= timeout <= 1.0
            waits.append(timeout)

    with pytest.raises(RuntimeError, match="termination"):
        smtp_executor_module._kill_and_join_smtp_process(UnresponsiveProcess())
    assert waits == [1.0]


@pytest.mark.parametrize("partial_start", [False, True])
def test_smtp_uncertain_termination_shares_one_cleanup_budget_and_blocks_retry(
    monkeypatch, partial_start,
):
    clock = [0.0]
    waits = []
    pipes = []
    monkeypatch.setattr(smtp_executor_module, "monotonic", lambda: clock[0])

    class PipeEnd:
        closed = False

        def close(self):
            self.closed = True

    class UnresponsiveProcess:
        kills = 0

        def start(self):
            if partial_start:
                clock[0] += 0.25
                raise OSError("synthetic partial start")

        @staticmethod
        def is_alive():
            return True

        @staticmethod
        def join(timeout=None):
            assert timeout is not None, "SMTP cleanup must never join indefinitely"
            assert timeout >= 0
            waits.append(timeout)
            clock[0] += timeout

        def kill(self):
            self.kills += 1

        @staticmethod
        def close():
            pytest.fail("Do not close resources for a child that may still run")

    process = UnresponsiveProcess()

    class ProcessContext:
        @staticmethod
        def Event():
            return SimpleNamespace(is_set=lambda: False)

        @staticmethod
        def Pipe(duplex):
            assert duplex is False
            pipes.extend([PipeEnd(), PipeEnd()])
            return tuple(pipes)

        @staticmethod
        def Process(**_kwargs):
            return process

    monkeypatch.setattr(smtp_executor_module, "_smtp_process_context", ProcessContext)
    with pytest.raises(smtp_executor_module._SmtpDeliveryFailure) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline("synthetic delivery", 5.0)
    cleanup_waits = waits if partial_start else waits[1:]
    assert sum(cleanup_waits) <= 1.0
    assert cleanup_waits == ([1.0] if partial_start else [1.0, 0.0])
    assert process.kills == (1 if partial_start else 2)
    assert all(pipe.closed for pipe in pipes)
    assert raised.value.error_code == ("SMTP_DELIVERY_FAILED" if partial_start else "SMTP_DELIVERY_TIMEOUT")
    assert raised.value.proves_not_accepted is False
    assert raised.value.data_started is True


@pytest.mark.parametrize("kill_error", (OSError, ValueError))
def test_smtp_termination_preserves_kill_error_when_child_is_still_alive(kill_error):
    def refused_kill():
        raise kill_error("synthetic kill failure")

    def forbidden_join(*_args):
        pytest.fail("Do not join as though an unsuccessful kill confirmed exit")

    process = SimpleNamespace(kill=refused_kill, is_alive=lambda: True, join=forbidden_join)
    with pytest.raises(kill_error, match="synthetic kill failure"):
        smtp_executor_module._kill_and_join_smtp_process(process)


@pytest.mark.parametrize("event_error", (OSError, ValueError))
def test_smtp_valid_result_with_unreadable_event_preserves_uncertainty(monkeypatch, event_error):
    def unreadable_event():
        raise event_error("synthetic Event read failure")

    context = SimpleNamespace(
        Event=lambda: SimpleNamespace(is_set=unreadable_event),
        Pipe=lambda **_kwargs: (
            SimpleNamespace(
                poll=lambda: True,
                recv=lambda: ("FAILED", "SMTP_DELIVERY_FAILED", "OSError", False),
                close=lambda: None,
            ),
            SimpleNamespace(close=lambda: None),
        ),
        Process=lambda **_kwargs: SimpleNamespace(
            start=lambda: None, join=lambda _timeout: None,
            is_alive=lambda: False, close=lambda: None,
        ),
    )
    monkeypatch.setattr(smtp_executor_module, "_smtp_process_context", lambda: context)
    with pytest.raises(smtp_executor_module._SmtpDeliveryFailure) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline("synthetic delivery", 5.0)
    assert raised.value.data_started is True
    assert raised.value.proves_not_accepted is False


@pytest.mark.parametrize("outcome", ["hard_stop", "no_result", "partial_start"])
def test_smtp_abnormal_termination_does_not_read_a_poisoned_shared_event(monkeypatch, outcome):
    class PoisonedEvent:
        @staticmethod
        def is_set():
            pytest.fail("An abnormally exited child may have left the Event lock held")

    class PipeEnd:
        @staticmethod
        def poll():
            return False

        @staticmethod
        def close():
            pass

    class ExitingProcess:
        alive = outcome != "no_result"

        def start(self):
            if outcome == "partial_start":
                raise OSError("synthetic partial start")

        def is_alive(self):
            return self.alive

        def kill(self):
            self.alive = False

        @staticmethod
        def join(timeout=None):
            pass

        @staticmethod
        def close():
            pass

    process = ExitingProcess()
    context = SimpleNamespace(Event=PoisonedEvent, Pipe=lambda **_kwargs: (PipeEnd(), PipeEnd()),
                              Process=lambda **_kwargs: process)
    monkeypatch.setattr(smtp_executor_module, "_smtp_process_context", lambda: context)
    with pytest.raises(smtp_executor_module._SmtpDeliveryFailure) as raised:
        smtp_executor_module._run_smtp_delivery_with_deadline("synthetic delivery", 5.0)
    assert raised.value.error_code == ("SMTP_DELIVERY_TIMEOUT" if outcome == "hard_stop" else "SMTP_DELIVERY_FAILED")
    assert raised.value.data_started is True
    assert raised.value.proves_not_accepted is False


def test_smtp_unconfirmed_termination_keeps_pending_receipt_and_blocks_duplicate(app, monkeypatch):
    clock = [0.0]
    starts = []
    monkeypatch.setattr(smtp_executor_module, "monotonic", lambda: clock[0])

    class UnresponsiveProcess:
        @staticmethod
        def start():
            starts.append(True)

        @staticmethod
        def is_alive():
            return True

        @staticmethod
        def join(timeout=None):
            assert timeout is not None
            clock[0] += timeout

        @staticmethod
        def kill():
            pass

        @staticmethod
        def close():
            pytest.fail("A possibly live child must not be closed")

    def forbidden_event_read():
        pytest.fail("An uncertain child may hold the Event lock")

    def forbidden_smtp(*_args, **_kwargs):
        pytest.fail("This fault-injection test must not contact an SMTP provider")

    context = SimpleNamespace(
        Event=lambda: SimpleNamespace(is_set=forbidden_event_read),
        Pipe=lambda **_kwargs: (
            SimpleNamespace(close=lambda: None), SimpleNamespace(close=lambda: None),
        ),
        Process=lambda **_kwargs: UnresponsiveProcess(),
    )
    monkeypatch.setattr(smtp_executor_module, "_smtp_process_context", lambda: context)
    monkeypatch.setattr(smtp_executor_module.socket, "getaddrinfo", _safe_dns_answer)
    monkeypatch.setattr(smtp_executor_module.smtplib, "SMTP", forbidden_smtp)
    monkeypatch.setattr(smtp_executor_module.smtplib, "SMTP_SSL", forbidden_smtp)
    monkeypatch.setattr(smtp_executor_module, "require_capability_enabled", lambda *_args: None)
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)

    with app.app_context():
        assert db.engine.url.database == ":memory:"
        user = User(username="smtp-uncertain-stop", email="uncertain@example.test", password_hash="hashed")
        db.session.add(user)
        db.session.flush()
        _grant_smtp_consents(user.id)
        connection = ExternalConnection(
            user_id=user.id, platform="EMAIL", connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND, smtp_host="smtp.example.test", smtp_port=587,
            smtp_username="sender@example.test",
        )
        connection.access_token = "synthetic-test-password"
        action = UserAction(
            user_id=user.id, action_type="SEND_OUTREACH", approval_status="EXECUTING",
            action_data={"recipient_email": "recipient@example.test", "subject": "Subject", "message_body": "Body"},
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        with pytest.raises(RuntimeError, match="SMTP_DELIVERY_TIMEOUT"):
            EmailSmtpExecutor().execute(action, user.id, connection_id=connection.id)
        attempt = EmailSendLog.query.filter_by(action_id=action.id).one()
        assert attempt.status == "PENDING"
        assert attempt.smtp_response == "SMTP_DELIVERY_TIMEOUT (TimeoutError)"

        with pytest.raises(RuntimeError, match="Email delivery is ambiguous"):
            EmailSmtpExecutor().execute(action, user.id, connection_id=connection.id)
        assert starts == [True]
        assert EmailSendLog.query.filter_by(action_id=action.id).one().status == "PENDING"


def test_smtp_process_payload_is_bounded_before_dispatch(monkeypatch):
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    connection = SimpleNamespace(
        smtp_host="smtp.example.test",
        smtp_port=587,
        smtp_username="sender@example.test",
        external_account_email="sender@example.test",
        access_token="x" * (
            smtp_executor_module.MAX_SMTP_CREDENTIAL_LENGTH + 1
        ),
    )

    with pytest.raises(RuntimeError, match="credential exceeds"):
        smtp_executor_module._prepare_smtp_delivery(
            connection,
            "recipient@example.test",
            "Subject",
            "Body",
        )

    connection.access_token = "test-password"
    with pytest.raises(RuntimeError, match="message exceeds"):
        smtp_executor_module._prepare_smtp_delivery(
            connection,
            "recipient@example.test",
            "Subject",
            "x" * (smtp_executor_module.MAX_SMTP_MESSAGE_BYTES + 1),
        )


def test_connection_creation_rejects_unsafe_smtp_destination_without_persisting(
    app,
    client,
    monkeypatch,
):
    _use_inline_smtp_setup_resolution(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("127.0.0.1", 587),
            )
        ],
    )
    with app.app_context():
        _user, headers = _authenticated_connection_owner()

    response = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "platform": "EMAIL",
            "smtp_host": "smtp.attacker.example",
            "smtp_port": 587,
            "smtp_username": "sender@example.test",
        },
    )

    assert response.status_code == 400
    assert response.json["error"] == (
        "SMTP destination must be a public hostname or IP address "
        "using port 465 or 587"
    )
    assert response.json["success"] is False
    with app.app_context():
        assert ExternalConnection.query.count() == 0


def test_connection_creation_bounds_non_returning_smtp_resolver(
    app,
    client,
    monkeypatch,
):
    timeout = 1.5

    def resolve_with_short_deadline(host, port):
        return validate_smtp_destination_with_deadline(
            host,
            port,
            timeout=timeout,
            process_target=stall_smtp_setup_resolver_process,
        )

    monkeypatch.setattr(
        safety_routes,
        "validate_smtp_destination_with_deadline",
        resolve_with_short_deadline,
    )
    with app.app_context():
        _user, headers = _authenticated_connection_owner()

    started_at = time.monotonic()
    response = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "platform": "EMAIL",
            "smtp_host": "smtp.stalled-resolver.example",
            "smtp_port": 587,
            "smtp_username": "sender@example.test",
            "external_account_email": "sender@example.test",
        },
    )
    elapsed = time.monotonic() - started_at

    assert elapsed < timeout + 2.0
    assert response.status_code == 400
    assert response.json == {
        "error": (
            "SMTP destination must be a public hostname or IP address "
            "using port 465 or 587"
        ),
        "success": False,
    }
    with app.app_context():
        assert ExternalConnection.query.count() == 0


def test_connection_creation_stores_only_normalized_safe_smtp_destination(
    app,
    client,
    monkeypatch,
):
    _use_inline_smtp_setup_resolution(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    with app.app_context():
        _user, headers = _authenticated_connection_owner()

    response = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "platform": "EMAIL",
            "smtp_host": "SMTP.Example.COM.",
            "smtp_port": 465,
            "smtp_username": "provider-login-123",
            "external_account_email": "sender@example.test",
        },
    )

    assert response.status_code == 201
    assert response.json["connection"]["smtp_host"] == "smtp.example.com"
    assert response.json["connection"]["smtp_port"] == 465
    assert response.json["connection"]["smtp_username"] == "provider-login-123"
    assert (
        response.json["connection"]["external_account_email"]
        == "sender@example.test"
    )


@pytest.mark.parametrize(
    "sender_address",
    (
        None,
        "Sender Name <sender@example.test>",
        "sender@example.test (comment)",
        "first@example.test,second@example.test",
        "séndér@example.test",
    ),
)
def test_new_smtp_connection_requires_one_explicit_ascii_sender_mailbox(
    app,
    client,
    monkeypatch,
    sender_address,
):
    _use_inline_smtp_setup_resolution(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    with app.app_context():
        _user, headers = _authenticated_connection_owner()

    response = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "platform": "EMAIL",
            "smtp_host": "smtp.example.test",
            "smtp_port": 587,
            "smtp_username": "opaque-provider-login",
            "external_account_email": sender_address,
        },
    )

    assert response.status_code == 400
    assert response.json["error"] == (
        "SMTP connections require external_account_email as one exact ASCII "
        "sender mailbox"
    )
    with app.app_context():
        assert ExternalConnection.query.count() == 0


@pytest.mark.parametrize("port", (465, 587))
def test_smtp_dispatch_pins_validated_ip_and_locks_fresh_connection(
    app,
    monkeypatch,
    port,
):
    _use_inline_smtp_protocol(monkeypatch)
    calls = []
    connection_lock_requests = []
    consent_lock_requests = []
    lock_order = []

    class RecordingSmtp:
        def __init__(self, *args, **kwargs):
            assert args == ()
            calls.append(("constructor", kwargs))

        def connect(self, address, connected_port):
            calls.append(("connect", address, connected_port, self._host))
            return 220, b"ready"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def close(self):
            calls.append(("close",))

        def ehlo(self):
            calls.append(("ehlo",))

        def has_extn(self, extension):
            return extension == "STARTTLS"

        def starttls(self, **_kwargs):
            calls.append(("starttls", self._host))

        def login(self, username, password):
            calls.append(("login", username, password))

        def mail(self, sender):
            calls.append(("mail", sender))
            return 250, b"sender accepted"

        def rcpt(self, recipient):
            calls.append(("rcpt", recipient))
            return 250, b"recipient accepted"

        def data(self, _message):
            calls.append(("data",))
            return 250, b"message accepted"

    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    monkeypatch.setattr(smtp_executor_module.smtplib, "SMTP", RecordingSmtp)
    monkeypatch.setattr(smtp_executor_module.smtplib, "SMTP_SSL", RecordingSmtp)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        query_type = type(ExternalConnection.query)
        original_with_for_update = query_type.with_for_update

        def track_send_boundary_locks(query, *args, **kwargs):
            if any(
                description.get("entity") is ExternalConnection
                for description in query.column_descriptions
            ):
                connection_lock_requests.append(True)
                lock_order.append("ExternalConnection")
            if any(
                description.get("entity") is User
                for description in query.column_descriptions
            ):
                consent_lock_requests.append(True)
                lock_order.append("User")
            if any(
                description.get("entity") is UserAction
                for description in query.column_descriptions
            ):
                lock_order.append("UserAction")
            return original_with_for_update(query, *args, **kwargs)

        user = User(
            username=f"smtp-pinned-{port}",
            email=f"smtp-pinned-{port}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.com",
            smtp_port=port,
            smtp_username="provider-login-123",
            external_account_email="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "مرحباً",
                "message_body": "رسالة آمنة",
            },
            audit_trail=[],
        )
        _grant_smtp_consents(user.id)
        db.session.add_all((connection, action))
        db.session.commit()
        monkeypatch.setattr(query_type, "with_for_update", track_send_boundary_locks)

        result = EmailSmtpExecutor().execute(
            action,
            user.id,
            connection_id=connection.id,
        )

        assert result["connection_id"] == connection.id
        assert connection_lock_requests == [True]
        assert consent_lock_requests == [True, True]
        assert lock_order == [
            "User",
            "UserAction",
            "User",
            "ExternalConnection",
        ]
        assert ("connect", "8.8.8.8", port, "smtp.example.com") in calls
        assert not any(
            call[0] == "connect" and call[1] == "smtp.example.com"
            for call in calls
        )
        assert (
            "login",
            "provider-login-123",
            "test-password",
        ) in calls
        assert ("mail", "sender@example.test") in calls
        assert ("rcpt", "recipient@example.test") in calls
        assert ("data",) in calls
        assert any(call[0] == "starttls" for call in calls) is (port == 587)
        assert EmailSendLog.query.filter_by(
            action_id=action.id,
            status="SENT",
        ).count() == 1


def test_dns_rebinding_is_rejected_inside_bounded_dispatch_before_smtp_contact(
    app,
    client,
    monkeypatch,
):
    _use_inline_smtp_setup_resolution(monkeypatch)
    answers = iter((
        [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("8.8.8.8", 587),
            ),
        ],
        [
            (
                socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                ("127.0.0.1", 587),
            ),
        ],
    ))
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        lambda *_args, **_kwargs: next(answers),
    )
    _use_inline_smtp_protocol(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user, headers = _authenticated_connection_owner()
        user_id = user.id

    created = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "platform": "EMAIL",
            "permission_level": "SEND",
            "smtp_host": "smtp.rebinding.example",
            "smtp_port": 587,
            "smtp_username": "provider-login-123",
            "external_account_email": "sender@example.test",
            "access_token": "test-password",
        },
    )
    assert created.status_code == 201

    with app.app_context():
        action = UserAction(
            user_id=user_id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add(action)
        db.session.commit()

        with pytest.raises(RuntimeError, match="SMTP_DELIVERY_FAILED"):
            EmailSmtpExecutor().execute(
                action,
                user_id,
                connection_id=created.json["connection"]["id"],
            )

        attempt = EmailSendLog.query.filter_by(action_id=action.id).one()
        assert attempt.status == "FAILED"
        assert attempt.smtp_response == "SMTP_DELIVERY_FAILED (ValueError)"


@pytest.mark.parametrize(
    "missing_category",
    (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH),
)
def test_smtp_dispatch_requires_both_active_consents_before_pending_receipt(
    app,
    monkeypatch,
    missing_category,
):
    _forbid_smtp_delivery(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user = User(
            username=f"smtp-missing-{missing_category.lower()}",
            email=f"smtp-missing-{missing_category.lower()}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        for category in (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH):
            if category != missing_category:
                record_consent(user.id, category, True)
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_username="sender@example.test",
            _encrypted_access_token="test-only",
        )
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        with pytest.raises(RuntimeError, match=missing_category):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 0


@pytest.mark.parametrize(
    "revoked_category",
    (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH),
)
def test_smtp_dispatch_rechecks_consent_after_pending_commit(
    app,
    monkeypatch,
    revoked_category,
):
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    _forbid_smtp_delivery(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user = User(
            username=f"smtp-revoked-{revoked_category.lower()}",
            email=f"smtp-revoked-{revoked_category.lower()}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        _grant_smtp_consents(user.id)
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_username="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        real_commit = db.session.commit
        commit_count = 0

        def commit_and_revoke_consent():
            nonlocal commit_count
            real_commit()
            commit_count += 1
            if commit_count == 1:
                record_consent(user.id, revoked_category, False)
                real_commit()

        monkeypatch.setattr(db.session, "commit", commit_and_revoke_consent)

        with pytest.raises(RuntimeError, match="SMTP_SECURITY_REQUIREMENT_FAILED"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        attempt = EmailSendLog.query.filter_by(action_id=action.id).one()
        assert attempt.status == "FAILED"
        assert attempt.smtp_response == "SMTP_SECURITY_REQUIREMENT_FAILED (RuntimeError)"


@pytest.mark.parametrize(
    "boundary_change",
    ("revoke", "downgrade_permission", "remove_credential"),
)
def test_dispatch_reacquires_authorization_and_credential_after_pending_commit(
    app,
    monkeypatch,
    boundary_change,
):
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    _forbid_smtp_delivery(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user = User(
            username=f"smtp-boundary-{boundary_change}",
            email=f"smtp-boundary-{boundary_change}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.com",
            smtp_port=587,
            smtp_username="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        _grant_smtp_consents(user.id)
        db.session.add_all((connection, action))
        db.session.commit()
        connection_id = connection.id

        real_commit = db.session.commit
        commit_count = 0

        def commit_and_change_connection():
            nonlocal commit_count
            real_commit()
            commit_count += 1
            if commit_count != 1:
                return
            current = db.session.get(ExternalConnection, connection_id)
            if boundary_change == "revoke":
                current.revoke()
            elif boundary_change == "downgrade_permission":
                current.permission_level = PERM_DRAFT
            else:
                current._encrypted_access_token = None
            real_commit()

        monkeypatch.setattr(db.session, "commit", commit_and_change_connection)

        with pytest.raises(RuntimeError, match="SMTP_SECURITY_REQUIREMENT_FAILED"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection_id,
            )

        attempt = EmailSendLog.query.filter_by(action_id=action.id).one()
        assert attempt.status == "FAILED"


def test_connection_revocation_requests_same_row_lock_as_dispatch(
    app,
    client,
    monkeypatch,
):
    lock_requests = []
    with app.app_context():
        user, headers = _authenticated_connection_owner()
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        )
        db.session.add(connection)
        db.session.commit()
        connection_id = connection.id
        query_type = type(ExternalConnection.query)
        original_with_for_update = query_type.with_for_update

        def track_connection_lock(query, *args, **kwargs):
            if any(
                description.get("entity") is ExternalConnection
                for description in query.column_descriptions
            ):
                lock_requests.append(True)
            return original_with_for_update(query, *args, **kwargs)

        monkeypatch.setattr(query_type, "with_for_update", track_connection_lock)

    response = client.post(
        f"/api/v1/connections/{connection_id}/revoke",
        headers=headers,
    )

    assert response.status_code == 200
    assert lock_requests == [True]


def test_connection_mutations_use_owner_then_connection_lock_order(
    app,
    client,
    monkeypatch,
):
    lock_order = []
    with app.app_context():
        _user, headers = _authenticated_connection_owner()
        active = ExternalConnection(
            user_id=_user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
        )
        revoked = ExternalConnection(
            user_id=_user.id,
            platform="EMAIL",
            connection_status="REVOKED",
            permission_level=PERM_SEND,
        )
        db.session.add_all((active, revoked))
        db.session.commit()
        active_id = active.id
        revoked_id = revoked.id
        query_type = type(ExternalConnection.query)
        original_with_for_update = query_type.with_for_update

        def track_lock_order(query, *args, **kwargs):
            for description in query.column_descriptions:
                entity = description.get("entity")
                if entity is User:
                    lock_order.append("User")
                elif entity is ExternalConnection:
                    lock_order.append("ExternalConnection")
            return original_with_for_update(query, *args, **kwargs)

        monkeypatch.setattr(query_type, "with_for_update", track_lock_order)

    created = client.post(
        "/api/v1/connections",
        headers=headers,
        json={"platform": "MICROMENTOR"},
    )
    assert created.status_code == 201
    assert lock_order == ["User"]

    lock_order.clear()
    revoked_response = client.post(
        f"/api/v1/connections/{active_id}/revoke",
        headers=headers,
    )
    assert revoked_response.status_code == 200
    assert lock_order == ["User", "ExternalConnection"]

    lock_order.clear()
    deleted = client.delete(
        f"/api/v1/connections/{revoked_id}",
        headers=headers,
    )
    assert deleted.status_code == 200
    assert lock_order == ["User", "ExternalConnection"]


@pytest.mark.parametrize(
    ("case_name", "data_outcome", "expected_status"),
    (
        (
            "recipient-refused",
            smtplib.SMTPRecipientsRefused(
                {"recipient@example.test": (550, b"rejected")}
            ),
            "FAILED",
        ),
        (
            "reply-554",
            (554, b"rejected"),
            "FAILED",
        ),
        (
            "reply-malformed",
            (-1, b"malformed reply"),
            "PENDING",
        ),
        (
            "disconnected",
            smtplib.SMTPServerDisconnected("connection lost"),
            "PENDING",
        ),
        (
            "os-error",
            OSError("connection lost"),
            "PENDING",
        ),
        (
            "timeout",
            TimeoutError("delivery deadline exceeded"),
            "PENDING",
        ),
    ),
)
def test_smtp_send_stage_preserves_only_genuinely_ambiguous_attempts(
    app,
    monkeypatch,
    case_name,
    data_outcome,
    expected_status,
):
    _use_inline_smtp_protocol(monkeypatch)

    class FailingSendSmtp:
        def __init__(self, *_args, **_kwargs):
            pass

        def connect(self, _address, _port):
            return 220, b"ready"

        def close(self):
            pass

        def ehlo(self):
            pass

        def has_extn(self, extension):
            return extension == "STARTTLS"

        def starttls(self, **_kwargs):
            pass

        def login(self, _username, _password):
            pass

        def mail(self, _sender):
            return 250, b"sender accepted"

        def rcpt(self, _recipient):
            return 250, b"recipient accepted"

        def data(self, _message):
            if isinstance(data_outcome, tuple):
                return data_outcome
            raise data_outcome

    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    monkeypatch.setattr(
        smtp_executor_module.smtplib,
        "SMTP",
        FailingSendSmtp,
    )
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user = User(
            username=f"smtp-outcome-{case_name}",
            email=f"smtp-outcome-{case_name}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        _grant_smtp_consents(user.id)
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        with pytest.raises(RuntimeError, match="Email delivery failed"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        attempt = EmailSendLog.query.filter_by(action_id=action.id).one()
        assert attempt.status == expected_status


@pytest.mark.parametrize(
    "failure_stage",
    ("ehlo", "login", "mail", "rcpt"),
)
def test_smtp_timeout_before_data_marks_attempt_failed_without_sending(
    app,
    monkeypatch,
    failure_stage,
):
    _use_inline_smtp_protocol(monkeypatch)
    data_calls = []

    class StalledProtocolSmtp:
        def __init__(self, *_args, **_kwargs):
            pass

        def connect(self, _address, _port):
            return 220, b"ready"

        def close(self):
            pass

        def ehlo(self):
            if failure_stage == "ehlo":
                raise TimeoutError("simulated EHLO stall")

        def has_extn(self, extension):
            return extension == "STARTTLS"

        def starttls(self, **_kwargs):
            pass

        def login(self, _username, _password):
            if failure_stage == "login":
                raise TimeoutError("simulated AUTH stall")

        def mail(self, _sender):
            if failure_stage == "mail":
                raise TimeoutError("simulated MAIL stall")
            return 250, b"sender accepted"

        def rcpt(self, _recipient):
            if failure_stage == "rcpt":
                raise TimeoutError("simulated RCPT stall")
            return 250, b"recipient accepted"

        def data(self, _message):
            data_calls.append(True)
            return 250, b"message accepted"

    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    monkeypatch.setattr(
        smtp_executor_module.smtplib,
        "SMTP",
        StalledProtocolSmtp,
    )
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )
    with app.app_context():
        user = User(
            username=f"smtp-timeout-{failure_stage}",
            email=f"smtp-timeout-{failure_stage}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        _grant_smtp_consents(user.id)
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        with pytest.raises(RuntimeError, match="SMTP_DELIVERY_TIMEOUT"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        attempt = EmailSendLog.query.filter_by(action_id=action.id).one()
        assert attempt.status == "FAILED"
        assert attempt.smtp_response == "SMTP_DELIVERY_TIMEOUT (TimeoutError)"
        assert data_calls == []


def test_smtp_header_validation_precedes_pending_receipt_and_provider_contact(
    app,
    monkeypatch,
):
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    _forbid_smtp_delivery(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user = User(
            username="smtp-invalid-header",
            email="smtp-invalid-header@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        _grant_smtp_consents(user.id)
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username="sender@example.test",
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject\r\nBcc: attacker@example.test",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        with pytest.raises(RuntimeError, match="headers must not contain"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 0


@pytest.mark.parametrize(
    ("invalid_field", "invalid_value"),
    (
        ("sender", "séndér@example.test"),
        ("recipient", "récipient@example.test"),
        ("auth_username", "provider-üser"),
        ("credential", "pässword"),
        ("sender", "sender@example.test\x00"),
        ("recipient", "recipient@example.test\r\n"),
        ("auth_username", "provider\tuser"),
        ("credential", "password\x7f"),
    ),
)
def test_smtp_unsupported_envelope_and_auth_values_fail_before_pending(
    app,
    monkeypatch,
    invalid_field,
    invalid_value,
):
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    _forbid_smtp_delivery(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user = User(
            username=f"smtp-invalid-{invalid_field}",
            email=f"smtp-invalid-{invalid_field}@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        _grant_smtp_consents(user.id)

        sender = "sender@example.test"
        recipient = "recipient@example.test"
        auth_username = "provider-login"
        credential = "test-password"
        if invalid_field == "sender":
            sender = invalid_value
        elif invalid_field == "recipient":
            recipient = invalid_value
        elif invalid_field == "auth_username":
            auth_username = invalid_value
        else:
            credential = invalid_value

        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username=auth_username,
            external_account_email=sender,
        )
        connection.access_token = credential
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": recipient,
                "subject": "Unicode body remains supported",
                "message_body": "مرحباً",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        with pytest.raises(RuntimeError, match="SMTP"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 0


@pytest.mark.parametrize(
    "legacy_username",
    (
        "opaque-provider-login",
        "Sender Name <sender@example.test>",
        "sender@example.test (comment)",
    ),
)
def test_legacy_smtp_username_fallback_requires_an_exact_mailbox(
    app,
    monkeypatch,
    legacy_username,
):
    monkeypatch.setenv("ENCRYPTION_KEY", TEST_FERNET_KEY)
    monkeypatch.setattr(
        smtp_executor_module.socket,
        "getaddrinfo",
        _safe_dns_answer,
    )
    _forbid_smtp_delivery(monkeypatch)
    monkeypatch.setattr(
        smtp_executor_module,
        "require_capability_enabled",
        lambda *_args: None,
    )

    with app.app_context():
        user = User(
            username="smtp-legacy-invalid-sender",
            email="smtp-legacy-invalid-sender@example.test",
            password_hash="hashed",
        )
        db.session.add(user)
        db.session.flush()
        _grant_smtp_consents(user.id)
        connection = ExternalConnection(
            user_id=user.id,
            platform="EMAIL",
            connection_status=STATUS_ACTIVE,
            permission_level=PERM_SEND,
            smtp_host="smtp.example.test",
            smtp_port=587,
            smtp_username=legacy_username,
        )
        connection.access_token = "test-password"
        action = UserAction(
            user_id=user.id,
            action_type="SEND_OUTREACH",
            approval_status="EXECUTING",
            action_data={
                "recipient_email": "recipient@example.test",
                "subject": "Subject",
                "message_body": "Body",
            },
            audit_trail=[],
        )
        db.session.add_all((connection, action))
        db.session.commit()

        with pytest.raises(RuntimeError, match="reconnect the account"):
            EmailSmtpExecutor().execute(
                action,
                user.id,
                connection_id=connection.id,
            )

        assert EmailSendLog.query.filter_by(action_id=action.id).count() == 0
