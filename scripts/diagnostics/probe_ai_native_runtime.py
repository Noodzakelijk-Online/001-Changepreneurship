"""Actual native runtime + real SDK + loopback sockets; no paid provider.

These are executable regression tests, not application/registry integration or
remote-cancellation acceptance. Test command injection is private/parent-only.
"""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
import tempfile
from threading import Event, Thread
from time import monotonic
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'changepreneurship-backend'))
from src.services import ai_native_runtime as runtime

WRAPPER = Path(__file__).with_name('ai_worker_loopback_wrapper.py')
WORKER = ROOT / 'changepreneurship-backend/src/services/ai_network_worker.py'


@contextmanager
def loopback(mode='success', *, response_content=None, usage=(2, 3), request_bodies=None):
    started, stop = Event(), Event()
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_POST(self):
            length = int(self.headers['Content-Length'])
            assert 0 < length <= runtime.MAX_REQUEST_BYTES
            body = json.loads(self.rfile.read(length))
            assert body['model'] == 'synthetic-native'
            if request_bodies is not None:
                request_bodies.append(body)
            requests.append(self.path)
            started.set()
            encoded = json.dumps({'id': 'synthetic', 'object': 'chat.completion',
                'created': 1, 'model': 'synthetic-native', 'choices': [{'index': 0,
                'finish_reason': 'stop', 'message': {'role': 'assistant',
                'content': '{"synthetic":"response"}' if response_content is None else response_content}}],
                'usage': {'prompt_tokens': usage[0], 'completion_tokens': usage[1], 'total_tokens': sum(usage)}}).encode()
            self.send_response(500 if mode == 'http-error' else 200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(encoded)))
            self.end_headers()
            try:
                if mode == 'stall':
                    stop.wait(30)
                else:
                    for offset in range(0, len(encoded), 1 if mode == 'drip' else len(encoded)):
                        if stop.is_set():
                            break
                        self.wfile.write(encoded[offset:offset + (1 if mode == 'drip' else len(encoded))])
                        self.wfile.flush()
                        if mode == 'drip':
                            stop.wait(0.03)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = False
    thread = Thread(target=lambda: server.serve_forever(poll_interval=0.02))
    thread.start()
    try:
        yield server.server_port, started, requests
    finally:
        stop.set()
        server.shutdown()
        thread.join(2)
        server.server_close()
        assert not thread.is_alive()


def request():
    return {'model': 'synthetic-native', 'messages': [{'role': 'user', 'content': 'synthetic-private-content'}],
        'response_format': {'type': 'json_object'}, 'temperature': 0.2, 'max_tokens': 16, 'timeout': 20}


class NativeRuntimeProbe(unittest.TestCase):
    def run_case(self, *, server_mode='success', worker_mode='success', admission=True, stop_after_post=False, state_failure=False, large_input=False):
        workers = []
        spawn = runtime._spawn_worker
        with tempfile.TemporaryDirectory(prefix='cp-native-marker-') as directory, loopback(server_mode) as (port, started, posts):
            marker = str(Path(directory) / 'resolver.txt')

            def command():
                parent = os.getpid() + (1 if worker_mode == 'guard-deny' and sys.platform == 'linux' else 0)
                return [sys.executable, '-I', '-B', '-u', str(WRAPPER), str(WORKER), str(parent), str(port), worker_mode, marker]

            def capture_spawn():
                process = spawn()
                workers.append(process)
                return process

            def admit(_deadline):
                self.assertFalse(started.is_set(), 'Data reached SDK before admission')
                return admission

            def stop_requested(_deadline):
                if state_failure and started.is_set():
                    raise ConnectionError('Controlled durable-state lookup failure')
                return started.is_set() if stop_after_post else False

            begin = monotonic()
            original_assign = runtime._WindowsJob.assign

            def assign(job, process):
                if worker_mode == 'guard-deny':
                    raise OSError('Controlled Job assignment refusal')
                return original_assign(job, process)

            provider_request = request()
            if large_input:
                provider_request['messages'][0]['content'] = 'x' * 900_000
            with patch.object(runtime, '_worker_command', command), patch.object(runtime, '_spawn_worker', capture_spawn), patch.object(runtime._WindowsJob, 'assign', assign):
                result = runtime.run_groq_worker(provider_request, 'synthetic-native-worker-only',
                    deadline=begin + 4, admit=admit,
                    stop_requested=stop_requested)
            elapsed = monotonic() - begin
            self.assertEqual(provider_request['timeout'], 20, 'Transient budget mutated canonical request identity')
            self.assertLess(elapsed, 4.4)
            self.assertTrue(result.local_exit_confirmed)
            self.assertTrue(result.cleanup_confirmed)
            self.assertEqual(len(workers), 1)
            self.assertIsNotNone(workers[0].poll())
            self.assertTrue(workers[0].stdin.closed and workers[0].stdout.closed)
            self.assertNotIn('synthetic-private-content', repr(result))
            self.assertNotIn('synthetic-native-worker-only', repr(result))
            if worker_mode == 'resolver':
                self.assertEqual(Path(marker).read_text(encoding='ascii'), 'resolver-entered')
            return result, list(posts), started.is_set(), elapsed

    def test_01_success_requires_response_and_confirmed_zero_exit(self):
        result, posts, _, elapsed = self.run_case()
        self.assertEqual(result.provider_outcome, 'SUCCEEDED',
            {'reason': result.reason, 'posts': len(posts), 'elapsed_seconds': elapsed})
        self.assertEqual(result.response['input_tokens'], 2)
        self.assertEqual(result.response['output_tokens'], 3)
        self.assertEqual(posts, ['/openai/v1/chat/completions'])

    def test_02_denial_sends_no_sensitive_frame_or_sdk_request(self):
        result, posts, _, _ = self.run_case(admission=False)
        self.assertEqual(result.provider_outcome, 'NOT_DISPATCHED')
        self.assertFalse(result.input_attempted)
        self.assertEqual(posts, [])

    def test_03_live_sdk_stop_preserves_unknown(self):
        result, posts, _, elapsed = self.run_case(server_mode='stall', stop_after_post=True)
        self.assertEqual(result.provider_outcome, 'UNKNOWN')
        self.assertEqual(result.reason, 'STOP_REQUESTED',
            {'reason': result.reason, 'posts': len(posts), 'elapsed_seconds': elapsed})
        self.assertEqual(len(posts), 1)

    def test_04_stalled_sdk_deadline_confirms_local_exit(self):
        result, posts, _, _ = self.run_case(server_mode='stall')
        self.assertEqual((result.provider_outcome, result.reason), ('UNKNOWN', 'DEADLINE'))
        self.assertEqual(len(posts), 1)

    def test_05_slow_drip_cannot_extend_whole_sdk_phase(self):
        result, posts, _, _ = self.run_case(server_mode='drip')
        self.assertEqual((result.provider_outcome, result.reason), ('UNKNOWN', 'DEADLINE'))
        self.assertEqual(len(posts), 1)

    def test_06_blocked_real_resolver_is_stopped(self):
        result, posts, _, _ = self.run_case(worker_mode='resolver')
        self.assertEqual((result.provider_outcome, result.reason), ('UNKNOWN', 'DEADLINE'))
        self.assertEqual(posts, [])

    def test_07_actual_sdk_http_error_has_no_retry_or_false_rejection(self):
        result, posts, _, _ = self.run_case(server_mode='http-error')
        self.assertEqual((result.provider_outcome, result.reason), ('UNKNOWN', 'SDK_ERROR'))
        self.assertEqual(len(posts), 1)

    def test_08_sensitive_exception_is_not_serialized(self):
        result, posts, _, _ = self.run_case(worker_mode='sensitive-error')
        self.assertEqual((result.provider_outcome, result.reason), ('UNKNOWN', 'SDK_ERROR'))
        self.assertEqual(posts, [])

    def test_09_output_followed_by_abnormal_exit_is_not_success(self):
        result, posts, _, _ = self.run_case(worker_mode='abnormal-exit')
        self.assertEqual(result.provider_outcome, 'UNKNOWN')
        self.assertIsNone(result.response)
        self.assertEqual(len(posts), 1)

    def test_10_extra_stdout_is_not_success(self):
        result, posts, _, _ = self.run_case(worker_mode='extra-output')
        self.assertEqual(result.provider_outcome, 'UNKNOWN')
        self.assertIsNone(result.response)
        self.assertEqual(len(posts), 1)

    def test_11_endpoint_override_rejected_before_spawn(self):
        invalid = request()
        invalid['base_url'] = 'http://127.0.0.1:1'
        with patch.object(runtime, '_spawn_worker', side_effect=AssertionError('Must not spawn')):
            with self.assertRaises(ValueError):
                runtime.run_groq_worker(invalid, 'synthetic-native-worker-only', deadline=monotonic() + 4,
                    admit=lambda _: True, stop_requested=lambda _: False)

    def test_12_blocked_large_pipe_write_is_killed_and_joined(self):
        result, posts, _, _ = self.run_case(worker_mode='no-read', large_input=True)
        self.assertEqual((result.provider_outcome, result.reason), ('UNKNOWN', 'DEADLINE'))
        self.assertEqual(posts, [])

    def test_13_guard_refusal_never_admits_sensitive_frame(self):
        result, posts, _, _ = self.run_case(worker_mode='guard-deny')
        self.assertEqual(result.provider_outcome, 'NOT_DISPATCHED')
        self.assertFalse(result.input_attempted)
        self.assertEqual(posts, [])

    def test_14_parent_environment_and_arguments_exclude_credentials(self):
        real_popen = runtime.subprocess.Popen
        calls = []

        def capture(*args, **kwargs):
            calls.append((args, kwargs))
            return real_popen(*args, **kwargs)

        with patch.dict(os.environ, {'DATABASE_URL': 'synthetic-do-not-forward',
                'GROQ_API_KEY': 'synthetic-do-not-forward', 'PYTHONPATH': 'synthetic-do-not-forward',
                'HTTPS_PROXY': 'http://synthetic.invalid:1', 'SSL_CERT_FILE': 'synthetic.invalid'}), patch.object(runtime.subprocess, 'Popen', capture):
            result, _, _, _ = self.run_case()
        self.assertEqual(result.provider_outcome, 'SUCCEEDED')
        self.assertEqual(len(calls), 1)
        arguments, options = calls[0]
        self.assertTrue({'-I', '-B', '-u'}.issubset(set(arguments[0])))
        self.assertNotIn('synthetic-native-worker-only', json.dumps(arguments))
        self.assertTrue(set(options['env']).issubset({'SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP'}))
        self.assertTrue(options['close_fds'])

    def test_15_admission_callback_cannot_keep_native_child_alive_past_deadline(self):
        entered, release = Event(), Event()
        outcomes, processes = Queue(), Queue()
        original_spawn = runtime._spawn_worker

        def spawn():
            process = original_spawn()
            processes.put(process)
            return process

        def blocked_admit(_deadline):
            entered.set()
            if not release.wait(10):
                raise RuntimeError('Controlled admission hold expired')
            return True

        def run():
            outcomes.put(runtime.run_groq_worker(request(), 'synthetic-native-worker-only',
                deadline=monotonic() + 4, admit=blocked_admit, stop_requested=lambda _: False))

        with patch.object(runtime, '_spawn_worker', spawn):
            thread = Thread(target=run)
            thread.start()
            try:
                self.assertTrue(entered.wait(10))
                process = processes.get(timeout=1)
                self.assertIsNotNone(process.wait(timeout=4), 'Watchdog failed during admission callback')
                self.assertTrue(thread.is_alive(), 'Callback test no longer holds caller')
            finally:
                release.set()
                thread.join(4)
            self.assertFalse(thread.is_alive())
            result = outcomes.get(timeout=1)
            self.assertEqual(result.provider_outcome, 'NOT_DISPATCHED')
            self.assertTrue(result.local_exit_confirmed and result.cleanup_confirmed)

    def test_16_supervisor_hardkill_stops_guarded_real_sdk_child(self):
        # Isolated Python (-I) intentionally excludes the script directory.
        # Load this exact sibling, not an ambient module with the same name.
        specification = spec_from_file_location('cp_native_lifetime_probe',
            Path(__file__).with_name('probe_ai_worker_lifetime.py'))
        lifetime = module_from_spec(specification)
        specification.loader.exec_module(lifetime)
        ProcessWatch = lifetime.ProcessWatch
        events = Queue()
        supervisor = watch = reader = None
        with loopback('stall') as (port, started, posts):
            try:
                supervisor = subprocess.Popen([sys.executable, '-B', str(Path(__file__).resolve()),
                    '--supervisor', str(port)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, close_fds=True,
                    env={name: os.environ[name] for name in ('SYSTEMROOT', 'WINDIR', 'TEMP', 'TMP') if name in os.environ},
                    creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)

                def read_identity():
                    events.put(json.loads(supervisor.stdout.readline(1024)))

                reader = Thread(target=read_identity, daemon=True)
                reader.start()
                identity = events.get(timeout=10)
                watch = ProcessWatch(identity['pid'])
                supervisor.stdin.write(b'observer-ready\n')
                supervisor.stdin.flush()
                self.assertTrue(started.wait(10), 'Actual SDK POST not observed')
                supervisor.kill()
                supervisor.wait(timeout=3)
                self.assertTrue(watch.exited(2), 'SDK child survived runtime supervisor hardkill')
                self.assertEqual(len(posts), 1)
            finally:
                if supervisor is not None:
                    if supervisor.poll() is None:
                        supervisor.kill()
                    supervisor.wait(timeout=3)
                if watch is not None:
                    watch.close()
                if reader is not None:
                    reader.join(3)
                    self.assertFalse(reader.is_alive())
                if supervisor is not None:
                    supervisor.stdin.close()
                    supervisor.stdout.close()

    def test_17_state_lookup_failure_stops_live_sdk_without_refund_disposition(self):
        result, posts, _, _ = self.run_case(server_mode='stall', state_failure=True)
        self.assertEqual((result.provider_outcome, result.reason), ('UNKNOWN', 'STATE_UNAVAILABLE'))
        self.assertEqual(len(posts), 1)

    def test_18_oversize_sensitive_frame_is_rejected_before_spawn(self):
        invalid = request()
        invalid['messages'][0]['content'] = 'x' * runtime.MAX_REQUEST_BYTES
        with patch.object(runtime, '_spawn_worker', side_effect=AssertionError('Must not spawn')):
            with self.assertRaises(ValueError):
                runtime.run_groq_worker(invalid, 'synthetic-native-worker-only', deadline=monotonic() + 4,
                    admit=lambda _: True, stop_requested=lambda _: False)

    def test_19_spawn_exception_is_not_false_local_exit_evidence(self):
        # No handle returned: the caller cannot certify an OS process lifecycle
        # from a launch exception alone. This is a disposition-control test,
        # not proof of a particular partial-spawn failure in the operating system.
        with patch.object(runtime, '_spawn_worker', side_effect=OSError('Controlled unowned launch failure')):
            result = runtime.run_groq_worker(request(), 'synthetic-native-worker-only', deadline=monotonic() + 4,
                admit=lambda _: True, stop_requested=lambda _: False)
        self.assertEqual(result.provider_outcome, 'UNKNOWN')
        self.assertFalse(result.local_exit_confirmed)
        self.assertFalse(result.cleanup_confirmed)


    def test_20_thread_start_refusal_does_not_abort_owned_cleanup(self):
        start = Thread.start
        for name in ('cp-ai-watchdog', 'cp-ai-reader', 'cp-ai-bootstrap'):
            def refuse(thread):
                if thread.name == name:
                    raise RuntimeError('Controlled thread resource exhaustion')
                return start(thread)

            with self.subTest(thread=name), patch.object(Thread, 'start', refuse):
                result, posts, _, _ = self.run_case()
                self.assertEqual(result.provider_outcome, 'NOT_DISPATCHED')
                self.assertTrue(result.local_exit_confirmed and result.cleanup_confirmed)
                self.assertEqual(posts, [])


def supervisor(port):
    original_spawn = runtime._spawn_worker

    def command():
        return [sys.executable, '-I', '-B', '-u', str(WRAPPER), str(WORKER), str(os.getpid()), str(port), 'success', '-']

    def identify_spawn():
        process = original_spawn()
        print(json.dumps({'pid': process.pid}), flush=True)
        if sys.stdin.buffer.readline(64) != b'observer-ready\n':
            process.kill()
            process.wait(timeout=3)
            raise RuntimeError('No stable observer handle acknowledgement')
        return process

    with patch.object(runtime, '_worker_command', command), patch.object(runtime, '_spawn_worker', identify_spawn):
        result = runtime.run_groq_worker(request(), 'synthetic-native-worker-only',
            deadline=monotonic() + 30, admit=lambda _: True, stop_requested=lambda _: False)
    return 0 if result.local_exit_confirmed else 1


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--supervisor':
        raise SystemExit(supervisor(int(sys.argv[2])))
    print(json.dumps({'python': sys.version.split()[0], 'platform': sys.platform,
        'groq': version('groq'), 'httpx': version('httpx'), 'external_provider': False}), flush=True)
    unittest.main(verbosity=2)
