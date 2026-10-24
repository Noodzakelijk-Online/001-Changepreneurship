"""Pure-stdlib checks; also runnable on the current Python without app imports."""

import ast
import unittest
from concurrent.futures import Future
from pathlib import Path

from tests import concurrency_probe


class RecordingEvent:
    def __init__(self, result):
        self.result = result
        self.waits = []

    def wait(self, timeout=None):
        self.waits.append(timeout)
        return self.result


class ConcurrencyProbeTests(unittest.TestCase):
    def test_reached_boundary_does_not_consume_or_require_worker_completion(self):
        class UninspectedWorker:
            def done(self):
                raise AssertionError("Do not inspect a worker after a successful handshake")

        boundary = RecordingEvent(True)
        concurrency_probe.wait_for_concurrency_boundary(
            boundary, UninspectedWorker(), name="phase4_dedup_scope", timeout=2.5,
        )
        self.assertEqual(boundary.waits, [2.5])

    def test_released_hold_preserves_the_callers_wait_budget(self):
        release = RecordingEvent(True)
        concurrency_probe.hold_concurrency_boundary(release, name="ai_pre_dispatch", timeout=2.5)
        self.assertEqual(release.waits, [2.5])

    def test_missing_boundary_reports_completed_worker_http_status(self):
        worker = Future()
        worker.set_result(503)
        boundary = RecordingEvent(False)
        with self.assertRaisesRegex(AssertionError, "phase4_dedup_scope.*worker_http=503"):
            concurrency_probe.wait_for_concurrency_boundary(boundary, worker, name="phase4_dedup_scope")
        self.assertEqual(boundary.waits, [10])

    def test_missing_boundary_reports_pending_without_waiting_for_worker(self):
        worker = Future()
        boundary = RecordingEvent(False)
        with self.assertRaisesRegex(AssertionError, "phase4_dedup_scope.*worker_pending"):
            concurrency_probe.wait_for_concurrency_boundary(boundary, worker, name="phase4_dedup_scope")
        self.assertEqual(boundary.waits, [10])
        self.assertFalse(worker.done())

    def test_missing_boundary_reports_exception_type_without_secret_message(self):
        worker = Future()
        worker.set_exception(RuntimeError("sensitive-provider-token-must-not-appear"))
        with self.assertRaises(AssertionError) as raised:
            concurrency_probe.wait_for_concurrency_boundary(RecordingEvent(False), worker, name="phase4_dedup_scope")
        self.assertIn("worker_raised=RuntimeError", str(raised.exception))
        self.assertNotIn("sensitive-provider-token", str(raised.exception))

    def test_expired_hold_has_distinct_type_not_generic_application_assertion(self):
        release = RecordingEvent(False)
        with self.assertRaises(AssertionError) as raised:
            concurrency_probe.hold_concurrency_boundary(release, name="ai_pre_dispatch")
        self.assertEqual(type(raised.exception).__name__, "ConcurrencyBoundaryHoldExpired")
        self.assertIn("ai_pre_dispatch", str(raised.exception))
        self.assertEqual(release.waits, [10])

    def test_completed_future_inspection_never_adds_an_unbounded_wait(self):
        class NonblockingFuture(Future):
            def result(self, timeout=None):
                self.observed_timeout = timeout
                if timeout != 0:
                    raise AssertionError("Additional worker wait must be zero")
                return super().result(timeout=timeout)

        worker = NonblockingFuture()
        worker.set_result(200)
        with self.assertRaisesRegex(AssertionError, "worker_http=200"):
            concurrency_probe.wait_for_concurrency_boundary(RecordingEvent(False), worker, name="required_lock")
        self.assertEqual(worker.observed_timeout, 0)

    def test_cancelled_worker_does_not_look_like_a_successful_boundary(self):
        worker = Future()
        self.assertTrue(worker.cancel())
        with self.assertRaisesRegex(AssertionError, "worker_cancelled"):
            concurrency_probe.wait_for_concurrency_boundary(RecordingEvent(False), worker, name="required_lock")

    def test_http_tuple_diagnostic_excludes_private_response_body(self):
        worker = Future()
        worker.set_result((503, {"private": "sensitive-founder-response"}))
        with self.assertRaises(AssertionError) as raised:
            concurrency_probe.wait_for_concurrency_boundary(RecordingEvent(False), worker, name="required_lock")
        self.assertIn("worker_http=503", str(raised.exception))
        self.assertNotIn("sensitive-founder-response", str(raised.exception))

    def test_other_results_report_only_shape_without_repr_or_payload(self):
        class PrivateResult:
            def __repr__(self):
                raise AssertionError("Private worker result must not be rendered")

        for result in (PrivateResult(), (), True, 99, 600, {"private": "never-print-this"}):
            with self.subTest(result_type=type(result).__name__):
                worker = Future()
                worker.set_result(result)
                with self.assertRaises(AssertionError) as raised:
                    concurrency_probe.wait_for_concurrency_boundary(RecordingEvent(False), worker, name="required_lock")
                self.assertIn(f"worker_returned={type(result).__name__}", str(raised.exception))
                self.assertNotIn("never-print-this", str(raised.exception))

    def test_actual_postgres_drivers_release_inside_executor_before_shutdown(self):
        # A source guard, not evidence of real PostgreSQL scheduling or locks.
        cases = (
            ("test_postgres_ai_boundaries.py",
             "test_postgres_ai_account_deletion_before_final_boundary_skips_provider",
             "release_boundary", "_wait_for_report_boundary"),
            ("test_postgres_phase_assumption_concurrency.py",
             "test_postgres_phase_assumption_dedup_waits_and_stays_venture_scoped",
             "release_scope", "wait_for_concurrency_boundary"),
        )
        for filename, function_name, release_name, wait_name in cases:
            with self.subTest(driver=function_name):
                source = (Path(__file__).parent / filename).read_text(encoding="utf-8")
                tree = ast.parse(source, filename=filename)
                function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                                and node.name == function_name)
                pool = next(node for node in ast.walk(function) if isinstance(node, ast.With)
                            and any(isinstance(item.context_expr, ast.Call)
                                    and isinstance(item.context_expr.func, ast.Name)
                                    and item.context_expr.func.id == "ThreadPoolExecutor" for item in node.items))
                protected = next(node for node in pool.body if isinstance(node, ast.Try))
                releases = [node for node in ast.walk(ast.Module(body=protected.finalbody, type_ignores=[]))
                            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                            and isinstance(node.func.value, ast.Name)
                            and node.func.value.id == release_name and node.func.attr == "set"]
                self.assertEqual(len(releases), 1, "Release must run before leaving the executor context")
                waits = [node for node in ast.walk(ast.Module(body=protected.body, type_ignores=[]))
                         if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                         and node.func.id == wait_name]
                self.assertEqual(len(waits), 1, "The initial handshake must be inside the release guard")


if __name__ == "__main__":
    unittest.main()
