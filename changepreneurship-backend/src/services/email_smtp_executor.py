"""
EmailSmtpExecutor — Sprint 3

First real (non-sandbox) live executor: sends an outreach email via the
user's OWN connected SMTP account (CEO §11.1 — the platform acts through
the user's own account, it does not own a mailbox or relay on their behalf).

This does NOT fake execution. It opens a real SMTP connection using the
credentials stored on the user's ExternalConnection (platform=EMAIL) and
sends a real message. Idempotent via content_hash, like SandboxWebhookExecutor.

What this deliberately does NOT do yet (tracked in SPRINT_TASKS.md):
  - Resolve "who to send to" from a contact/CRM picker — the caller must
    supply an explicit, already-approved recipient_email in action.action_data.
  - OAuth (Gmail/Outlook) — this is app-password/SMTP-credential only.

Required action.action_data fields:
  recipient_email  (str, required)  — must already be user-approved
  subject          (str, optional)  — falls back to the drafted subject in action.result_data
  message_body     (str, optional) — falls back to the drafted body in action.result_data
"""
import hashlib
import ipaddress
import logging
import os
import re
import smtplib
import socket
import ssl
from datetime import datetime
from email.errors import HeaderParseError, MessageDefect
from email.headerregistry import Address
from email.mime.text import MIMEText
from multiprocessing import get_context
from time import monotonic
from typing import Optional

from sqlalchemy import func

from src.utils.operator_safety_stop import (
    EXTERNAL_ACTIONS,
    OperatorSafetyStopActive,
    require_capability_enabled,
)

logger = logging.getLogger(__name__)

EXECUTOR_TYPE = 'EMAIL_SMTP'
EXECUTION_MODE = 'LIVE_EXTERNAL_SEND'
ALLOWED_SMTP_PORTS = frozenset({465, 587})
MAX_SMTP_CONNECTION_ATTEMPTS = 8
SMTP_CONNECT_DEADLINE_SECONDS = 15.0
SMTP_DELIVERY_DEADLINE_SECONDS = 30.0
SMTP_PROCESS_TERMINATION_GRACE_SECONDS = 1.0
SMTP_DESTINATION_VALIDATION_DEADLINE_SECONDS = 5.0
MAX_SMTP_CREDENTIAL_LENGTH = 4096
MAX_SMTP_MESSAGE_BYTES = 1024 * 1024
SMTP_SUPPRESSION_LIST_ENV = 'SMTP_SUPPRESSION_LIST_SHA256'
SMTP_RECIPIENT_DAILY_LIMIT_ENV = 'SMTP_RECIPIENT_DAILY_LIMIT'
SMTP_CONNECTION_DAILY_LIMIT_ENV = 'SMTP_CONNECTION_DAILY_LIMIT'
DEFAULT_SMTP_RECIPIENT_DAILY_LIMIT = 2
DEFAULT_SMTP_CONNECTION_DAILY_LIMIT = 100
MAX_SMTP_RECIPIENT_DAILY_LIMIT = 10
MAX_SMTP_CONNECTION_DAILY_LIMIT = 500
_HOST_LABEL = re.compile(r'^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$')
_SHA256_HEX = re.compile(r'^[0-9a-f]{64}$')


def _require_smtp_consents(user_id: int, *, for_update: bool = False) -> None:
    from src.models.data_consent_log import (
        CATEGORY_ACCOUNT_CONN,
        CATEGORY_OUTREACH,
        get_user_consent_status,
    )

    status = get_user_consent_status(user_id, for_update=for_update)
    missing = [
        category
        for category in (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH)
        if not status.get(category, False)
    ]
    if missing:
        raise RuntimeError(
            'Active consent is required before SMTP delivery: '
            + ', '.join(missing)
        )


def _configured_daily_limit(name: str, default: int, maximum: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = 0
    if not 1 <= value <= maximum:
        raise RuntimeError(f'{name} is not safely configured')
    return value


def _suppressed_recipient_hashes() -> frozenset[str]:
    raw = (os.getenv(SMTP_SUPPRESSION_LIST_ENV, 'none') or '').strip().lower()
    if raw == 'none':
        return frozenset()
    values = tuple(value.strip() for value in raw.split(',') if value.strip())
    if not values or any(not _SHA256_HEX.fullmatch(value) for value in values):
        raise RuntimeError(f'{SMTP_SUPPRESSION_LIST_ENV} is not safely configured')
    return frozenset(values)


def _require_recipient_not_suppressed(recipient_email: str) -> None:
    digest = hashlib.sha256(recipient_email.casefold().encode('utf-8')).hexdigest()
    if digest in _suppressed_recipient_hashes():
        raise RuntimeError('SMTP recipient is suppressed from outreach')


def _require_daily_send_capacity(
    email_send_log_model,
    *,
    user_id: int,
    connection_id: int,
    recipient_email: str,
) -> None:
    """Reserve only within bounded UTC-day recipient and connection budgets."""
    day_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    recipient_count = email_send_log_model.query.filter(
        email_send_log_model.user_id == user_id,
        func.lower(email_send_log_model.recipient_email)
        == recipient_email.casefold(),
        email_send_log_model.created_at >= day_start,
    ).count()
    if recipient_count >= _configured_daily_limit(
        SMTP_RECIPIENT_DAILY_LIMIT_ENV,
        DEFAULT_SMTP_RECIPIENT_DAILY_LIMIT,
        MAX_SMTP_RECIPIENT_DAILY_LIMIT,
    ):
        raise RuntimeError('SMTP recipient daily send limit reached')

    connection_count = email_send_log_model.query.filter(
        email_send_log_model.user_id == user_id,
        email_send_log_model.connection_id == connection_id,
        email_send_log_model.created_at >= day_start,
    ).count()
    if connection_count >= _configured_daily_limit(
        SMTP_CONNECTION_DAILY_LIMIT_ENV,
        DEFAULT_SMTP_CONNECTION_DAILY_LIMIT,
        MAX_SMTP_CONNECTION_DAILY_LIMIT,
    ):
        raise RuntimeError('SMTP connection daily send limit reached')


def _is_public_smtp_address(value: str) -> bool:
    """Return True only for an unambiguous, globally routable IP address."""
    if '%' in value:
        return False
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and (
        address.ipv4_mapped is not None
        or address.sixtofour is not None
        or address.teredo is not None
    ):
        return False
    return bool(
        address.is_global
        and not address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_reserved
        and not address.is_multicast
        and not address.is_unspecified
        and not getattr(address, 'is_site_local', False)
    )


def _normalize_smtp_host(value) -> str:
    if not isinstance(value, str):
        raise TypeError('smtp_host must be a hostname or IP address')
    host = value.strip().rstrip('.').lower()
    if not host or len(host) > 253:
        raise ValueError('smtp_host must be a hostname or IP address')

    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        try:
            host = host.encode('idna').decode('ascii').lower()
        except UnicodeError as exc:
            raise ValueError('smtp_host is not a valid hostname') from exc
        labels = host.split('.')
        if (
            len(host) > 253
            or len(labels) < 2
            or any(not _HOST_LABEL.fullmatch(label) for label in labels)
        ):
            raise ValueError('smtp_host is not a valid public hostname')
        return host

    normalized = str(literal)
    if not _is_public_smtp_address(normalized):
        raise ValueError('smtp_host must be globally routable')
    return normalized


def _validate_ascii_smtp_value(value, field_name: str) -> str:
    """Reject values Python's current non-SMTPUTF8 path cannot encode."""
    if not isinstance(value, str) or not value:
        raise ValueError(f'SMTP {field_name} must be a non-empty string')
    try:
        value.encode('ascii')
    except UnicodeEncodeError as exc:
        raise ValueError(
            f'SMTP {field_name} must contain only ASCII characters'
        ) from exc
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError(
            f'SMTP {field_name} contains unsupported control characters'
        )
    return value


def validate_smtp_mailbox(value, field_name: str = 'email address') -> str:
    """Return one exact ASCII addr-spec, rejecting names, lists, and comments."""
    value = _validate_ascii_smtp_value(value, field_name)
    if len(value) > 255:
        raise ValueError(f'SMTP {field_name} exceeds the supported length')
    try:
        address = Address(addr_spec=value)
    except (HeaderParseError, MessageDefect, TypeError, ValueError) as exc:
        raise ValueError(
            f'SMTP {field_name} must be a single mailbox address'
        ) from exc
    if (
        not address.username
        or not address.domain
        or address.addr_spec != value
    ):
        raise ValueError(
            f'SMTP {field_name} must be a single mailbox address'
        )
    return value


def _validate_smtp_destination_input(smtp_host, smtp_port=None) -> tuple[str, int]:
    """Validate destination syntax without performing potentially blocking DNS."""
    host = _normalize_smtp_host(smtp_host)
    port = 587 if smtp_port is None else smtp_port
    if (
        isinstance(port, bool)
        or not isinstance(port, int)
        or port not in ALLOWED_SMTP_PORTS
    ):
        raise ValueError('smtp_port must be 465 or 587')
    return host, port


def validate_smtp_destination(smtp_host, smtp_port=None) -> tuple[str, int, tuple[str, ...]]:
    """
    Normalize and resolve an SMTP destination, rejecting every non-public answer.

    The returned numeric addresses must be used for the socket connection so a
    second DNS lookup cannot redirect the request after this check.
    """
    host, port = _validate_smtp_destination_input(smtp_host, smtp_port)

    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        try:
            resolved = socket.getaddrinfo(
                host,
                port,
                family=socket.AF_UNSPEC,
                type=socket.SOCK_STREAM,
                proto=socket.IPPROTO_TCP,
            )
        except (OSError, UnicodeError) as exc:
            raise ValueError('smtp_host could not be safely resolved') from exc
        addresses = []
        for family, _socktype, _protocol, _canonical_name, sockaddr in resolved:
            if family not in (socket.AF_INET, socket.AF_INET6) or not sockaddr:
                raise ValueError('smtp_host returned an unsupported address')
            address = str(sockaddr[0])
            if not _is_public_smtp_address(address):
                raise ValueError('smtp_host resolved to a non-public address')
            normalized_address = str(ipaddress.ip_address(address))
            if normalized_address not in addresses:
                addresses.append(normalized_address)
                if len(addresses) > MAX_SMTP_CONNECTION_ATTEMPTS:
                    raise ValueError(
                        'smtp_host resolved to too many public addresses'
                    )
        if not addresses:
            raise ValueError('smtp_host did not resolve to a public address')
    else:
        addresses = [str(literal)]

    return host, port, tuple(addresses)


def _connect_pinned_smtp(
    host: str,
    port: int,
    addresses: tuple[str, ...],
    *,
    timeout: float = SMTP_CONNECT_DEADLINE_SECONDS,
    deadline: Optional[float] = None,
):
    """
    Connect to a validated numeric address while verifying TLS for ``host``.

    smtplib has no public dial-IP/verify-host split. Setting its documented
    internal host field before connect preserves SNI and certificate hostname
    verification without allowing another DNS lookup of the user input.
    """
    context = ssl.create_default_context()
    last_error = None
    connect_deadline = monotonic() + timeout
    if deadline is not None:
        connect_deadline = min(connect_deadline, deadline)
    for address in addresses[:MAX_SMTP_CONNECTION_ATTEMPTS]:
        remaining = connect_deadline - monotonic()
        if remaining <= 0:
            break
        # smtplib otherwise resolves the worker's own hostname before connect,
        # outside the socket timeout. Use a temporary literal, then the actual
        # bound address for EHLO without another DNS lookup (RFC 5321 4.1.1.1).
        server = (
            smtplib.SMTP_SSL(
                timeout=remaining, context=context, local_hostname='[127.0.0.1]',
            )
            if port == 465
            else smtplib.SMTP(timeout=remaining, local_hostname='[127.0.0.1]')
        )
        server._host = host
        try:
            code, message = server.connect(address, port)
            if monotonic() >= connect_deadline:
                raise TimeoutError('SMTP connection deadline exceeded')
            if code != 220:
                raise smtplib.SMTPConnectError(code, message)
            get_local_address = getattr(
                getattr(server, 'sock', None), 'getsockname', None,
            )
            if callable(get_local_address):
                try:
                    local_address = ipaddress.ip_address(
                        get_local_address()[0].split('%', 1)[0],
                    )
                except (IndexError, TypeError, ValueError) as exc:
                    raise OSError('SMTP local endpoint is invalid') from exc
                tag = 'IPv6:' if local_address.version == 6 else ''
                server.local_hostname = f'[{tag}{local_address}]'
            return server, context
        except (OSError, smtplib.SMTPException) as exc:
            last_error = exc
            try:
                server.close()
            except (OSError, smtplib.SMTPException):
                pass
    if monotonic() >= connect_deadline:
        raise TimeoutError('SMTP connection deadline exceeded')
    if last_error is not None:
        raise last_error
    raise OSError('SMTP destination has no validated address')


def _smtp_operation(server, deadline: float, operation, *, on_start=None):
    """Run one protocol operation with only the delivery budget remaining."""
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError('SMTP delivery deadline exceeded')
    sock = getattr(server, 'sock', None)
    if sock is not None:
        try:
            sock.settimeout(remaining)
        except (OSError, ValueError) as exc:
            raise OSError('SMTP socket timeout could not be applied') from exc
    if on_start is not None:
        on_start()
    return operation()


class _SmtpDeliveryFailure(RuntimeError):
    """A bounded, provider-detail-free failure returned by the SMTP child."""

    def __init__(
        self,
        error_code: str,
        error_type: str,
        proves_not_accepted: bool,
        data_started: bool,
    ):
        super().__init__(error_code)
        self.error_code = error_code
        self.error_type = error_type
        self.proves_not_accepted = proves_not_accepted
        self.data_started = data_started


def _smtp_failure_code(exc: Exception) -> str:
    if isinstance(exc, _SmtpDeliveryFailure):
        return exc.error_code
    if isinstance(exc, TimeoutError):
        return 'SMTP_DELIVERY_TIMEOUT'
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return 'SMTP_AUTHENTICATION_FAILED'
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return 'SMTP_RECIPIENT_REJECTED'
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return 'SMTP_SENDER_REJECTED'
    if isinstance(exc, (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected)):
        return 'SMTP_CONNECTION_FAILED'
    if isinstance(exc, RuntimeError):
        return 'SMTP_SECURITY_REQUIREMENT_FAILED'
    if isinstance(exc, smtplib.SMTPException):
        return 'SMTP_DELIVERY_FAILED'
    if isinstance(exc, OSError):
        return 'SMTP_CONNECTION_FAILED'
    return 'SMTP_DELIVERY_FAILED'


def _smtp_failure_proves_not_accepted(exc: Exception) -> bool:
    """Return True when SMTP explicitly rejected the message."""
    if isinstance(exc, _SmtpDeliveryFailure):
        return exc.proves_not_accepted
    if isinstance(exc, smtplib.SMTPDataError):
        return (
            isinstance(exc.smtp_code, int)
            and 400 <= exc.smtp_code < 600
        )
    return isinstance(
        exc,
        (
            smtplib.SMTPRecipientsRefused,
            smtplib.SMTPSenderRefused,
            smtplib.SMTPHeloError,
            smtplib.SMTPNotSupportedError,
        ),
    )


def _smtp_failure_type(exc: Exception) -> str:
    if isinstance(exc, _SmtpDeliveryFailure):
        return exc.error_type
    return type(exc).__name__


def _run_smtp_protocol(delivery, timeout: float, mark_data_started) -> None:
    """Resolve and run one SMTP delivery under one monotonic deadline."""
    (
        host,
        port,
        addresses,
        auth_username,
        from_address,
        recipient_email,
        password,
        serialized_message,
    ) = delivery
    deadline = monotonic() + timeout
    server = None
    try:
        if not addresses:
            host, port, addresses = validate_smtp_destination(host, port)
            if monotonic() >= deadline:
                raise TimeoutError('SMTP delivery deadline exceeded')
        server, context = _connect_pinned_smtp(
            host,
            port,
            addresses,
            deadline=deadline,
        )
        if port != 465:
            _smtp_operation(server, deadline, server.ehlo)
            if not server.has_extn('STARTTLS'):
                raise RuntimeError(
                    'SMTP server does not offer STARTTLS; '
                    'refusing plaintext credential delivery'
                )
            _smtp_operation(
                server,
                deadline,
                lambda: server.starttls(context=context),
            )
            _smtp_operation(server, deadline, server.ehlo)
        _smtp_operation(
            server,
            deadline,
            lambda: server.login(auth_username, password),
        )

        mail_code, mail_response = _smtp_operation(
            server,
            deadline,
            lambda: server.mail(from_address),
        )
        if mail_code != 250:
            raise smtplib.SMTPSenderRefused(
                mail_code,
                mail_response,
                from_address,
            )

        recipient_code, recipient_response = _smtp_operation(
            server,
            deadline,
            lambda: server.rcpt(recipient_email),
        )
        if recipient_code not in (250, 251):
            raise smtplib.SMTPRecipientsRefused({
                recipient_email: (
                    recipient_code,
                    recipient_response,
                ),
            })

        data_code, data_response = _smtp_operation(
            server,
            deadline,
            lambda: server.data(serialized_message),
            on_start=mark_data_started,
        )
        if data_code != 250:
            raise smtplib.SMTPDataError(data_code, data_response)
    finally:
        if server is not None:
            try:
                server.close()
            except (OSError, smtplib.SMTPException):
                pass


def _smtp_delivery_process_entry(
    delivery,
    timeout: float,
    data_started,
    result_sender,
) -> None:
    """Run protocol I/O in a killable process and return only bounded metadata."""
    try:
        _run_smtp_protocol(delivery, timeout, data_started.set)
    except Exception as exc:
        result = (
            'FAILED',
            _smtp_failure_code(exc),
            type(exc).__name__[:64],
            _smtp_failure_proves_not_accepted(exc),
        )
    else:
        result = ('SENT',)

    try:
        result_sender.send(result)
    except (BrokenPipeError, EOFError, OSError):
        pass
    finally:
        result_sender.close()


def _smtp_destination_validation_process_entry(
    destination,
    _timeout: float,
    _data_started,
    result_sender,
) -> None:
    """Resolve one setup destination in a killable child process."""
    try:
        validate_smtp_destination(*destination)
    except Exception as exc:
        result = (
            'FAILED',
            'SMTP_DESTINATION_INVALID',
            type(exc).__name__[:64],
            False,
        )
    else:
        result = ('SENT',)

    try:
        result_sender.send(result)
    except (BrokenPipeError, EOFError, OSError):
        pass
    finally:
        result_sender.close()


def _smtp_process_context():
    """Use spawn everywhere so the child inherits no live DB/socket state."""
    return get_context('spawn')


def _kill_and_join_smtp_process(process, *, termination_deadline=None) -> None:
    """Bound the exit wait, preserving an exit-vs-kill race as a normal exit."""
    if termination_deadline is None:
        termination_deadline = monotonic() + SMTP_PROCESS_TERMINATION_GRACE_SECONDS
    try:
        process.kill()
    except (OSError, ValueError):
        if process.is_alive():
            raise
    process.join(max(0.0, termination_deadline - monotonic()))
    if process.is_alive():
        raise RuntimeError('SMTP child termination remains unconfirmed')


def _run_smtp_delivery_with_deadline(
    delivery,
    timeout: float = SMTP_DELIVERY_DEADLINE_SECONDS,
    *,
    process_target=None,
) -> None:
    """Enforce a parent-owned wall-clock cutoff for every SMTP blocking path."""
    if timeout <= 0:
        raise _SmtpDeliveryFailure(
            'SMTP_DELIVERY_TIMEOUT',
            'TimeoutError',
            False,
            False,
        )

    context = _smtp_process_context()
    data_started = context.Event()
    result_receiver, result_sender = context.Pipe(duplex=False)
    process = context.Process(
        target=process_target or _smtp_delivery_process_entry,
        args=(delivery, timeout, data_started, result_sender),
        daemon=True,
        name='smtp-delivery',
    )
    deadline = monotonic() + timeout
    start_attempted = False
    timed_out = False
    result = None
    management_error = None
    child_may_still_run = False
    termination_attempted = False
    termination_deadline = None
    try:
        start_attempted = True
        process.start()
        result_sender.close()
        process.join(max(0.0, deadline - monotonic()))
        if process.is_alive():
            timed_out = True
            try:
                termination_attempted = True
                termination_deadline = monotonic() + SMTP_PROCESS_TERMINATION_GRACE_SECONDS
                _kill_and_join_smtp_process(process, termination_deadline=termination_deadline)
            except (OSError, RuntimeError, ValueError) as exc:
                management_error = exc
        else:
            try:
                if result_receiver.poll():
                    result = result_receiver.recv()
            except (EOFError, OSError):
                # A spawned child can close its one-way pipe without a result.
                # Windows reports this normal crash/exit case from poll() as
                # BrokenPipeError rather than returning False.
                result = None
    except (OSError, RuntimeError, ValueError) as exc:
        management_error = exc
    finally:
        if start_attempted:
            try:
                if process.is_alive():
                    termination_attempted = True
                    if termination_deadline is None:
                        termination_deadline = monotonic() + SMTP_PROCESS_TERMINATION_GRACE_SECONDS
                    _kill_and_join_smtp_process(process, termination_deadline=termination_deadline)
            except (OSError, RuntimeError, ValueError) as exc:
                if management_error is None:
                    management_error = exc
            try:
                child_may_still_run = process.is_alive()
            except (OSError, RuntimeError, ValueError) as exc:
                child_may_still_run = True
                if management_error is None:
                    management_error = exc
        try:
            result_sender.close()
        except (OSError, ValueError):
            pass
        try:
            result_receiver.close()
        except (OSError, ValueError):
            pass
        if start_attempted:
            try:
                if not child_may_still_run:
                    process.close()
            except (OSError, ValueError):
                pass

    result_is_sent = result == ('SENT',)
    result_is_failure = (
        isinstance(result, tuple)
        and len(result) == 4
        and result[0] == 'FAILED'
        and isinstance(result[1], str)
        and isinstance(result[2], str)
        and isinstance(result[3], bool)
    )
    if (
        termination_attempted
        or child_may_still_run
        or management_error is not None
        or not (result_is_sent or result_is_failure)
    ):
        # A hard-killed/crashed child may retain Event's shared condition lock.
        # Never acquire it after abnormal termination, even if the child is
        # now dead. Unknown delivery must not become permission for a retry.
        did_start_data = True
    else:
        try:
            did_start_data = data_started.is_set()
        except (OSError, ValueError):
            did_start_data = start_attempted
    if timed_out:
        raise _SmtpDeliveryFailure(
            'SMTP_DELIVERY_TIMEOUT',
            'TimeoutError',
            False,
            did_start_data,
        )
    if management_error is not None:
        raise _SmtpDeliveryFailure(
            'SMTP_DELIVERY_FAILED',
            type(management_error).__name__[:64],
            False,
            did_start_data,
        )
    if result_is_sent:
        return
    if result_is_failure:
        raise _SmtpDeliveryFailure(
            result[1],
            result[2],
            result[3],
            did_start_data,
        )
    raise _SmtpDeliveryFailure(
        'SMTP_DELIVERY_FAILED',
        'ChildProcessError',
        False,
        did_start_data,
    )


def validate_smtp_destination_with_deadline(
    smtp_host,
    smtp_port=None,
    *,
    timeout: float = SMTP_DESTINATION_VALIDATION_DEADLINE_SECONDS,
    process_target=None,
) -> tuple[str, int]:
    """Validate setup DNS under a killable parent-owned wall-clock cutoff.

    Only the normalized host and port cross back into the request process. The
    child still validates every DNS answer as public. Actual delivery resolves
    again inside the delivery child and connects only to its validated numeric
    addresses, preserving the DNS-rebinding/SSRF pinning boundary.
    """
    host, port = _validate_smtp_destination_input(smtp_host, smtp_port)
    try:
        _run_smtp_delivery_with_deadline(
            (host, port),
            timeout,
            process_target=(
                process_target or _smtp_destination_validation_process_entry
            ),
        )
    except _SmtpDeliveryFailure:
        raise ValueError('smtp_host could not be safely resolved') from None
    return host, port


def _prepare_smtp_delivery(connection, recipient_email, subject, body):
    """Validate local input and serialize a payload for bounded resolution."""
    try:
        host, port = _validate_smtp_destination_input(
            connection.smtp_host,
            connection.smtp_port,
        )
    except (TypeError, ValueError) as exc:
        raise RuntimeError('SMTP destination is not permitted') from exc

    auth_username = connection.smtp_username or connection.external_account_email
    from_address = connection.external_account_email
    if not from_address:
        # Compatibility for old rows created before sender and AUTH identity
        # were distinct: an exact mailbox-shaped username is safe to reuse.
        try:
            from_address = validate_smtp_mailbox(
                connection.smtp_username,
                'legacy sender address',
            )
        except ValueError as exc:
            raise RuntimeError(
                'SMTP sender address is missing; reconnect the account'
            ) from exc
    password = connection.access_token
    try:
        from_address = validate_smtp_mailbox(from_address, 'sender address')
        recipient_email = validate_smtp_mailbox(
            recipient_email,
            'recipient address',
        )
        auth_username = _validate_ascii_smtp_value(
            auth_username,
            'authentication username',
        )
        password = _validate_ascii_smtp_value(
            password,
            'authentication credential',
        )
    except ValueError as exc:
        raise RuntimeError(
            'SMTP envelope or authentication values are invalid'
        ) from exc
    if len(auth_username) > 255:
        raise RuntimeError(
            'SMTP authentication username exceeds the supported length'
        )
    if len(password) > MAX_SMTP_CREDENTIAL_LENGTH:
        raise RuntimeError(
            'SMTP authentication credential exceeds the supported length'
        )
    if not isinstance(subject, str) or not subject:
        raise RuntimeError('SMTP subject must be a non-empty string')
    if not isinstance(body, str) or not body:
        raise RuntimeError('SMTP message body must be a non-empty string')
    if '\r' in subject or '\n' in subject:
        raise RuntimeError('SMTP headers must not contain line breaks')
    if len(subject) > 255:
        raise RuntimeError('SMTP headers exceed the supported length')

    msg = MIMEText(body, 'plain', 'utf-8')
    msg['Subject'] = subject
    msg['From'] = from_address
    msg['To'] = recipient_email
    try:
        serialized_message = msg.as_string()
        serialized_bytes = serialized_message.encode('ascii')
    except (HeaderParseError, TypeError, UnicodeError, ValueError) as exc:
        raise RuntimeError('SMTP message could not be safely serialized') from exc
    if len(serialized_bytes) > MAX_SMTP_MESSAGE_BYTES:
        raise RuntimeError('SMTP message exceeds the supported size')

    return (
        host,
        port,
        (),
        auth_username,
        from_address,
        recipient_email,
        password,
        serialized_message,
    )


class EmailSmtpExecutor:
    """Sends a real email through the user's connected SMTP account."""

    def execute(self, action, user_id: int, venture_id: Optional[int] = None,
                connection_id: Optional[int] = None) -> dict:
        from src.models.assessment import db
        from src.models.data_consent_log import lock_user_consent_state
        from src.models.email_send_log import STATUS_FAILED, EmailSendLog
        from src.models.external_connection import (
            PERM_SEND,
            ExternalConnection,
        )
        from src.models.user_action import UserAction

        # Account erasure and every consent mutation start from the stable User
        # row. Acquire that owner lock before UserAction so send and erasure
        # cannot form a UserAction -> User / User -> UserAction deadlock.
        if lock_user_consent_state(user_id) is None:
            raise RuntimeError('User no longer exists')

        # Serialize sends of one approved action. The lock spans the provider
        # call deliberately: a second web request must observe the completed
        # audit record instead of racing a duplicate external email.
        action = (
            UserAction.query
            .filter_by(id=action.id, user_id=user_id)
            .populate_existing()
            .with_for_update()
            .first()
        )
        if not action:
            raise RuntimeError('Action no longer exists or does not belong to this user')
        if action.approval_status != 'EXECUTING':
            raise RuntimeError('EmailSmtpExecutor requires an atomically claimed EXECUTING action')

        if not connection_id:
            raise RuntimeError('EmailSmtpExecutor requires an active EMAIL connection_id')

        connection = ExternalConnection.query.filter_by(
            id=connection_id, user_id=user_id, platform='EMAIL',
        ).first()
        if not connection or not connection.is_active():
            raise RuntimeError('No active EMAIL connection found for this user')
        if not connection.can_perform(PERM_SEND):
            raise RuntimeError('EMAIL connection no longer permits sending')
        if not connection.smtp_host:
            raise RuntimeError('EMAIL connection is missing smtp_host — reconnect the account')
        if not (connection.smtp_username or connection.external_account_email):
            raise RuntimeError('EMAIL connection is missing an authenticated sender address or credential')
        selected_connection_id = connection.id

        data = action.action_data or {}
        recipient_email = data.get('recipient_email')
        subject = data.get('subject')
        body = data.get('message_body')

        if not recipient_email:
            raise RuntimeError(
                'EmailSmtpExecutor requires action_data.recipient_email — '
                'no recipient has been approved for this action yet'
            )
        if not subject:
            raise RuntimeError('EmailSmtpExecutor requires action_data.subject')
        if not body:
            raise RuntimeError('EmailSmtpExecutor requires a message body (action_data.message_body)')

        content_hash = EmailSendLog.payload_hash(recipient_email, subject, body)

        existing = (
            EmailSendLog.query
            .filter(
                EmailSendLog.action_id == action.id,
                EmailSendLog.content_hash == content_hash,
                EmailSendLog.status.in_(('PENDING', 'SENT')),
            )
            .order_by(EmailSendLog.created_at.desc(), EmailSendLog.id.desc())
            .first()
        )
        if existing:
            if existing.status == 'PENDING':
                raise RuntimeError(
                    'Email delivery is ambiguous after an interrupted attempt; '
                    'verify with the recipient before retrying.'
                )
            return {
                'artifact_type': 'EMAIL_SMTP_DELIVERY',
                'execution_mode': EXECUTION_MODE,
                'executor_type': EXECUTOR_TYPE,
                'connection_id': existing.connection_id,
                'recipient_email': existing.recipient_email,
                'subject': existing.subject,
                'content_hash': existing.content_hash,
                'execution_started_at': existing.created_at.isoformat(),
                'execution_finished_at': (existing.sent_at or existing.created_at).isoformat(),
                'result_summary': f'Email delivery previously recorded for {recipient_email}.',
                'email_log_id': existing.id,
                'manual_confirmation_required': False,
                'reconciled_delivery': True,
            }

        # Approval is not consent. Fail before creating an ambiguous delivery
        # receipt when either connected-account use or outreach is disallowed.
        _require_smtp_consents(user_id)

        # Do not create an ambiguous PENDING receipt when the deployment is
        # already stopped. The second check below closes the configuration race.
        require_capability_enabled(EXTERNAL_ACTIONS)

        # Prove all deterministic destination, credential, header, body, and
        # serialization failures before recording an ambiguous-capable attempt.
        prepared_delivery = _prepare_smtp_delivery(
            connection,
            recipient_email,
            subject,
            body,
        )
        recipient_email = prepared_delivery[5]
        _require_recipient_not_suppressed(recipient_email)
        _require_daily_send_capacity(
            EmailSendLog,
            user_id=user_id,
            connection_id=selected_connection_id,
            recipient_email=recipient_email,
        )

        log = EmailSendLog(
            user_id=user_id,
            venture_id=venture_id,
            action_id=action.id,
            connection_id=selected_connection_id,
            recipient_email=recipient_email,
            subject=subject,
            content_hash=content_hash,
            status='PENDING',
        )
        db.session.add(log)
        # Commit the attempt before SMTP accepts bytes. SMTP has no portable
        # idempotency primitive, so an interrupted PENDING attempt must be
        # resolved by a human rather than risking a duplicate email.
        db.session.commit()

        started_at = datetime.utcnow()
        send_started = False
        connection = None
        try:
            # The pending receipt commit releases the earlier transaction and
            # expires its ORM objects. Lock the user's consent state before
            # re-reading it, then reacquire the connection row. Both locks stay
            # held through provider dispatch, so either kind of revocation
            # linearizes before this check (no send) or after the send.
            _require_smtp_consents(user_id, for_update=True)
            connection = (
                ExternalConnection.query
                .filter_by(
                    id=selected_connection_id,
                    user_id=user_id,
                    platform='EMAIL',
                )
                .with_for_update()
                .first()
            )
            if not connection or not connection.is_active():
                raise RuntimeError('No active EMAIL connection found for this user')
            if not connection.can_perform(PERM_SEND):
                raise RuntimeError('EMAIL connection no longer permits sending')

            _require_recipient_not_suppressed(recipient_email)

            delivery = _prepare_smtp_delivery(
                connection,
                recipient_email,
                subject,
                body,
            )
            host = delivery[0]

            # Re-read the stop after all potentially blocking local checks and
            # immediately before the first provider socket is opened.
            require_capability_enabled(EXTERNAL_ACTIONS)

            _run_smtp_delivery_with_deadline(
                delivery,
                SMTP_DELIVERY_DEADLINE_SECONDS,
            )

            finished_at = datetime.utcnow()
            log.status = 'SENT'
            log.smtp_response = 'SMTP_ACCEPTED'
            log.sent_at = finished_at
            connection.last_used_at = finished_at
            db.session.commit()

        except OperatorSafetyStopActive:
            # The PENDING row was committed before provider contact for
            # idempotency. This path proves no contact occurred, so it is safe
            # to mark the attempt failed and allow a later recovery retry.
            if not send_started:
                log.status = STATUS_FAILED
            log.smtp_response = 'Blocked by operator safety stop before SMTP contact'
            db.session.commit()
            raise
        except (smtplib.SMTPException, OSError, RuntimeError) as exc:
            if isinstance(exc, _SmtpDeliveryFailure):
                send_started = exc.data_started
            error_code = _smtp_failure_code(exc)
            error_type = _smtp_failure_type(exc)
            safe_failure = f'{error_code} ({error_type})'
            if (
                not send_started
                or _smtp_failure_proves_not_accepted(exc)
            ):
                log.status = STATUS_FAILED
            log.smtp_response = safe_failure
            db.session.commit()
            logger.error(
                '[EmailSmtpExecutor] send failed action_id=%s connection_id=%s '
                'error_code=%s (error_type=%s)',
                action.id,
                selected_connection_id,
                error_code,
                error_type,
            )
            raise RuntimeError(f'Email delivery failed [{safe_failure}]') from None

        logger.info(
            '[EmailSmtpExecutor] action_id=%s sent connection_id=%s',
            action.id,
            selected_connection_id,
        )

        return {
            'artifact_type':        'EMAIL_SMTP_DELIVERY',
            'execution_mode':       EXECUTION_MODE,
            'executor_type':        EXECUTOR_TYPE,
            'connection_id':        selected_connection_id,
            'recipient_email':      recipient_email,
            'subject':              subject,
            'content_hash':         content_hash,
            'execution_started_at': started_at.isoformat(),
            'execution_finished_at': log.sent_at.isoformat(),
            'result_summary':       f'Email sent to {recipient_email} via {host}.',
            'email_log_id':         log.id,
            'manual_confirmation_required': False,
        }
