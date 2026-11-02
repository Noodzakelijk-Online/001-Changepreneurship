"""Real Windows spawn and Groq SDK counterexamples, no external provider.

RED assertions reject I/O timeout / join timeout as a whole-operation deadline.
The production helper AST runs with actual SDK serialization/network/parsing;
report-schema and deployment-policy guards are controlled, not acceptance-tested.
"""
import ast
from contextlib import contextmanager
from importlib.metadata import version
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import multiprocessing
from pathlib import Path
import socket
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[2] / 'changepreneurship-backend/src/services/insights_report_service.py'


def payload():
    return json.dumps({
        'id': 'synthetic', 'object': 'chat.completion', 'created': 1, 'model': 'synthetic',
        'choices': [{'index': 0, 'finish_reason': 'stop', 'message': {
            'role': 'assistant', 'content': json.dumps({'synthetic': 'response'})}}],
        'usage': {'prompt_tokens': 2, 'completion_tokens': 3, 'total_tokens': 5},
    }).encode()


@contextmanager
def local_server(drip=False, *, status=200, stall=False, requests=None, stall_seconds=2):
    started = threading.Event()
    stopped = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            self.rfile.read(int(self.headers['Content-Length']))
            if requests is not None:
                requests.append(self.path)
            started.set()
            body = payload()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            try:
                if stall:
                    # Headers have arrived, but no body byte arrives within
                    # the diagnostic's unchanged per-I/O timeout.
                    stopped.wait(stall_seconds)
                    return
                for offset in range(0, len(body), 20 if drip else len(body)):
                    if stopped.is_set():
                        break
                    self.wfile.write(body[offset:offset + (20 if drip else len(body))])
                    self.wfile.flush()
                    if drip:
                        stopped.wait(0.08)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = False
    thread = threading.Thread(target=lambda: server.serve_forever(poll_interval=0.02))
    thread.start()
    try:
        yield server.server_port, started
    finally:
        stopped.set()
        server.shutdown()
        thread.join(2)
        server.server_close()
        if thread.is_alive():
            raise RuntimeError('Probe HTTP service did not stop')


def production_service(port, host='127.0.0.1'):
    import groq
    import httpx

    transports = []
    constructors = []

    def actual_sdk(**kwargs):
        constructors.append(kwargs.copy())
        transport = httpx.Client(trust_env=False)
        transports.append(transport)
        return groq.Groq(**kwargs, http_client=transport, base_url=f'http://{host}:{port}/v1')

    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'InsightsReportService')
    names = {'_call_groq', '_provider_request', '_fallback_report'}
    constants = {'PROVIDER', 'MAX_OUTPUT_TOKENS', 'RESPONSE_FORMAT', 'TEMPERATURE', 'PROVIDER_TIMEOUT'}
    cls.body = [n for n in cls.body if (
        isinstance(n, ast.FunctionDef) and n.name in names
        or isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in constants for t in n.targets)
    )]
    no_log = lambda *args, **kwargs: None
    errors = []
    namespace = {
        'InsightsPrompt': object, 'METERED_LLM_PROVIDER': 'groq', 'Groq': actual_sdk,
        'is_valid_llm_model': lambda _: True, 'is_usable_provider_configuration_value': lambda _: True,
        'require_capability_enabled': lambda _: None, 'AI_PROVIDER': 'ai_provider',
        'time': time, 'json': json,
        'AIGuardrails': lambda: SimpleNamespace(check_output=lambda *args, **kwargs: (True, [])),
        'logger': SimpleNamespace(error=lambda message, *args: errors.append((message, args)),
                                  warning=no_log, info=no_log),
    }
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(SOURCE), 'exec'), namespace)
    service = namespace['InsightsReportService']()
    service.configured_provider = 'groq'
    service.groq_model = 'synthetic'
    service.groq_key = 'synthetic-test-key'
    service.PROVIDER_TIMEOUT = 0.25  # scaled diagnostic, not a production setting change
    service._is_usable_report = lambda _: True
    service._probe_errors = errors
    prompt = SimpleNamespace(provider_messages=lambda: [{'role': 'user', 'content': 'synthetic'}])
    return service, prompt, transports, constructors


def sdk_worker(spec, sender):
    # Only plain bounded synthetic data and the IPC endpoint enter this worker.
    import groq
    import httpx
    try:
        with groq.Groq(api_key='synthetic-test-key', max_retries=0,
                       http_client=httpx.Client(trust_env=False), base_url=spec['base_url']) as client:
            result = client.chat.completions.create(
                model='synthetic', messages=[{'role': 'user', 'content': 'synthetic'}],
                max_tokens=16, timeout=2.0,
            )
        sender.send_bytes(json.dumps({'status': 'complete', 'content': result.choices[0].message.content}).encode())
    except Exception as exc:
        sender.send_bytes(json.dumps({'status': 'failed', 'type': type(exc).__name__}).encode())
    finally:
        sender.close()


def stop_worker(process):
    if process.is_alive():
        process.terminate()
    process.join(2)
    if process.is_alive():
        process.kill()
        process.join(2)
    if process.is_alive():
        raise RuntimeError('Local worker termination is uncertain')
    exitcode = process.exitcode
    process.close()
    return exitcode


class DeadlineProbe(unittest.TestCase):
    def test_01_real_sdk_current_success_and_transport_close(self):
        with local_server() as (port, _started):
            service, prompt, transports, constructors = production_service(port)
            result = service._call_groq(prompt)
        self.assertEqual(result['_metering']['input_tokens'], 2)
        self.assertEqual(result['_metering']['output_tokens'], 3)
        self.assertEqual(len(transports), 1)
        self.assertTrue(transports[0].is_closed)
        self.assertEqual(constructors[0]['max_retries'], 0)

    def test_02_sdk_io_timeout_must_not_be_mistaken_for_whole_operation_deadline(self):
        with local_server(drip=True) as (port, _started):
            service, prompt, transports, _constructors = production_service(port)
            start = time.monotonic()
            result = service._call_groq(prompt)
            elapsed = time.monotonic() - start
        print(json.dumps({'probe': 'drip', 'elapsed': elapsed, 'io_timeout': 0.25,
                          'usable': '_metering' in result}), flush=True)
        self.assertTrue(transports[0].is_closed)
        self.assertLessEqual(elapsed, 0.40, 'Per-I/O timeout did not bound the full SDK call')

    def test_03_sdk_io_timeout_must_cover_a_blocked_resolver_for_a_hard_deadline(self):
        original = socket.getaddrinfo

        def blocked_resolver(host, port, *args, **kwargs):
            if host == 'deadline-probe.test':
                time.sleep(0.65)
                return original('127.0.0.1', port, *args, **kwargs)
            return original(host, port, *args, **kwargs)

        with local_server() as (port, _started):
            service, prompt, transports, _constructors = production_service(port, 'deadline-probe.test')
            with patch('socket.getaddrinfo', blocked_resolver):
                start = time.monotonic()
                result = service._call_groq(prompt)
                elapsed = time.monotonic() - start
        print(json.dumps({'probe': 'resolver', 'elapsed': elapsed, 'io_timeout': 0.25,
                          'usable': '_metering' in result}), flush=True)
        self.assertTrue(transports[0].is_closed)
        self.assertLessEqual(elapsed, 0.40, 'Resolver delay escaped the operation budget')

    def worker_probe(self, expect_join_to_cancel):
        context = multiprocessing.get_context('spawn')
        receiver, sender = context.Pipe(duplex=False)
        # Create the actual worker only after the parent-only local endpoint exists.
        with local_server(drip=True) as (port, started):
            process = context.Process(target=sdk_worker,
                args=({'base_url': f'http://127.0.0.1:{port}/v1'}, sender))
            process.start()
            sender.close()
            try:
                self.assertTrue(started.wait(10), 'SDK worker did not reach the local synthetic endpoint')
                process.join(0.05)
                alive_after_join = process.is_alive()
                if expect_join_to_cancel:
                    self.assertFalse(alive_after_join, 'join(timeout) returned while real SDK work was still alive')
                else:
                    self.assertTrue(alive_after_join)
            finally:
                exitcode = stop_worker(process)
                receiver.close()
        if not expect_join_to_cancel:
            self.assertIsNotNone(exitcode)
            print(json.dumps({'probe': 'explicit-local-termination', 'exitcode': exitcode,
                              'provider_cancellation_proven': False}), flush=True)

    def test_04_join_timeout_is_not_cancellation(self):
        self.worker_probe(expect_join_to_cancel=True)

    def test_05_explicit_local_termination_is_confirmable_but_not_provider_cancellation(self):
        self.worker_probe(expect_join_to_cancel=False)

    def test_06_server_failure_is_not_retried_and_transport_closes(self):
        requests = []
        with local_server(status=500, requests=requests) as (port, started):
            service, prompt, transports, constructors = production_service(port)
            result = service._call_groq(prompt)
            self.assertTrue(started.is_set())
        self.assertEqual(result, {'_fallback': True})
        self.assertEqual(len(requests), 1)
        self.assertTrue(requests[0].endswith('/chat/completions'))
        self.assertEqual(service._probe_errors[-1][1], ('InternalServerError',))
        self.assertEqual(len(constructors), 1)
        self.assertEqual(constructors[0]['max_retries'], 0)
        self.assertEqual(len(transports), 1)
        self.assertTrue(transports[0].is_closed)

    def test_07_stalled_body_is_not_retried_and_transport_closes(self):
        requests = []
        with local_server(stall=True, requests=requests) as (port, started):
            service, prompt, transports, constructors = production_service(port)
            result = service._call_groq(prompt)
            self.assertTrue(started.is_set())
        self.assertEqual(result, {'_fallback': True})
        self.assertEqual(len(requests), 1)
        self.assertTrue(requests[0].endswith('/chat/completions'))
        self.assertEqual(service._probe_errors[-1][1], ('APITimeoutError',))
        self.assertEqual(len(constructors), 1)
        self.assertEqual(constructors[0]['max_retries'], 0)
        self.assertEqual(len(transports), 1)
        self.assertTrue(transports[0].is_closed)


if __name__ == '__main__':
    print(json.dumps({'python': __import__('sys').version.split()[0], 'groq': version('groq'),
                      'httpx': version('httpx'), 'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest()}), flush=True)
    unittest.main(verbosity=2)
