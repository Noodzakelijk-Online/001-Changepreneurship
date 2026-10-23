"""Prewarmed outer-lifetime control, not yet wired into the HTTP/auth route.

No SQL, cold process creation, payload, endpoint override or native-exit claim
comes from an admitted request. An independent prewarmed sealer survives primary
ACK uncertainty. It never recreates rows or infers SDK/provider completion.
"""
import os
from pathlib import Path
import subprocess
import sys
from threading import Lock
from time import monotonic

from src.services.insights_preparation_runtime import (
    PreparationOutcome, PreparationUnavailable, _PrewarmedInsightsProcess, _valid_deadline,
)
from src.services.owner_http_operation_service import (
    OwnerHTTPAuthority, OwnerHTTPBinding, _authority, new_operation_authority,
)


class OuterRegistryUnavailable(PreparationUnavailable):
    """A lost mutation acknowledgement never authorizes replay or completion."""


class OuterLifetimeOutcome(PreparationOutcome):
    __slots__ = ()

    def __repr__(self):
        return 'OuterLifetimeOutcome()'


def _worker_command():
    worker = Path(__file__).with_name('owner_http_registry_worker.py').resolve(strict=True)
    return [sys.executable, '-I', '-B', '-u', str(worker), str(os.getpid())]


def _authority_wire(authority):
    binding = _authority(authority)
    return {name: getattr(binding, name) for name in OwnerHTTPBinding.__slots__} | {
        'exit_capability': authority.exit_capability}


def _wire_authority(value):
    if not isinstance(value, dict) or set(value) != set(OwnerHTTPBinding.__slots__) | {'exit_capability'}:
        raise ValueError('Invalid private outer authority')
    authority = OwnerHTTPAuthority(OwnerHTTPBinding(*(value[key]
        for key in OwnerHTTPBinding.__slots__)), value['exit_capability'])
    _authority(authority)
    return authority


def _validate_configuration(config):
    if (not isinstance(config, dict) or set(config) != {'database_url', 'role', 'authority'}
            or config['role'] not in ('primary', 'sealer')
            or not isinstance(config['database_url'], str) or not 1 <= len(config['database_url']) <= 8192):
        raise ValueError('Invalid private outer registry configuration')
    from sqlalchemy.engine import make_url
    url = make_url(config['database_url'])
    if (url.drivername != 'postgresql+psycopg' or not url.database
            or set(url.query) - {'sslmode', 'sslrootcert', 'sslcert', 'sslkey', 'channel_binding', 'hostaddr'}):
        raise ValueError('Unsupported outer registry database configuration')
    _wire_authority(config['authority'])


def _valid_status(value, *, confirmed):
    return (isinstance(value, dict) and set(value) == {'local_state', 'stop_requested',
        'execution_unresolved', 'local_stop_pending', 'remote_cancellation_confirmed'}
        and value['local_state'] in (('EXIT_CONFIRMED',) if confirmed else ('UNKNOWN', 'EXIT_CONFIRMED'))
        and all(type(value[key]) is bool for key in value if key != 'local_state')
        and value['execution_unresolved'] is (value['local_state'] != 'EXIT_CONFIRMED')
        and value['local_stop_pending'] is (value['stop_requested'] and value['execution_unresolved'])
        and value['remote_cancellation_confirmed'] is False)


class _OuterRegistryProcess(_PrewarmedInsightsProcess):
    _BOOTSTRAP = b'CP-OUTER-REGISTRY-1\n'
    _MAX_REPLY_FRAMES = 12
    _MAX_FRAME_BYTES = 16_384
    _validate_configuration = staticmethod(_validate_configuration)

    @staticmethod
    def _encode(value):
        raw = _PrewarmedInsightsProcess._encode(value)
        if len(raw) > _OuterRegistryProcess._MAX_FRAME_BYTES:
            raise ValueError('Outer registry frame exceeds bound')
        return raw

    def __init__(self, configuration, *, startup_deadline):
        self._seq, self._failed = 0, False
        self._role = configuration['role']
        super().__init__(configuration, startup_deadline=startup_deadline)

    def _spawn(self):
        environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP')
            if key in os.environ}
        return subprocess.Popen(_worker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=environment, close_fds=True,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)

    def rpc(self, operation, deadline, **fields):
        allowed = ('prepare', 'bind') if self._role == 'primary' else ('exit', 'unknown')
        if operation not in allowed or not _valid_deadline(deadline):
            raise OuterRegistryUnavailable('Outer registry operation unavailable')
        if not self._ownership.acquire(blocking=False):
            self._failed = True
            self._kill()
            raise OuterRegistryUnavailable('Concurrent outer registry operation denied')
        try:
            if self._failed or self._closed or not self._ready or self._seq >= 8:
                raise OuterRegistryUnavailable('Outer registry unavailable')
            self._seq += 1
            limit = min(deadline, monotonic() + 1.5)
            self._send(self._encode({'op': operation, 'seq': self._seq, **fields}), limit)
            reply = self._receive(limit)
            if (not isinstance(reply, dict) or set(reply) != {'kind', 'seq', 'value'}
                    or reply['kind'] != 'ok' or type(reply['seq']) is not int or reply['seq'] != self._seq):
                raise OuterRegistryUnavailable('Outer registry acknowledgement unavailable')
            return reply['value']
        except BaseException:
            self._failed = True
            self._kill()
            raise OuterRegistryUnavailable('Outer registry operation unconfirmed') from None
        finally:
            self._ownership.release()


class OwnerHTTPRegistry:
    """One original native owner, immutable authority and two prewarmed channels.

    Construct outside admission. prepare/bind use only the primary; finish can
    still seal the known identity after a lost primary ACK. finish accepts no
    boolean, PID or child JSON; it observes the retained native lifetime itself.
    Scalar authentication and actual HTTP claim forwarding are separate callers
    still to be implemented. A source caller cannot use this as a public API.
    """
    def __init__(self, owner, database_url, *, startup_deadline):
        if (not isinstance(owner, _PrewarmedInsightsProcess) or owner._process is None
                or not owner._ready or owner._closed or owner._used
                or not _valid_deadline(startup_deadline, 1)):
            raise ValueError('A live original prewarmed owner is required')
        self._owner, self._process, self._job = owner, owner._process, owner._job
        self._authority = new_operation_authority()
        self._lock = Lock()
        self._primary = self._sealer = None
        self._prepare_attempted = self._prepared = self._bind_attempted = False
        self._result = None
        try:
            for role, field in (('sealer', '_sealer'), ('primary', '_primary')):
                config = {'database_url': database_url, 'role': role,
                    'authority': _authority_wire(self._authority)}
                try:
                    channel = _OuterRegistryProcess(config, startup_deadline=startup_deadline)
                except PreparationUnavailable as error:
                    setattr(self, field, getattr(error, 'cleanup_owner', None))
                    raise
                setattr(self, field, channel)
        except BaseException:
            # Preserve the composite owner if any close cannot be observed in
            # the original startup budget. Do not orphan a failed Popen owner.
            self._close_channels(startup_deadline)
            unavailable = OuterRegistryUnavailable('Outer registry warmup unconfirmed')
            unavailable.cleanup_owner = self
            raise unavailable from None

    def __repr__(self):
        return 'OwnerHTTPRegistry()'

    @property
    def binding(self):
        if not self._prepared or self._result is not None:
            raise OuterRegistryUnavailable('Outer binding is unavailable')
        return self._authority.binding

    def prepare(self, *, deadline):
        if not self._lock.acquire(blocking=False):
            raise OuterRegistryUnavailable('Concurrent outer lifetime operation denied')
        try:
            if (self._prepare_attempted or self._result is not None or not self._original_live()
                    or self._owner._used or not self._owner._ready):
                raise OuterRegistryUnavailable('Outer preparation is unavailable')
            self._prepare_attempted = True  # before any possible partial write
            value = self._primary.rpc('prepare', deadline)
            if value is not True:
                raise OuterRegistryUnavailable('Outer preparation is unconfirmed')
            self._prepared = True
            return self.binding
        finally:
            self._lock.release()

    def bind_owner(self, user_id, *, deadline):
        if type(user_id) is not int or user_id <= 0:
            raise ValueError('Authenticated scalar owner required')
        if not self._lock.acquire(blocking=False):
            raise OuterRegistryUnavailable('Concurrent outer lifetime operation denied')
        try:
            if not self._prepared or self._bind_attempted or self._result is not None or not self._original_live():
                raise OuterRegistryUnavailable('Outer binding is unavailable')
            self._bind_attempted = True
            value = self._primary.rpc('bind', deadline, user_id=user_id)
            if type(value) is not bool:
                raise OuterRegistryUnavailable('Outer binding is unconfirmed')
            return value
        finally:
            self._lock.release()

    def _original(self):
        return self._owner._process is self._process and self._owner._job is self._job

    def _original_live(self):
        return (self._original() and not self._owner._closed and not self._owner._expired.is_set()
            and not self._owner._invalid.is_set() and self._process.poll() is None)

    @staticmethod
    def _close(channel, deadline):
        if channel is None:
            return True
        if not _valid_deadline(deadline):
            channel._kill()
            return False
        try:
            return channel.close(deadline=deadline) is True
        except Exception:
            channel._kill()
            return False

    def _close_channels(self, deadline):
        primary = self._close(self._primary, deadline)
        sealer = self._close(self._sealer, deadline)
        return primary and sealer

    def close(self, *, deadline):
        """Reap control channels only; caller still owns the original native owner.

        Never certify a durable exit or retry a mutation via this method.
        """
        if not self._lock.acquire(blocking=False):
            return False
        try:
            return self._close_channels(deadline)
        finally:
            self._lock.release()

    def finish(self, *, deadline):
        if not _valid_deadline(deadline):
            raise ValueError('An absolute outer cleanup budget is required')
        if not self._lock.acquire(blocking=False):
            raise OuterRegistryUnavailable('Concurrent outer lifetime operation denied')
        try:
            if self._result is not None:
                return self._result  # immutable observation, never mutation replay
            native_deadline = deadline - 1.75
            primary_clean = self._close(self._primary, native_deadline)
            original = self._original()
            owner_clean = self._close(self._owner, native_deadline) if original else False
            if not original:
                # A replaced owner pointer is never authority over the new
                # process. Best-effort stop ONLY the retained original handle;
                # do not manufacture cleanup evidence for substituted state.
                try:
                    self._process.kill()
                    self._process.wait(timeout=max(0, native_deadline - monotonic()))
                except Exception:
                    pass
            exited = False
            if original and owner_clean and self._owner.local_exit_confirmed and self._owner.cleanup_confirmed:
                try:
                    self._process.wait(timeout=max(0, native_deadline - monotonic()))
                    exited = self._original()
                except Exception:
                    pass
            value, confirmed = None, False
            if self._prepare_attempted and self._sealer is not None:
                try:
                    value = self._sealer.rpc('exit' if exited and primary_clean else 'unknown', deadline - 0.25)
                    confirmed = exited and primary_clean and _valid_status(value, confirmed=True)
                    if not _valid_status(value, confirmed=bool(confirmed)):
                        value, confirmed = None, False
                except Exception:
                    value, confirmed = None, False
            sealer_clean = self._close(self._sealer, deadline)
            cleaned = owner_clean and primary_clean and sealer_clean and original
            confirmed = confirmed and cleaned and monotonic() < deadline
            self._result = OuterLifetimeOutcome('confirmed' if confirmed else 'unconfirmed',
                'OUTER_EXIT_RECORDED' if confirmed else 'OUTER_LIFETIME_UNCONFIRMED',
                self._prepare_attempted, exited, cleaned, value)
            return self._result
        finally:
            self._lock.release()
