"""Native parent-death candidate probe, never a production executor.

Use --guard none for a RED counterexample, --guard kernel for OS containment,
and --guard kernel --deny to exercise refusal before synthetic data admission.
Only loopback HTTP, synthetic SDK data and probe-owned processes are used.
This does not test PostgreSQL lock ordering, refunds or remote cancellation.
"""
import argparse
import ctypes
from importlib.metadata import version
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from queue import Queue
import select
import signal
import subprocess
import sys
from threading import Thread

SCRIPT = str(Path(__file__).resolve())


def emit(**event):
    print(json.dumps(event), flush=True)


def child_environment():
    # Never forward the application's provider/DB/Redis/proxy credentials.
    names = ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP', 'PYTHONPATH')
    result = {name: os.environ[name] for name in names if name in os.environ}
    result['PYTHONDONTWRITEBYTECODE'] = '1'
    return result


def kernel32():
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    definitions = {
        'CreateJobObjectW': ([ctypes.c_void_p, ctypes.c_wchar_p], ctypes.c_void_p),
        'SetInformationJobObject': ([ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32], ctypes.c_int),
        'AssignProcessToJobObject': ([ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int),
        'OpenProcess': ([ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32], ctypes.c_void_p),
        'WaitForSingleObject': ([ctypes.c_void_p, ctypes.c_uint32], ctypes.c_uint32),
        'TerminateProcess': ([ctypes.c_void_p, ctypes.c_uint32], ctypes.c_int),
        'CloseHandle': ([ctypes.c_void_p], ctypes.c_int),
    }
    for name, (arguments, result) in definitions.items():
        function = getattr(kernel, name)
        function.argtypes, function.restype = arguments, result
    return kernel


class WindowsJob:
    def __init__(self):
        class Basic(ctypes.Structure):
            _fields_ = [
                ('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64),
                ('flags', ctypes.c_uint32), ('minimum_working_set', ctypes.c_size_t),
                ('maximum_working_set', ctypes.c_size_t), ('active_processes', ctypes.c_uint32),
                ('affinity', ctypes.c_size_t), ('priority', ctypes.c_uint32),
                ('scheduling', ctypes.c_uint32),
            ]

        class Extended(ctypes.Structure):
            _fields_ = [
                ('basic', Basic), ('io', ctypes.c_uint64 * 6),
                ('process_memory', ctypes.c_size_t), ('job_memory', ctypes.c_size_t),
                ('peak_process_memory', ctypes.c_size_t), ('peak_job_memory', ctypes.c_size_t),
            ]

        self.kernel = kernel32()
        # NULL security attributes make this unnamed job handle non-inheritable.
        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = Extended()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; no breakaway.
        if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.get_last_error()
            self.close()
            raise ctypes.WinError(error)

    def assign(self, pid, *, deny=False):
        handle = self.kernel.OpenProcess(0x0100 | 0x0001, False, pid)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not self.kernel.AssignProcessToJobObject(self.handle, None if deny else handle):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            if not self.kernel.CloseHandle(handle):
                raise ctypes.WinError(ctypes.get_last_error())

    def close(self):
        if self.handle:
            handle, self.handle = self.handle, None
            if not self.kernel.CloseHandle(handle):
                raise ctypes.WinError(ctypes.get_last_error())


class ProcessWatch:
    """Keep an identity-stable handle; never kill a reused numeric PID."""
    def __init__(self, pid):
        self.windows = sys.platform == 'win32'
        if self.windows:
            self.kernel = kernel32()
            self.handle = self.kernel.OpenProcess(0x00100000 | 0x0001, False, pid)
            if not self.handle:
                raise ctypes.WinError(ctypes.get_last_error())
        else:
            self.handle = os.pidfd_open(pid, 0)

    def exited(self, seconds):
        if self.windows:
            result = self.kernel.WaitForSingleObject(self.handle, int(seconds * 1000))
            if result not in (0, 258):
                raise ctypes.WinError(ctypes.get_last_error())
            return result == 0
        return bool(select.select([self.handle], [], [], seconds)[0])

    def close(self):
        try:
            if not self.exited(0):
                if self.windows:
                    if not self.kernel.TerminateProcess(self.handle, 1):
                        raise ctypes.WinError(ctypes.get_last_error())
                else:
                    signal.pidfd_send_signal(self.handle, signal.SIGKILL)
                if not self.exited(3):
                    raise RuntimeError('Probe worker exit unconfirmed during cleanup')
        finally:
            if self.windows:
                if not self.kernel.CloseHandle(self.handle):
                    raise ctypes.WinError(ctypes.get_last_error())
            else:
                os.close(self.handle)


def worker(arguments):
    # A secret-free bootstrap stays alive until the observer owns a stable
    # process handle. EOF before this handshake cannot admit an SDK request.
    if sys.stdin.buffer.readline(64) != b'guard-start\n':
        return 0
    if arguments.guard == 'kernel' and sys.platform == 'linux':
        library = ctypes.CDLL(None, use_errno=True)
        library.prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
        library.prctl.restype = ctypes.c_int
        if library.prctl(1, signal.SIGKILL, 0, 0, 0) != 0:
            raise OSError(ctypes.get_errno(), 'Parent-death guard unavailable')
        # Covers parent death before prctl; the guard is not inherited by fork.
        if os.getppid() != arguments.parent:
            emit(denied=True)
            return 42
    emit(ready=True)
    frame = sys.stdin.buffer.readline(4097)
    if not frame:
        return 0  # Bootstrap parent died/denied admission; no SDK import/contact.
    if len(frame) > 4096 or not frame.endswith(b'\n'):
        raise ValueError('Invalid synthetic admission frame')
    specification = json.loads(frame)
    if set(specification) != {'port', 'key', 'prompt'} or not 1 <= specification['port'] <= 65535:
        raise ValueError('Invalid synthetic admission fields')
    import groq
    import httpx
    with groq.Groq(api_key=specification['key'], max_retries=0,
                   http_client=httpx.Client(trust_env=False),
                   base_url=f'http://127.0.0.1:{specification["port"]}/v1') as client:
        client.chat.completions.create(model='synthetic-lifetime', max_tokens=16,
            messages=[{'role': 'user', 'content': specification['prompt']}], timeout=20)
    return 0


def supervisor(arguments):
    process = job = None
    try:
        expected_parent = os.getpid() + (1 if arguments.deny and sys.platform == 'linux' else 0)
        process = subprocess.Popen([sys.executable, '-B', SCRIPT, '--role', 'worker',
            '--guard', arguments.guard, '--parent', str(expected_parent)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=child_environment(), close_fds=True,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
        emit(pid=process.pid)
        if sys.stdin.buffer.readline(64) != b'observer-ready\n':
            raise RuntimeError('No stable observer ownership acknowledgement')
        if arguments.guard == 'kernel' and sys.platform == 'win32':
            job = WindowsJob()
            job.assign(process.pid, deny=arguments.deny)
        process.stdin.write(b'guard-start\n')
        process.stdin.flush()
        ready = json.loads(process.stdout.readline(1024))
        if not ready.get('ready'):
            emit(denied=True)
            return 0 if arguments.deny else 3
        if arguments.deny:
            raise RuntimeError('Injected guard denial failed to deny admission')
        frame = {'port': arguments.port, 'key': 'synthetic-lifetime-only', 'prompt': 'synthetic'}
        process.stdin.write(json.dumps(frame).encode() + b'\n')
        process.stdin.flush()
        emit(admitted=True)
        return process.wait(timeout=25)
    except OSError:
        emit(denied=True)
        return 0 if arguments.deny else 3
    finally:
        cleanup_errors = []
        if job is not None:
            try:
                job.close()
            except Exception as exc:
                cleanup_errors.append(type(exc).__name__)
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=3)
            except Exception as exc:
                cleanup_errors.append(type(exc).__name__)
            if process.poll() is not None:
                for stream in (process.stdin, process.stdout):
                    try:
                        stream.close()
                    except Exception as exc:
                        cleanup_errors.append(type(exc).__name__)
        if cleanup_errors:
            raise RuntimeError('Supervisor cleanup failed: ' + ','.join(cleanup_errors))


def probe(arguments):
    # ProcessWatch is also imported by isolated diagnostics; importing this
    # module must not require a sibling HTTP harness on the ambient sys.path.
    specification = spec_from_file_location('cp_lifetime_sdk_deadline',
        Path(__file__).with_name('probe_ai_sdk_deadline.py'))
    deadline_probe = module_from_spec(specification)
    specification.loader.exec_module(deadline_probe)
    local_server = deadline_probe.local_server
    events = Queue()
    requests = []
    watch = process = reader = None
    with local_server(stall=True, requests=requests, stall_seconds=30) as (port, started):
        try:
            command = [sys.executable, '-B', SCRIPT, '--role', 'supervisor',
                       '--guard', arguments.guard, '--port', str(port)]
            if arguments.deny:
                command.append('--deny')
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=child_environment(), close_fds=True,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)

            def read_events():
                try:
                    for line in iter(lambda: process.stdout.readline(1024), b''):
                        events.put(json.loads(line))
                finally:
                    events.put(None)

            reader = Thread(target=read_events, name='probe-event-reader', daemon=True)
            reader.start()
            first = events.get(timeout=10)
            if not first or 'pid' not in first:
                raise RuntimeError('Supervisor did not identify its bootstrap worker')
            watch = ProcessWatch(first['pid'])
            process.stdin.write(b'observer-ready\n')
            process.stdin.flush()
            disposition = events.get(timeout=10)
            if arguments.deny:
                assert disposition == {'denied': True}, disposition
                assert process.wait(timeout=3) == 0
                assert watch.exited(2)
                assert not requests and not started.is_set()
                emit(probe='guard-denial', no_sdk_contact=True, child_exit_confirmed=True)
            else:
                assert disposition == {'admitted': True}, disposition
                assert started.wait(10), 'Actual SDK did not reach synthetic loopback endpoint'
                process.kill()  # Only the probe-owned synthetic request supervisor.
                process.wait(timeout=3)
                stopped = watch.exited(1)
                emit(probe='parent-hardkill', guard=arguments.guard, child_exit_confirmed=stopped,
                     observed_sdk_posts=len(requests), remote_cancellation_proven=False)
                assert stopped, 'SDK worker survived supervisor death'
                assert len(requests) == 1
        finally:
            cleanup_errors = []
            if process is not None:
                try:
                    if process.poll() is None:
                        process.kill()
                    process.wait(timeout=3)
                except Exception as exc:
                    cleanup_errors.append(type(exc).__name__)
            if watch is not None:
                try:
                    watch.close()
                except Exception as exc:
                    cleanup_errors.append(type(exc).__name__)
            if reader is not None:
                try:
                    reader.join(3)
                    if reader.is_alive():
                        raise RuntimeError('Probe reader did not stop')
                except Exception as exc:
                    cleanup_errors.append(type(exc).__name__)
            if process is not None and process.poll() is not None and not (reader and reader.is_alive()):
                for stream in (process.stdin, process.stdout):
                    try:
                        stream.close()
                    except Exception as exc:
                        cleanup_errors.append(type(exc).__name__)
            if cleanup_errors:
                raise RuntimeError('Observer cleanup failed: ' + ','.join(cleanup_errors))
            emit(process_cleanup_confirmed=True)
    emit(cleanup_confirmed=True)
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--role', choices=('probe', 'supervisor', 'worker'), default='probe')
    parser.add_argument('--guard', choices=('none', 'kernel'), default='kernel')
    parser.add_argument('--deny', action='store_true')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--parent', type=int, default=0)
    arguments = parser.parse_args()
    if sys.platform not in ('linux', 'win32') or arguments.deny and arguments.guard != 'kernel':
        parser.error('Only Linux/Windows kernel-guard probes support this configuration')
    if arguments.role == 'probe':
        emit(python=sys.version.split()[0], platform=sys.platform, groq=version('groq'), httpx=version('httpx'))
    raise SystemExit({'probe': probe, 'supervisor': supervisor, 'worker': worker}[arguments.role](arguments))
