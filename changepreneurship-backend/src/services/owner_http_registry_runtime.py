"""Prewarmed outer-lifetime control for the fixed internal HTTP/auth route.

No parent-side SQL, cold process creation, body/prompt, endpoint override or
native-exit claim comes from an admitted request. Scalar credentials go only to
the primary's fixed authentication operation. An independent prewarmed sealer
survives primary ACK uncertainty, never recreates rows or infers SDK completion.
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
from src.services.owner_http_operation_identity import (
    OwnerHTTPAuthority, OwnerHTTPBinding, _authority, _binding, new_operation_authority,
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


def _binding_wire(binding):
    _binding(binding)
    return {name: getattr(binding, name) for name in OwnerHTTPBinding.__slots__}


def _wire_binding(value):
    if not isinstance(value, dict) or set(value) != set(OwnerHTTPBinding.__slots__):
        raise ValueError('Invalid private outer binding')
    return _binding(OwnerHTTPBinding(*(value[key] for key in OwnerHTTPBinding.__slots__)))


def _valid_authentication(value):
    if (not isinstance(value, dict) or set(value) != {'owner_id', 'session_id', 'status_code'}
            or type(value['status_code']) is not int or value['status_code'] not in (200, 401, 403)):
        return False
    if value['status_code'] in (200, 403):
        return all(type(value[key]) is int and value[key] > 0 for key in ('owner_id', 'session_id'))
    return value['owner_id'] is None and value['session_id'] is None


def _wire_authority(value):
    if not isinstance(value, dict) or set(value) != set(OwnerHTTPBinding.__slots__) | {'exit_capability'}:
        raise ValueError('Invalid private outer authority')
    authority = OwnerHTTPAuthority(OwnerHTTPBinding(*(value[key]
        for key in OwnerHTTPBinding.__slots__)), value['exit_capability'])
    _authority(authority)
    return authority


def _validate_wire_configuration(config):
    if (not isinstance(config, dict) or set(config) != {'database_url', 'role', 'authority'}
            or config['role'] not in ('primary', 'sealer')
            or not isinstance(config['database_url'], str) or not 1 <= len(config['database_url']) <= 8192
            or not config['database_url'].startswith('postgresql+psycopg://')):
        raise ValueError('Invalid private outer registry configuration')
    _wire_authority(config['authority'])


def _validate_configuration(config):
    # Authoritative URL policy runs inside the guarded control worker before
    # app construction or warm-ready. Parent shape checks cannot replace it.
    _validate_wire_configuration(config)
    from sqlalchemy.engine import make_url
    url = make_url(config['database_url'])
    if (url.drivername != 'postgresql+psycopg' or not url.database
            or set(url.query) - {'sslmode', 'sslrootcert', 'sslcert', 'sslkey', 'channel_binding', 'hostaddr'}):
        raise ValueError('Unsupported outer registry database configuration')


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
    _validate_configuration = staticmethod(_validate_wire_configuration)

    @staticmethod
    def _encode(value):
        raw = _PrewarmedInsightsProcess._encode(value)
        if len(raw) > _OuterRegistryProcess._MAX_FRAME_BYTES:
            raise ValueError('Outer registry frame exceeds bound')
        return raw

    def __init__(self, configuration, *, startup_deadline, _defer_ready=False):
        self._seq, self._failed = 0, False
        self._role = configuration['role']
        super().__init__(configuration, startup_deadline=startup_deadline, _defer_ready=_defer_ready)

    def _spawn(self):
        environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP')
            if key in os.environ}
        return subprocess.Popen(_worker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=environment, close_fds=True,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)

    def rpc(self, operation, deadline, **fields):
        allowed = ('prepare', 'bind', 'authenticate-bind') if self._role == 'primary' else ('exit', 'unknown')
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
    Scalar authentication/binding share one committed transaction. Only the
    child binding, never the exit secret, is forwarded by the fixed HTTP caller.
    A source caller cannot use this as a public API.
    """
    def __init__(self, owner, database_url, *, startup_deadline):
        if (not isinstance(owner, _PrewarmedInsightsProcess) or owner._process is None
                or not owner._ready or owner._closed or owner._used
                or not _valid_deadline(startup_deadline, 1)):
            raise ValueError('A live original prewarmed owner is required')
        self._initialize(owner)
        self._start_channels(database_url, startup_deadline=startup_deadline, deferred=True)
        self._finish_startup(startup_deadline=startup_deadline)

    def _initialize(self, owner):
        self._owner, self._process, self._job = owner, owner._process, owner._job
        self._authority = new_operation_authority()
        self._lock = Lock()
        self._primary = self._sealer = None
        self._prepare_attempted = self._prepared = self._bind_attempted = False
        self._result = None
        self._startup_complete = False
        self._channel_owners = {}
        self._channel_roles = {}

    @classmethod
    def _begin_startup(cls, owner, database_url, *, startup_deadline):
        """Begin fixed controls only after this original owner's OS guard.

        Popen/Job ownership remains synchronous; only import/ACK waiting overlaps.
        No control RPC or database query occurs before finish and admission.
        """
        if (not isinstance(owner, _PrewarmedInsightsProcess) or owner._process is None
                or not owner._guard_ready or not owner._startup_open or owner._ready
                or owner._closed or owner._used or owner._process.poll() is not None
                or not _valid_deadline(startup_deadline, 1)):
            raise ValueError('An original guarded startup owner is required')
        registry = cls.__new__(cls)
        registry._initialize(owner)
        registry._start_channels(database_url, startup_deadline=startup_deadline, deferred=True)
        return registry

    def _start_channels(self, database_url, *, startup_deadline, deferred):
        self._startup_deadline = startup_deadline
        try:
            for role, field in (('sealer', '_sealer'), ('primary', '_primary')):
                config = {'database_url': database_url, 'role': role,
                    'authority': _authority_wire(self._authority)}
                try:
                    channel = _OuterRegistryProcess(config, startup_deadline=startup_deadline,
                        _defer_ready=deferred)
                except PreparationUnavailable as error:
                    self._remember_channel(field, getattr(error, 'cleanup_owner', None))
                    raise
                self._remember_channel(field, channel)
        except BaseException:
            # Preserve the composite owner if any close cannot be observed in
            # the original startup budget. Do not orphan a failed Popen owner.
            self._close_channels(startup_deadline)
            unavailable = OuterRegistryUnavailable('Outer registry warmup unconfirmed')
            unavailable.cleanup_owner = self
            raise unavailable from None

    def _remember_channel(self, field, channel):
        setattr(self, field, channel)
        self._channel_roles[field] = channel
        if channel is not None:
            self._channel_owners[id(channel)] = (channel,
                getattr(channel, '_process', None), getattr(channel, '_job', None))

    def _finish_startup(self, *, startup_deadline):
        if self._startup_complete:
            raise OuterRegistryUnavailable('Outer startup was already accepted')
        try:
            if (startup_deadline != self._startup_deadline
                    or not self._original_live() or not self._owner._ready or self._owner._used
                    or not _valid_deadline(startup_deadline, _PrewarmedInsightsProcess.CLEANUP_SECONDS)):
                raise OuterRegistryUnavailable('Original HTTP startup is unconfirmed')
            for channel in (self._sealer, self._primary):
                if not self._startup_channel_healthy(channel) or channel._ready:
                    raise OuterRegistryUnavailable('Original outer startup is unconfirmed')
                channel._finish_warmup(startup_deadline)
                if not self._startup_channel_healthy(channel) or not channel._frames.empty():
                    raise OuterRegistryUnavailable('Original outer startup is unconfirmed')
            if (not self._original_live() or not self._owner._ready or self._owner._used
                    or any(not self._startup_channel_healthy(channel) or not channel._frames.empty()
                        for channel in (self._sealer, self._primary))
                    or monotonic() >= startup_deadline - _PrewarmedInsightsProcess.CLEANUP_SECONDS):
                raise OuterRegistryUnavailable('Outer startup budget expired')
            self._startup_complete = True
        except BaseException:
            self._close_channels(startup_deadline)
            unavailable = OuterRegistryUnavailable('Outer registry warmup unconfirmed')
            unavailable.cleanup_owner = self
            raise unavailable from None

    def _startup_channel_healthy(self, channel):
        original = self._channel_owners.get(id(channel))
        return (original is not None and original[0] is channel
            and any(getattr(self, field) is channel is retained
                for field, retained in self._channel_roles.items())
            and channel._process is original[1] and channel._job is original[2]
            and channel._process.poll() is None and not channel._failed
            and not channel._closed and not channel._used
            and not any(flag.is_set() for flag in
                (channel._invalid, channel._expired, channel._write_failed)))

    def _rpc_channel(self, field):
        original = self._channel_roles.get(field)
        if (original is None or getattr(self, field) is not original
                or not self._startup_channel_healthy(original) or not original._ready):
            raise OuterRegistryUnavailable('Original control channel is unavailable')
        return original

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
            if (not self._startup_complete or self._prepare_attempted or self._result is not None or not self._original_live()
                    or not all(self._startup_channel_healthy(channel) for channel in (self._primary, self._sealer))
                    or self._owner._used or not self._owner._ready):
                raise OuterRegistryUnavailable('Outer preparation is unavailable')
            self._prepare_attempted = True  # before any possible partial write
            value = self._rpc_channel('_primary').rpc('prepare', deadline)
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
            value = self._rpc_channel('_primary').rpc('bind', deadline, user_id=user_id)
            if type(value) is not bool:
                raise OuterRegistryUnavailable('Outer binding is unconfirmed')
            return value
        finally:
            self._lock.release()

    def _original(self):
        return self._owner._process is self._process and self._owner._job is self._job

    def authenticate_and_bind(self, selected_token, *, bind_for_ai, deadline):
        """One scalar-authentication/binding attempt; no user ID from child JSON."""
        if (not isinstance(selected_token, str) or not 1 <= len(selected_token) <= 8192
                or type(bind_for_ai) is not bool):
            raise ValueError('Selected credential required')
        if not self._lock.acquire(blocking=False):
            raise OuterRegistryUnavailable('Concurrent outer lifetime operation denied')
        try:
            if not self._prepared or self._bind_attempted or self._result is not None or not self._original_live():
                raise OuterRegistryUnavailable('Outer authentication unavailable')
            self._bind_attempted = True
            value = self._rpc_channel('_primary').rpc('authenticate-bind', deadline,
                selected_token=selected_token, bind_for_ai=bind_for_ai)
            if not _valid_authentication(value):
                raise OuterRegistryUnavailable('Outer authentication unconfirmed')
            return value
        finally:
            self._lock.release()

    def _original_live(self):
        return (self._original() and not self._owner._closed and not self._owner._expired.is_set()
            and not self._owner._invalid.is_set() and self._process.poll() is None)

    def _close(self, channel, deadline):
        if channel is None:
            return True
        original = self._channel_owners.get(id(channel))
        if original is None and channel is not self._owner:
            return False  # never close an unowned replacement channel
        if original is not None and (channel is not original[0]
                or channel._process is not original[1] or channel._job is not original[2]):
            # Never follow substituted mutable channel pointers during cleanup.
            # Best-effort stop only the retained original, with no fake proof
            # about its reader/writer, Job or replacement resources.
            try:
                original[1].kill()
                original[1].wait(timeout=max(0, deadline - monotonic()))
            except Exception:
                pass
            return False
        if not _valid_deadline(deadline):
            channel._kill()
            return False
        try:
            return channel.close(deadline=deadline) is True
        except Exception:
            channel._kill()
            return False

    def _close_channels(self, deadline):
        primary = self._close_role('_primary', deadline)
        sealer = self._close_role('_sealer', deadline)
        return primary and sealer

    def _close_role(self, field, deadline):
        original = self._channel_roles.get(field)
        cleaned = self._close(original, deadline)
        return cleaned and getattr(self, field) is original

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
            # Preserve one absolute budget even on short denial/stall paths.
            # Keep most of the available tail for the independent sealer, but
            # do not manufacture an already-expired native cleanup deadline.
            native_deadline = deadline - min(1.75, max(0, deadline - monotonic()) * 0.6)
            primary_clean = self._close_role('_primary', native_deadline)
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
            sealer = self._channel_roles.get('_sealer')
            if self._prepare_attempted and sealer is not None and self._sealer is sealer:
                try:
                    sealer = self._rpc_channel('_sealer')
                    value = sealer.rpc('exit' if exited and primary_clean else 'unknown',
                        deadline - min(0.25, max(0, deadline - monotonic()) * 0.2))
                    confirmed = exited and primary_clean and _valid_status(value, confirmed=True)
                    if not _valid_status(value, confirmed=bool(confirmed)):
                        value, confirmed = None, False
                except Exception:
                    value, confirmed = None, False
            sealer_clean = self._close_role('_sealer', deadline)
            cleaned = owner_clean and primary_clean and sealer_clean and original
            confirmed = confirmed and cleaned and monotonic() < deadline
            self._result = OuterLifetimeOutcome('confirmed' if confirmed else 'unconfirmed',
                'OUTER_EXIT_RECORDED' if confirmed else 'OUTER_LIFETIME_UNCONFIRMED',
                self._prepare_attempted, exited, cleaned, value)
            return self._result
        finally:
            self._lock.release()
