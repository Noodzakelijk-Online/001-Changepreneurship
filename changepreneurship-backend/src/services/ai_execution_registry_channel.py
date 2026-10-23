"""Bounded private registry RPC; no arbitrary SQL, endpoint or user commands."""
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from threading import Event, Lock, Thread
from time import monotonic
from uuid import UUID, uuid4

from src.services.ai_execution_service import ExecutionClaim
from src.services.ai_native_runtime import _WindowsJob, _join_owned_threads

MAX_FRAME_BYTES = 16_384


class RegistryUnavailable(RuntimeError):
    """A missing mutation ACK is uncertain, never permission to retry/refund."""


def _registry_command():
    script = Path(__file__).with_name('ai_execution_registry_worker.py').resolve(strict=True)
    return [sys.executable, '-I', '-B', '-u', str(script), str(os.getpid())]


def _spawn_registry():
    environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ}
    return subprocess.Popen(_registry_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, close_fds=True, env=environment,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)


class RegistryChannel:
    """One owner/incarnation/claim, one outstanding sequential RPC, one lifetime.

    Config/claim material only crosses private bounded pipes. The channel has
    no reconnect/retry operation; a failed exchange permanently fences it.
    Popen creation itself retains documented platform interruption limits.
    """
    def __init__(self, database_url, user_id, reservation_id, attempt_key, *, deadline, outer_binding=None):
        if (sys.platform not in ('win32', 'linux') or type(deadline) not in (int, float)
                or not math.isfinite(deadline) or not 0 < deadline - monotonic() <= 120):
            raise ValueError('Invalid registry lifetime budget')
        if (not isinstance(database_url, str) or not 1 <= len(database_url) <= 8192
                or not isinstance(attempt_key, str) or not 1 <= len(attempt_key) <= 128
                or any(type(value) is not int or value <= 0 for value in (user_id, reservation_id))):
            raise ValueError('Invalid registry configuration')
        self.deadline = deadline
        self.incarnation = str(uuid4())
        self.claim = None
        self._process = self._job = self._reader = self._writer = self._watchdog = None
        self._frames, self._invalid, self._write_failed = Queue(maxsize=2), Event(), Event()
        self._finished, self._expired = Event(), Event()
        self._lock, self._seq, self._failed, self._closed = Lock(), 0, False, False
        self._spawn_attempted = False
        self.cleanup_confirmed = False
        config = {'database_url': database_url, 'user_id': user_id, 'reservation_id': reservation_id,
            'attempt_key': attempt_key, 'incarnation': self.incarnation}
        if outer_binding is not None:
            from src.services.owner_http_registry_runtime import _binding_wire
            config['outer_binding'] = _binding_wire(outer_binding)
        raw = self._encode(config)
        startup_deadline = min(deadline - 0.25, monotonic() + 5)
        try:
            self._spawn_attempted = True
            self._process = _spawn_registry()

            def watchdog():
                if not self._finished.wait(max(0.0, self.deadline - 0.25 - monotonic())):
                    self._expired.set()
                    self._kill()

            self._watchdog = Thread(target=watchdog, name='cp-registry-watchdog', daemon=True)
            self._watchdog.start()
            if sys.platform == 'win32':
                self._job = _WindowsJob()
                self._job.assign(self._process)
            self._reader = Thread(target=self._read, name='cp-registry-reader', daemon=True)
            self._reader.start()
            self._write(b'CP-REGISTRY-1\n')
            ready = self._receive(startup_deadline)
            if ready != {'kind': 'ready', 'version': 1} or type(ready.get('version')) is not int:
                raise RegistryUnavailable('Registry bootstrap unavailable')
            self._join_writer(startup_deadline)
            self._write(raw)
            result = self._receive(startup_deadline)
            if (not isinstance(result, dict) or set(result) != {'kind', 'seq', 'execution_id', 'token'}
                    or result['kind'] != 'prepared' or type(result['seq']) is not int or result['seq'] != 0
                    or not isinstance(result['token'], str) or not 32 <= len(result['token']) <= 128):
                raise RegistryUnavailable('Registry preparation unconfirmed')
            self.claim = ExecutionClaim(str(UUID(result['execution_id'])), result['token'])
            self._join_writer(startup_deadline)
        except BaseException:
            self._failed = True
            self.close()
            raise RegistryUnavailable('Registry preparation unconfirmed') from None

    @staticmethod
    def _encode(value):
        raw = json.dumps(value, allow_nan=False, separators=(',', ':')).encode('utf-8') + b'\n'
        if len(raw) > MAX_FRAME_BYTES:
            raise ValueError('Registry configuration exceeds bound')
        return raw

    def _kill(self):
        if self._process is not None:
            try:
                self._process.kill()
            except OSError:
                pass

    def _read(self):
        try:
            while True:
                raw = self._process.stdout.readline(MAX_FRAME_BYTES + 1)
                if not raw:
                    self._frames.put_nowait(None)
                    return
                if len(raw) > MAX_FRAME_BYTES or not raw.endswith(b'\n'):
                    raise ValueError('Invalid registry reply')
                self._frames.put_nowait(json.loads(raw.decode('utf-8', errors='strict')))
        except Exception:
            self._invalid.set()

    def _write(self, raw):
        if self._writer is not None and self._writer.is_alive():
            raise RegistryUnavailable('Registry write ownership unavailable')

        def write():
            try:
                self._process.stdin.write(raw)
                self._process.stdin.flush()
            except Exception:
                self._write_failed.set()

        self._writer = Thread(target=write, name='cp-registry-writer', daemon=True)
        self._writer.start()

    def _receive(self, deadline):
        while monotonic() < deadline:
            if self._invalid.is_set() or self._write_failed.is_set() or self._expired.is_set():
                break
            try:
                reply = self._frames.get(timeout=min(0.02, max(0.001, deadline - monotonic())))
            except Empty:
                continue
            if reply is None:
                break
            if monotonic() >= deadline or self._expired.is_set():
                break
            return reply
        raise RegistryUnavailable('Registry acknowledgement unavailable')

    def _join_writer(self, deadline):
        self._writer.join(max(0.0, deadline - monotonic()))
        if (self._writer.is_alive() or self._write_failed.is_set()
                or self._expired.is_set() or monotonic() >= deadline):
            raise RegistryUnavailable('Registry write completion unconfirmed')

    def _exchange(self, operation, deadline, **fields):
        if not self._lock.acquire(blocking=False):
            self._failed = True
            self._kill()
            raise RegistryUnavailable('Concurrent registry operation denied')
        try:
            if self._failed or self._closed or monotonic() >= deadline:
                raise RegistryUnavailable('Registry unavailable')
            self._seq += 1
            limit = min(deadline, self.deadline - 0.25, monotonic() + 1.5)
            self._write(self._encode({'op': operation, 'seq': self._seq, **fields}))
            reply = self._receive(limit)
            self._join_writer(limit)
            if (not isinstance(reply, dict) or set(reply) != {'kind', 'seq', 'value'}
                    or reply['kind'] != 'ok' or type(reply['seq']) is not int or reply['seq'] != self._seq):
                raise RegistryUnavailable('Registry operation unconfirmed')
            return reply['value']
        except BaseException:
            self._failed = True
            self._kill()
            raise RegistryUnavailable('Registry operation unconfirmed') from None
        finally:
            self._lock.release()

    def admit(self, deadline):
        value = self._exchange('admit', deadline)
        if type(value) is not bool:
            self._failed = True
            self._kill()
            raise RegistryUnavailable('Registry admission unconfirmed')
        return value

    def stop_requested(self, deadline):
        value = self._exchange('poll', deadline)
        if type(value) is not bool:
            self._failed = True
            self._kill()
            raise RegistryUnavailable('Registry control state unconfirmed')
        return value

    def finish(self, native, deadline):
        if native.local_exit_confirmed and native.cleanup_confirmed:
            return self._exchange('exit', deadline, provider_outcome=native.provider_outcome,
                input_attempted=native.input_attempted)
        return self._exchange('unknown', deadline)

    def close(self):
        if self._closed:
            return self.cleanup_confirmed
        self._closed = True
        confirmed = not self._spawn_attempted
        self._kill()
        if self._process is not None:
            try:
                self._process.wait(timeout=max(0.0, self.deadline - monotonic()))
                confirmed = True
            except Exception:
                confirmed = False
        self._finished.set()
        if not _join_owned_threads((self._watchdog, self._writer, self._reader), self.deadline):
            confirmed = False
        if self._job is not None:
            try:
                self._job.close()
            except Exception:
                confirmed = False
        if self._process is not None and confirmed:
            for stream in (self._process.stdin, self._process.stdout):
                try:
                    stream.close()
                except Exception:
                    confirmed = False
        self.cleanup_confirmed = confirmed
        return confirmed
