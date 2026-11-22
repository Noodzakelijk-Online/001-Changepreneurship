"""Prewarmed, one-shot owner for actual insights preparation; HTTP-unactivated.

Warm outside request admission: Popen itself has platform interruption limits.
prepare() never spawns, performs SQL/Redis or invokes arbitrary callbacks. Its
single absolute deadline includes private IPC, operation exit and cleanup. This
first internal operation is not the whole metered workflow or HTTP middleware.
"""
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import re
import subprocess
import sys
from threading import Event, Lock, Thread
from time import monotonic

from src.services.ai_native_runtime import _WindowsJob, _join_owned_threads

MAX_FRAME_BYTES = 2_097_152
CONFIG_KEYS = frozenset({'database_url', 'redis_url', 'secret_key', 'provider',
    'model', 'api_key', 'input_rate', 'output_rate', 'operator_stop'})
_OUTCOME_FIELDS = ('status', 'reason', 'input_attempted', 'local_exit_confirmed',
    'cleanup_confirmed', '_value_json')


class PreparationUnavailable(RuntimeError):
    """Private preparation startup/protocol is unavailable, never a retry ACK."""


class PreparationOutcome:
    """Private immutable observation, not a public report or financial receipt."""
    __slots__ = _OUTCOME_FIELDS

    def __init__(self, status, reason, attempted, exited, cleaned, value=None):
        for name, item in zip(_OUTCOME_FIELDS, (status, reason, attempted, exited,
                cleaned, json.dumps(value, ensure_ascii=True, allow_nan=False)), strict=True):
            object.__setattr__(self, name, item)

    def __setattr__(self, _name, _value):
        raise AttributeError('Preparation observations are immutable')

    def __delattr__(self, _name):
        raise AttributeError('Preparation observations are immutable')

    def __repr__(self):
        return 'PreparationOutcome()'

    def __bool__(self):
        raise TypeError('Inspect the explicit preparation status')

    @property
    def value(self):
        return json.loads(self._value_json)


def _worker_command():
    worker = Path(__file__).with_name('insights_preparation_worker.py').resolve(strict=True)
    return [sys.executable, '-I', '-B', '-u', str(worker), str(os.getpid())]


def _spawn_worker():
    environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ}
    return subprocess.Popen(_worker_command(), stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=environment,
        close_fds=True, creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)


def _valid_deadline(deadline, minimum=0):
    return (type(deadline) in (int, float) and math.isfinite(deadline)
        and minimum < deadline - monotonic() <= 120)


def validate_configuration(config):
    if (not isinstance(config, dict) or set(config) != CONFIG_KEYS
            or any(not isinstance(value, str) or len(value) > 8192 for value in config.values())
            or not config['database_url'].startswith('postgresql+psycopg://')
            or not 16 <= len(config['secret_key']) <= 8192
            or config['provider'] not in ('groq', 'mock')):
        raise ValueError('Invalid private preparation configuration')


def _finite_float(raw):
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError('Nonfinite preparation number')
    return value


def _reject_constant(_raw):
    raise ValueError('Invalid preparation number')


def _valid_reply(reply):
    if (not isinstance(reply, dict) or set(reply) != {'kind', 'value'}
            or reply['kind'] not in ('prepared', 'denied', 'unavailable')
            or not isinstance(reply['value'], dict)):
        return False
    value = reply['value']
    if reply['kind'] != 'prepared':
        return (set(value) == {'status_code'} and type(value['status_code']) is int
            and value['status_code'] in ((401, 403, 404) if reply['kind'] == 'denied' else (500, 503)))
    if (set(value) != {'owner_id', 'assessment', 'prompt', 'attempt_key',
            'cache_available', 'cached_report', 'usage_quote'}
            or type(value['owner_id']) is not int or value['owner_id'] <= 0
            or not isinstance(value['assessment'], dict)
            or set(value['assessment']) != {'phases', 'responses'}
            or not isinstance(value['assessment']['phases'], list)
            or not isinstance(value['assessment']['responses'], dict)
            or not isinstance(value['prompt'], dict)
            or set(value['prompt']) != {'system', 'user', 'context'}
            or any(not isinstance(value['prompt'][key], str) for key in ('system', 'user'))
            or value['prompt']['context'] is not None and not isinstance(value['prompt']['context'], dict)
            or not isinstance(value['attempt_key'], str) or not 1 <= len(value['attempt_key']) <= 128
            or type(value['cache_available']) is not bool
            or value['cached_report'] is not None and not isinstance(value['cached_report'], dict)
            or not isinstance(value['usage_quote'], dict)):
        return False
    usage = value['usage_quote']
    if (set(usage) != {'input_tokens', 'output_tokens', 'actual_cost_eur'}
            or any(type(usage[key]) is not int or not 0 < usage[key] <= 2**31 - 1
                for key in ('input_tokens', 'output_tokens'))
            or not isinstance(usage['actual_cost_eur'], str) or len(usage['actual_cost_eur']) > 128
            or re.fullmatch(r'[1-9][0-9]{0,63}(?:/[1-9][0-9]{0,63})?', usage['actual_cost_eur']) is None):
        return False
    from fractions import Fraction
    try:
        # Only bounded canonical rational syntax reaches numeric conversion;
        # even a short exponent string could otherwise request giant integers.
        return str(Fraction(usage['actual_cost_eur'])) == usage['actual_cost_eur']
    except (ValueError, ZeroDivisionError):
        return False


class _PrewarmedInsightsProcess:
    """Shared private lifetime for preparation and owned HTTP operations.

    Callers own explicit idle-worker close and worker-lifecycle integration.
    Concurrent/reused admission fails locally; there is no reconnect/replay or
    in-process fallback. No user credentials are sent until OS guard readiness.
    """
    CLEANUP_SECONDS = 0.5
    _BOOTSTRAP = b'CP-INSIGHTS-PREPARE-1\n'
    _MAX_REPLY_FRAMES = 4
    _MAX_FRAME_BYTES = MAX_FRAME_BYTES

    @staticmethod
    def _validate_configuration(configuration):
        validate_configuration(configuration)

    @staticmethod
    def _configuration_frame(configuration, startup_work_deadline):
        return configuration

    def _spawn(self):
        return _spawn_worker()

    def _after_configuration_sent(self, configuration, startup_deadline):
        """Fixed subclass startup work; never called from request admission."""

    def __init__(self, configuration, *, startup_deadline, _defer_ready=False):
        self._validate_configuration(configuration)
        if sys.platform not in ('linux', 'win32') or not _valid_deadline(startup_deadline, self.CLEANUP_SECONDS + 0.1):
            raise ValueError('Invalid preparation startup budget/platform')
        raw = self._encode(self._configuration_frame(configuration, startup_deadline - self.CLEANUP_SECONDS))
        self._startup_deadline = startup_deadline
        self._process = self._job = self._reader = self._writer = self._watchdog = None
        self._frames, self._invalid, self._write_failed = Queue(maxsize=4), Event(), Event()
        self._finished, self._expired, self._eof = Event(), Event(), Event()
        self._ownership = Lock()
        self._used = self._ready = self._closed = False
        self._guard_ready = False
        self._startup_open = True
        self._spawn_attempted = False
        self._job_close_unconfirmed = False
        self.local_exit_confirmed = self.cleanup_confirmed = False
        startup_work_deadline = startup_deadline - self.CLEANUP_SECONDS
        try:
            self._spawn_attempted = True
            self._process = self._spawn()
            if sys.platform == 'win32':
                self._job = _WindowsJob()
                self._job.assign(self._process)
            self._reader = Thread(target=self._read, name='cp-insights-preparation-reader', daemon=True)
            self._reader.start()
            self._send(self._BOOTSTRAP, startup_work_deadline)
            guard = self._receive(startup_work_deadline)
            if guard != {'kind': 'guard-ready', 'version': 1} or type(guard.get('version')) is not int:
                raise PreparationUnavailable('Preparation guard unavailable')
            self._guard_ready = True
            self._send(raw, startup_work_deadline)
            self._after_configuration_sent(configuration, startup_deadline)
            if not _defer_ready:
                self._finish_warmup(startup_deadline)
        except BaseException:
            self._shutdown(startup_deadline)
            unavailable = PreparationUnavailable('Preparation warmup unconfirmed')
            # Popen startup itself cannot be interrupted portably. Preserve its
            # resource owner for explicit later reaping if warmup cleanup could
            # not be observed within the startup budget. No new work is allowed.
            unavailable.cleanup_owner = self
            raise unavailable from None
        finally:
            self._startup_open = False

    def _finish_warmup(self, startup_deadline):
        """Accept the original warm ACK once, retaining the original reserve."""
        if (startup_deadline != self._startup_deadline
                or not self._guard_ready or self._ready or self._used or self._closed
                or not _valid_deadline(startup_deadline, self.CLEANUP_SECONDS)):
            raise PreparationUnavailable('Preparation warmup unavailable')
        warm = self._receive(startup_deadline - self.CLEANUP_SECONDS)
        if warm != {'kind': 'warm-ready', 'version': 1} or type(warm.get('version')) is not int:
            raise PreparationUnavailable('Preparation warmup unavailable')
        self._ready = True

    @staticmethod
    def _encode(value):
        raw = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode() + b'\n'
        if len(raw) > MAX_FRAME_BYTES:
            raise ValueError('Preparation frame exceeds bound')
        return raw

    def _kill(self):
        if self._process is not None:
            try:
                self._process.kill()
            except OSError:
                pass

    def _read(self):
        try:
            for _ in range(self._MAX_REPLY_FRAMES):
                raw = self._process.stdout.readline(self._MAX_FRAME_BYTES + 1)
                if not raw:
                    self._eof.set()
                    self._frames.put_nowait(None)
                    return
                if len(raw) > self._MAX_FRAME_BYTES or not raw.endswith(b'\n'):
                    raise ValueError('Invalid preparation reply')
                self._frames.put_nowait(json.loads(raw.decode('utf-8', errors='strict'),
                    parse_float=_finite_float, parse_constant=_reject_constant))
            raise ValueError('Unexpected preparation frames')
        except Exception:
            self._invalid.set()

    def _send(self, raw, deadline):
        if self._writer is not None and self._writer.is_alive():
            raise PreparationUnavailable('Preparation write ownership unavailable')

        def write():
            try:
                self._process.stdin.write(raw)
                self._process.stdin.flush()
            except Exception:
                self._write_failed.set()

        self._writer = Thread(target=write, name='cp-insights-preparation-writer', daemon=True)
        self._writer.start()
        self._writer.join(max(0.0, deadline - monotonic()))
        if self._writer.is_alive() or self._write_failed.is_set() or monotonic() >= deadline:
            raise PreparationUnavailable('Preparation write completion unconfirmed')

    def _receive(self, deadline):
        while monotonic() < deadline:
            if self._invalid.is_set() or self._write_failed.is_set() or self._expired.is_set():
                break
            try:
                value = self._frames.get(timeout=min(0.02, max(0.001, deadline - monotonic())))
            except Empty:
                continue
            if value is None or monotonic() >= deadline:
                break
            return value
        raise PreparationUnavailable('Preparation acknowledgement unavailable')

    def _shutdown(self, deadline):
        if self._closed and self.cleanup_confirmed:
            return self.cleanup_confirmed
        self._closed = True
        self._ready = False
        if (self._process is not None and self._eof.is_set()
                and not self._invalid.is_set() and not self._expired.is_set()
                and self._process.poll() is None):
            try:
                self._process.wait(timeout=min(0.25, max(0.0, deadline - monotonic())))
            except Exception:
                pass
        if self._process is None or self._process.poll() is None:
            self._kill()
        exited = not self._spawn_attempted
        if self._process is not None:
            try:
                self._process.wait(timeout=max(0.0, deadline - monotonic()))
                exited = True
            except Exception:
                exited = False
        self.local_exit_confirmed = exited
        self._finished.set()
        threads_cleaned = _join_owned_threads((self._watchdog, self._writer, self._reader), deadline)
        cleaned = threads_cleaned
        if self._job is not None:
            try:
                self._job.close()
            except Exception:
                self._job_close_unconfirmed = True
        if self._job_close_unconfirmed:
            cleaned = False  # a later handleless no-op is not close evidence
        if self._process is not None and exited and threads_cleaned:
            for stream in (self._process.stdin, self._process.stdout):
                try:
                    stream.close()
                except Exception:
                    cleaned = False
        self.cleanup_confirmed = exited and cleaned
        return self.cleanup_confirmed

    def close(self, *, deadline):
        if not _valid_deadline(deadline):
            raise ValueError('Invalid preparation cleanup budget')
        if not self._ownership.acquire(blocking=False):
            self._kill()
            return False  # operation owner must confirm its own cleanup
        try:
            return self._shutdown(deadline)
        finally:
            self._ownership.release()

    def _arm_deadline(self, work_deadline):
        def watchdog():
            if not self._finished.wait(max(0.0, work_deadline - monotonic())):
                self._expired.set()
                self._kill()

        self._watchdog = Thread(target=watchdog, name='cp-insights-owner-watchdog', daemon=True)
        self._watchdog.start()


class InsightsPreparationRunner(_PrewarmedInsightsProcess):
    """One actual preparation operation, never cold-spawned on admission."""

    def prepare(self, session_token, *, deadline):
        if (not isinstance(session_token, str) or len(session_token) > 4096
                or not _valid_deadline(deadline, self.CLEANUP_SECONDS + 0.1)):
            raise ValueError('Invalid preparation request/budget')
        raw = self._encode({'op': 'prepare', 'session_token': session_token, 'deadline': deadline})
        if not self._ownership.acquire(blocking=False):
            raise PreparationUnavailable('Concurrent preparation admission denied')
        attempted, value, status, reason = False, None, 'unconfirmed', 'CONTROL_UNAVAILABLE'
        try:
            if self._used or self._closed or not self._ready:
                raise PreparationUnavailable('Preparation worker is not available')
            self._used, self._ready = True, False
            work_deadline = deadline - self.CLEANUP_SECONDS

            self._arm_deadline(work_deadline)
            attempted = True  # before any possible partial private-input write
            self._send(raw, work_deadline)
            reply = self._receive(work_deadline)
            if not _valid_reply(reply):
                raise PreparationUnavailable('Invalid preparation result')
            code = self._process.wait(timeout=max(0.0, work_deadline - monotonic()))
            if code != 0 or monotonic() >= work_deadline or self._expired.is_set():
                raise PreparationUnavailable('Preparation completion unconfirmed')
            status, value, reason = reply['kind'], reply['value'], 'COMPLETED'
        except Exception:
            status, value = 'unconfirmed', None
        finally:
            self._shutdown(deadline)
            self._ownership.release()
        if (not self.local_exit_confirmed or not self.cleanup_confirmed or self._invalid.is_set()
                or monotonic() >= deadline or self._expired.is_set()):
            status, value, reason = 'unconfirmed', None, 'DEADLINE_OR_CLEANUP'
        try:
            result = PreparationOutcome(status, reason, attempted,
                self.local_exit_confirmed, self.cleanup_confirmed, value)
        except (TypeError, ValueError, OverflowError, RecursionError):
            return PreparationOutcome('unconfirmed', 'INVALID_RESULT', attempted,
                self.local_exit_confirmed, self.cleanup_confirmed)
        # Private result encoding is work too; never accept an expired value
        # merely because the earlier native/IPC/cleanup check was timely.
        if monotonic() >= deadline:
            return PreparationOutcome('unconfirmed', 'DEADLINE_OR_CLEANUP', attempted,
                self.local_exit_confirmed, self.cleanup_confirmed)
        return result
