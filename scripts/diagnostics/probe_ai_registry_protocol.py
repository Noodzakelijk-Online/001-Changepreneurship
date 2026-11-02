"""Actual registry channel/Windows Job controls with a synthetic idle worker.

No Core/ORM, account, preparation claim, database, SDK or provider acceptance.
The negative unassigned-Job mode must fail and is never a production setting.
"""
import ctypes
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
from threading import Thread
from time import monotonic
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'changepreneurship-backend'))
from src.services import ai_execution_registry_channel as registry

WORKER = ROOT / 'changepreneurship-backend/tests/fixtures/ai_registry_protocol_worker.py'
URL = 'postgresql+psycopg://synthetic@invalid/registry_protocol_only'
UNASSIGNED_CONTROL = False


def command():
    return [sys.executable, '-I', '-B', '-u', str(WORKER), str(os.getpid())]


def warm():
    with patch.object(registry, '_registry_command', command):
        return registry.RegistryChannel.warm(URL, startup_deadline=monotonic() + 5)


def exact_job_contains(channel):
    check = channel._job.kernel.IsProcessInJob
    check.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int)]
    check.restype = ctypes.c_int
    contained = ctypes.c_int()
    if not check(int(channel._process._handle), channel._job.handle, ctypes.byref(contained)):
        raise ctypes.WinError(ctypes.get_last_error())
    return bool(contained.value)


class RegistryProtocolTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'win32', 'Exact Windows Job membership')
    def test_01_exact_job_owns_child_before_bootstrap_and_configuration(self):
        observations = []
        write = registry.RegistryChannel._write

        def guarded_write(channel, raw):
            owned = exact_job_contains(channel)
            observations.append((raw == b'CP-REGISTRY-2\n', owned))
            if not owned:
                raise AssertionError('Registry child is not in this exact owner Job')
            return write(channel, raw)

        channel = None
        try:
            with patch.object(registry.RegistryChannel, '_write', guarded_write):
                try:
                    channel = warm()
                except registry.RegistryUnavailable:
                    self.assertTrue(observations and all(owned for _, owned in observations),
                        'Bootstrap/configuration reached an unassigned Job boundary')
                    raise
            self.assertEqual(observations, [(True, True), (False, True)])
            self.assertTrue(channel.is_warm(URL))
            self.assertIsNone(channel.claim)
            self.assertFalse(channel._prepare_attempted)
            self.assertIsNone(channel._process.poll())
        finally:
            if channel is not None:
                self.assertTrue(channel.close(deadline=monotonic() + 1))
                self.assertTrue(channel._process.stdin.closed and channel._process.stdout.closed)
                self.assertIsNotNone(channel._process.poll())

    @unittest.skipUnless(sys.platform == 'win32', 'Actual Windows Job refusal')
    def test_02_assignment_refusal_sends_no_bootstrap_or_configuration(self):
        processes, writes, native_errors = [], [], []
        spawn = registry._spawn_registry
        assign = registry._WindowsJob.assign

        def capture():
            process = spawn()
            processes.append(process)
            return process

        def invalid_job(job, process):
            # Preserve the real test-owned Job for finally/cleanup, while
            # making the original native assignment API reject a NULL Job.
            handle, job.handle = job.handle, None
            try:
                return assign(job, process)
            except OSError:
                native_errors.append(ctypes.get_last_error())
                raise
            finally:
                job.handle = handle

        with patch.object(registry, '_spawn_registry', capture), \
                patch.object(registry._WindowsJob, 'assign', invalid_job), \
                patch.object(registry.RegistryChannel, '_write', side_effect=lambda raw: writes.append(raw)):
            with self.assertRaises(registry.RegistryUnavailable):
                warm()
        self.assertEqual(writes, [])
        self.assertEqual(len(native_errors), 1)
        self.assertNotEqual(native_errors[0], 0)
        self.assertEqual(len(processes), 1)
        self.assertIsNotNone(processes[0].poll())
        self.assertTrue(processes[0].stdin.closed and processes[0].stdout.closed)

    @unittest.skipUnless(sys.platform == 'win32', 'Actual Windows Job close')
    def test_03_uncertain_job_close_never_becomes_confirmed_on_retry(self):
        channel = warm()
        original = channel._job

        class LostClose:
            def close(self):
                original.close()
                raise OSError('Synthetic actual Job close acknowledgement lost')

        channel._job = LostClose()
        try:
            self.assertFalse(channel.close(deadline=monotonic() + 1))
            self.assertFalse(channel.close(deadline=monotonic() + 1))
            self.assertFalse(channel.cleanup_confirmed)
            self.assertIsNotNone(channel._process.poll())
        finally:
            original.close()
            # Native exit is already proved; dispose only these test-owned
            # pipe handles without changing the channel's uncertain result.
            for stream in (channel._process.stdin, channel._process.stdout):
                stream.close()

    def test_04_supervisor_hardkill_stops_original_noncooperative_registry(self):
        spec = spec_from_file_location('cp_registry_lifetime_probe',
            Path(__file__).with_name('probe_ai_worker_lifetime.py'))
        lifetime = module_from_spec(spec)
        spec.loader.exec_module(lifetime)
        process = observer = reader = None
        identities = Queue()
        mode = '--supervisor-unassigned' if UNASSIGNED_CONTROL else '--supervisor'
        started = monotonic()
        try:
            process = subprocess.Popen([sys.executable, '-I', '-B', str(Path(__file__).resolve()), mode],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                close_fds=True,
                env={key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if key in os.environ},
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)

            def identity():
                try:
                    identities.put(json.loads(process.stdout.readline(1024)))
                except BaseException:
                    identities.put(None)

            reader = Thread(target=identity, daemon=True)
            reader.start()
            value = identities.get(timeout=10)
            self.assertIsInstance(value, dict, 'Actual channel did not reach guarded idle state')
            observer = lifetime.ProcessWatch(value['pid'])
            self.assertFalse(observer.exited(0))
            process.stdin.write(b'observer-ready\n')
            process.stdin.flush()
            process.kill()
            process.wait(timeout=3)
            self.assertTrue(observer.exited(2), 'Original registry survived its supervisor hardkill')
            self.assertLess(monotonic() - started, 15,
                'Natural expiry of the 30s fixture cannot prove native containment')
        finally:
            if process is not None:
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=3)
            if observer is not None:
                observer.close()
            if reader is not None:
                reader.join(3)
                self.assertFalse(reader.is_alive())
            if process is not None:
                process.stdin.close()
                process.stdout.close()


def supervisor(*, unassigned):
    with patch.object(registry._WindowsJob, 'assign',
            (lambda *_args: None) if unassigned else registry._WindowsJob.assign):
        channel = warm()
    try:
        print(json.dumps({'pid': channel._process.pid}), flush=True)
        if sys.stdin.buffer.readline(64) != b'observer-ready\n':
            raise RuntimeError('No stable observer acknowledgement')
        sys.stdin.buffer.read(1)
    finally:
        channel.close(deadline=monotonic() + 1)


if __name__ == '__main__':
    if len(sys.argv) == 2 and sys.argv[1] in ('--supervisor', '--supervisor-unassigned'):
        supervisor(unassigned=sys.argv[1] == '--supervisor-unassigned')
    elif len(sys.argv) == 2 and sys.argv[1] == '--unassigned-job-control':
        if sys.platform != 'win32':
            raise SystemExit('The unassigned-Job negative control is Windows-only')
        UNASSIGNED_CONTROL = True
        with patch.object(registry._WindowsJob, 'assign', lambda *_args: None):
            unittest.main(argv=[sys.argv[0],
                'RegistryProtocolTests.test_01_exact_job_owns_child_before_bootstrap_and_configuration',
                'RegistryProtocolTests.test_04_supervisor_hardkill_stops_original_noncooperative_registry'], verbosity=2)
    else:
        unittest.main(verbosity=2)
