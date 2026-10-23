"""Serial stdlib owned-process/IPC controls; no PG/SDK or HTTP acceptance.

Runs on the exact source tree using its fixed test-only protocol worker. This
does not replace the real PostgreSQL preparation integration selection.
"""
import os
from pathlib import Path
import sys
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / 'changepreneurship-backend'
sys.path.insert(0, str(BACKEND))
from src.services import insights_preparation_runtime as runtime

CONFIG = {'database_url': 'postgresql+psycopg://synthetic@invalid/db',
    'redis_url': '', 'secret_key': 'synthetic-protocol-secret-only', 'provider': 'groq',
    'model': 'synthetic-model', 'api_key': 'synthetic-unused-key',
    'input_rate': '1', 'output_rate': '1', 'operator_stop': ''}
WORKER = BACKEND / 'tests/fixtures/insights_preparation_protocol_worker.py'


class PreparationProtocolTests(unittest.TestCase):
    def runner(self, mode='denied'):
        command = [sys.executable, '-I', '-B', '-u', str(WORKER), str(os.getpid()), mode]
        with patch.object(runtime, '_worker_command', lambda: command):
            return runtime.InsightsPreparationRunner(CONFIG, startup_deadline=monotonic() + 5)

    def test_boolean_guard_version_is_rejected(self):
        runner = None
        try:
            with self.assertRaises(runtime.PreparationUnavailable):
                runner = self.runner('boolean-guard')
        finally:
            if runner is not None:
                runner.close(deadline=monotonic() + 1)

    def test_boolean_warm_version_is_rejected(self):
        runner = None
        try:
            with self.assertRaises(runtime.PreparationUnavailable):
                runner = self.runner('boolean-warm')
        finally:
            if runner is not None:
                runner.close(deadline=monotonic() + 1)

    def test_malformed_prepared_payload_is_never_accepted(self):
        runner = self.runner('malformed-prepared')
        result = runner.prepare('synthetic-token', deadline=monotonic() + 2)
        self.assertEqual(result.status, 'unconfirmed')
        self.assertIsNone(result.value)
        self.assertTrue(result.local_exit_confirmed and result.cleanup_confirmed)

    def test_extra_result_frame_is_never_accepted(self):
        runner = self.runner('extra-frame')
        result = runner.prepare('synthetic-token', deadline=monotonic() + 2)
        self.assertEqual(result.status, 'unconfirmed')
        self.assertIsNone(result.value)

    def test_serialization_cannot_turn_an_expired_result_into_success(self):
        runner = self.runner()
        deadline = monotonic() + 2
        actual_clock, actual_outcome = runtime.monotonic, runtime.PreparationOutcome
        clock = [None]

        def outcome(*args, **kwargs):
            if len(args) > 5 and args[5] is not None:
                clock[0] = deadline + 1  # controlled expiry during result encoding
            return actual_outcome(*args, **kwargs)

        with patch.object(runtime, 'monotonic', lambda: actual_clock() if clock[0] is None else clock[0]), patch.object(runtime, 'PreparationOutcome', outcome):
            result = runner.prepare('', deadline=deadline)
        self.assertEqual(result.status, 'unconfirmed')
        self.assertIsNone(result.value)

    def test_prepare_does_not_cold_spawn_or_reuse(self):
        runner = self.runner()
        with patch.object(runtime, '_spawn_worker', side_effect=AssertionError('unexpected spawn')):
            result = runner.prepare('', deadline=monotonic() + 2)
            self.assertEqual(result.status, 'denied')
            second = runner.prepare('', deadline=monotonic() + 2)
        self.assertEqual(second.status, 'unconfirmed')
        self.assertFalse(second.input_attempted)
        self.assertTrue(runner._process.stdin.closed and runner._process.stdout.closed)

    def test_concurrent_admission_is_rejected_without_an_extra_worker(self):
        runner = self.runner('stall')
        result = []
        thread = Thread(target=lambda: result.append(runner.prepare('', deadline=monotonic() + 2)))
        thread.start()
        try:
            until = monotonic() + 1
            while not runner._used and monotonic() < until:
                sleep(0.01)
            self.assertTrue(runner._used)
            with self.assertRaises(runtime.PreparationUnavailable):
                runner.prepare('', deadline=monotonic() + 2)
            self.assertIsNone(runner._process.poll())
        finally:
            thread.join(3)
            if thread.is_alive():
                runner.close(deadline=monotonic() + 1)
                thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result[0].status, 'unconfirmed')
        self.assertTrue(result[0].local_exit_confirmed and result[0].cleanup_confirmed)

    def test_idle_worker_has_explicit_bounded_cleanup(self):
        runner = self.runner()
        self.assertTrue(runner.close(deadline=monotonic() + 1))
        self.assertIsNotNone(runner._process.poll())
        self.assertTrue(runner._process.stdin.closed and runner._process.stdout.closed)

    def test_unconfirmed_cleanup_can_be_reaped_without_reclassifying_old_outcome(self):
        runner = self.runner()
        actual_join = runtime._join_owned_threads
        calls = [0]

        def one_unconfirmed(threads, deadline):
            result = actual_join(threads, deadline)
            calls[0] += 1
            return False if calls[0] == 1 else result

        with patch.object(runtime, '_join_owned_threads', one_unconfirmed):
            original = runner.prepare('', deadline=monotonic() + 2)
            self.assertEqual(original.status, 'unconfirmed')
            self.assertFalse(original.cleanup_confirmed)
            self.assertTrue(runner.close(deadline=monotonic() + 1))
        self.assertEqual(original.status, 'unconfirmed')
        self.assertFalse(original.cleanup_confirmed)
        self.assertTrue(runner._process.stdin.closed and runner._process.stdout.closed)

    def test_unbounded_cost_grammar_is_rejected_before_fraction_parsing(self):
        value = {'owner_id': 1, 'assessment': {'phases': [], 'responses': {}},
            'prompt': {'system': 'synthetic', 'user': 'synthetic', 'context': None},
            'attempt_key': 'synthetic-private-identity', 'cache_available': False,
            'cached_report': None, 'usage_quote': {'input_tokens': 1, 'output_tokens': 1,
                'actual_cost_eur': '1e999999999'}}
        # Prove rejection before any dangerous conversion; never allocate the
        # giant exponent. This is a parser-boundary control, not a load test.
        with patch('fractions.Fraction', side_effect=AssertionError('numeric parser must not run')):
            self.assertFalse(runtime._valid_reply({'kind': 'prepared', 'value': value}))

    def test_nonfinite_private_reply_cannot_escape_as_serialization_error(self):
        runner = self.runner('nonfinite-payload')
        result = runner.prepare('', deadline=monotonic() + 2)
        self.assertEqual(result.status, 'unconfirmed')
        self.assertIsNone(result.value)
        self.assertTrue(result.local_exit_confirmed and result.cleanup_confirmed)

    def test_failed_job_close_cannot_become_confirmed_by_a_noop_retry(self):
        runner = self.runner()
        actual_job = runner._job

        class FailedJob:
            attempted = False

            def close(self):
                if not self.attempted:
                    self.attempted = True
                    if actual_job is not None:
                        actual_job.close()
                    raise OSError('synthetic-close-result-unconfirmed')

        runner._job = FailedJob()
        original = runner.prepare('', deadline=monotonic() + 2)
        self.assertEqual(original.status, 'unconfirmed')
        self.assertFalse(original.cleanup_confirmed)
        self.assertFalse(runner.close(deadline=monotonic() + 1))
        self.assertFalse(runner.cleanup_confirmed)
        self.assertEqual(original.status, 'unconfirmed')


if __name__ == '__main__':
    unittest.main(verbosity=2)
