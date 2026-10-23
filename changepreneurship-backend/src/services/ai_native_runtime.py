"""Owned native SDK execution; not yet activated by the metered route.

Admission/stop callbacks belong to the trusted durable controller and MUST obey
their supplied absolute deadline. A native watchdog still kills the SDK child
if a callback blocks, but cannot make a blocked caller/database return on time.
The full request budget/registry/financial integration remains a separate gate.
"""
import ctypes
from dataclasses import dataclass, field
import json
import math
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from threading import Event, Thread
from time import monotonic

MAX_REQUEST_BYTES = 1_048_576
MAX_RESPONSE_BYTES = 262_144
_POLL_SECONDS = 0.02


@dataclass(frozen=True)
class NativeOutcome:
    provider_outcome: str
    reason: str
    input_attempted: bool
    local_exit_confirmed: bool
    cleanup_confirmed: bool
    response: dict | None = field(default=None, repr=False)


class _WindowsJob:
    def __init__(self):
        class Basic(ctypes.Structure):
            _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64),
                ('flags', ctypes.c_uint32), ('minimum_working_set', ctypes.c_size_t),
                ('maximum_working_set', ctypes.c_size_t), ('active_processes', ctypes.c_uint32),
                ('affinity', ctypes.c_size_t), ('priority', ctypes.c_uint32), ('scheduling', ctypes.c_uint32)]

        class Extended(ctypes.Structure):
            _fields_ = [('basic', Basic), ('io', ctypes.c_uint64 * 6),
                ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process_memory', ctypes.c_size_t), ('peak_job_memory', ctypes.c_size_t)]

        self.kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        for name, arguments, result in (
            ('CreateJobObjectW', [ctypes.c_void_p, ctypes.c_wchar_p], ctypes.c_void_p),
            ('SetInformationJobObject', [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32], ctypes.c_int),
            ('AssignProcessToJobObject', [ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int),
            ('CloseHandle', [ctypes.c_void_p], ctypes.c_int),
        ):
            function = getattr(self.kernel, name)
            function.argtypes, function.restype = arguments, result
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise OSError('Worker Job unavailable')
        limits = Extended()
        limits.basic.flags = 0x2000  # KILL_ON_JOB_CLOSE, no breakaway
        if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            self.close()
            raise OSError('Worker Job configuration unavailable')

    def assign(self, process):
        # Popen's retained Windows handle, not OpenProcess on a reusable PID.
        if not self.kernel.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise OSError('Worker Job assignment unavailable')

    def close(self):
        if self.handle:
            handle, self.handle = self.handle, None
            if not self.kernel.CloseHandle(handle):
                raise OSError('Worker Job close unconfirmed')


def _worker_command():
    worker = Path(__file__).with_name('ai_network_worker.py').resolve(strict=True)
    return [sys.executable, '-I', '-B', '-u', str(worker), str(os.getpid())]


def _spawn_worker():
    environment = {name: os.environ[name] for name in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if name in os.environ}
    return subprocess.Popen(_worker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, env=environment, close_fds=True,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)


def _read_frames(stream, frames, invalid, stopped):
    try:
        for _ in range(3):
            raw = stream.readline(MAX_RESPONSE_BYTES + 1)
            if not raw:
                frames.put_nowait(None)
                return
            if len(raw) > MAX_RESPONSE_BYTES or not raw.endswith(b'\n'):
                invalid.set()
                return
            frames.put_nowait(json.loads(raw.decode('utf-8', errors='strict')))
        invalid.set()  # only ready + one result + EOF are valid
    except Exception:
        invalid.set()
    finally:
        stopped.set()


def _join_owned_threads(threads, deadline):
    """Best effort for every owned thread, including refused Thread.start().

    Public Thread.ident remains set after exit; None plus not-alive identifies
    a never-started object with no running pipe owner to join. Other join
    failures remain unconfirmed but cannot skip the remaining cleanup steps.
    """
    confirmed = True
    for thread in threads:
        if thread is None:
            continue
        try:
            if thread.ident is not None or thread.is_alive():
                thread.join(max(0.0, deadline - monotonic()))
        except Exception:
            confirmed = False
        if thread.is_alive():
            confirmed = False
    return confirmed


def run_groq_worker(request, api_key, *, deadline, admit, stop_requested, cleanup_seconds=1.0):
    """Run one bounded SDK child; callbacks receive the absolute work deadline.

    Only trusted application code may supply callbacks. There is no worker
    command, arbitrary endpoint, key environment or bypass flag in this API.
    Results never authorize settlement/refund by themselves. UNKNOWN is sticky
    for partial transmission, failed protocol, SDK failure or unconfirmed exit.
    """
    now = monotonic()
    if (sys.platform not in ('win32', 'linux') or type(deadline) not in (int, float)
            or not math.isfinite(deadline) or not 0 < deadline - now <= 120
            or type(cleanup_seconds) not in (int, float) or not math.isfinite(cleanup_seconds)
            or not 0.1 <= cleanup_seconds <= 5 or not callable(admit) or not callable(stop_requested)):
        raise ValueError('Invalid native execution budget/platform')
    # Same validation without importing app/SDK or transmitting inputs.
    from importlib.util import module_from_spec, spec_from_file_location
    specification = spec_from_file_location('_cp_ai_frame_validation', Path(__file__).with_name('ai_network_worker.py'))
    validation = module_from_spec(specification)
    specification.loader.exec_module(validation)
    validation.validate_frame({'api_key': api_key, 'request': request, 'remaining_seconds': min(120, deadline - now)})
    if len(json.dumps({'api_key': api_key, 'request': request, 'remaining_seconds': 120.0},
            ensure_ascii=True, allow_nan=False).encode('utf-8')) + 1 > MAX_REQUEST_BYTES:
        raise ValueError('Worker request exceeds bound')

    work_deadline = deadline - cleanup_seconds
    process = job = reader = writer = watchdog = None
    frames, invalid, read_stopped, write_failed, finished, expired = Queue(maxsize=3), Event(), Event(), Event(), Event(), Event()
    input_attempted, exit_confirmed, cleanup_confirmed = False, True, True
    response, reason = None, 'DEADLINE'

    def remaining():
        return max(0.0, deadline - monotonic())

    def stopped():
        nonlocal reason
        if expired.is_set() or monotonic() >= work_deadline:
            reason = 'DEADLINE'
            return True
        try:
            if stop_requested(work_deadline) is not False:
                reason = 'STOP_REQUESTED'
                return True
        except Exception:
            reason = 'STATE_UNAVAILABLE'
            return True
        return False

    def write(data):
        try:
            process.stdin.write(data)
            process.stdin.flush()
        except Exception:
            write_failed.set()

    try:
        if not stopped():
            # A launch exception without a returned OS handle is not observed
            # exit evidence, even though no sensitive frame was attempted.
            exit_confirmed, cleanup_confirmed = False, False
            process = _spawn_worker()
            cleanup_confirmed = True

            def watch_deadline():
                if not finished.wait(max(0.0, work_deadline - monotonic())):
                    expired.set()
                    try:
                        process.kill()
                    except OSError:
                        pass

            watchdog = Thread(target=watch_deadline, name='cp-ai-watchdog', daemon=True)
            watchdog.start()
            if sys.platform == 'win32':
                job = _WindowsJob()
                job.assign(process)
            reader = Thread(target=_read_frames, args=(process.stdout, frames, invalid, read_stopped), name='cp-ai-reader', daemon=True)
            reader.start()
            writer = Thread(target=write, args=(b'CP-AI-1\n',), name='cp-ai-bootstrap', daemon=True)
            writer.start()
            ready, eof = False, False
            while not stopped():
                if invalid.is_set() or write_failed.is_set():
                    reason = 'IPC_ERROR'
                    break
                try:
                    frame = frames.get(timeout=min(_POLL_SECONDS, max(0.001, work_deadline - monotonic())))
                except Empty:
                    if read_stopped.is_set() and process.poll() is not None:
                        reason = 'WORKER_EXIT'
                        break
                    continue
                if frame is None:
                    eof = True
                elif not ready:
                    if (frame != {'kind': 'ready', 'version': 1}
                            or type(frame.get('version')) is not int):
                        reason = 'IPC_ERROR'
                        break
                    ready = True
                    writer.join(max(0.0, work_deadline - monotonic()))
                    if writer.is_alive() or write_failed.is_set() or stopped():
                        break
                    try:
                        permitted = admit(work_deadline) is True
                    except Exception:
                        reason = 'STATE_UNAVAILABLE'
                        break
                    if not permitted:
                        reason = 'ADMISSION_DENIED'
                        break
                    # Admission permission is not proof of input transmission.
                    if stopped():
                        break
                    payload = json.dumps({'api_key': api_key, 'request': request,
                        'remaining_seconds': max(0.001, work_deadline - monotonic())},
                        ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('utf-8') + b'\n'
                    input_attempted = True  # BEFORE first write, including partial failures
                    writer = Thread(target=write, args=(payload,), name='cp-ai-input', daemon=True)
                    writer.start()
                elif response is not None or not input_attempted:
                    reason = 'IPC_ERROR'
                    break
                elif isinstance(frame, dict) and set(frame) == {'kind', 'code'} and frame == {'kind': 'unknown', 'code': 'sdk_error'}:
                    reason = 'SDK_ERROR'
                    break
                elif (isinstance(frame, dict) and set(frame) == {'kind', 'content', 'input_tokens', 'output_tokens'}
                        and frame['kind'] == 'response' and isinstance(frame['content'], str)
                        and all(type(frame[key]) is int and 0 <= frame[key] <= 2**31 - 1 for key in ('input_tokens', 'output_tokens'))):
                    response = frame
                else:
                    reason = 'IPC_ERROR'
                    break
                if eof:
                    try:
                        code = process.wait(timeout=max(0.001, work_deadline - monotonic()))
                    except subprocess.TimeoutExpired:
                        reason = 'DEADLINE'
                        break
                    if monotonic() >= work_deadline or expired.is_set():
                        reason = 'DEADLINE'
                    else:
                        reason = 'COMPLETED' if code == 0 and response is not None else 'WORKER_EXIT'
                    break
    except Exception:
        reason = 'LOCAL_ERROR'
    finally:
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=remaining())
                exit_confirmed = True
            except Exception:
                exit_confirmed, cleanup_confirmed = False, False
        finished.set()
        if not _join_owned_threads((watchdog, writer, reader), deadline):
            cleanup_confirmed = False
        if job is not None:
            try:
                job.close()
            except Exception:
                cleanup_confirmed = False
        # Never acquire buffered pipe locks while another thread might own them.
        if process is not None and exit_confirmed and cleanup_confirmed:
            for stream in (process.stdin, process.stdout):
                try:
                    stream.close()
                except Exception:
                    cleanup_confirmed = False
    if not exit_confirmed or not cleanup_confirmed:
        return NativeOutcome('UNKNOWN', 'CLEANUP_UNCONFIRMED', input_attempted, exit_confirmed, cleanup_confirmed)
    if reason == 'COMPLETED' and not invalid.is_set() and not write_failed.is_set() and not expired.is_set():
        return NativeOutcome('SUCCEEDED', reason, input_attempted, True, True, response)
    return NativeOutcome('UNKNOWN' if input_attempted else 'NOT_DISPATCHED', reason, input_attempted, True, True)
