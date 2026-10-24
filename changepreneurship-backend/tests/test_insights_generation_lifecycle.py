"""Execute the actual production helper AST, without Flask/DB/Redis imports.

Only this context manager is compiled; Event/Thread/Lock are controlled doubles.
These are lifecycle units, not route integration or hard-deadline acceptance.
"""
import ast
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import unittest


ROUTE = Path(__file__).resolve().parents[1] / 'src/routes/ai_routes.py'


class BoundaryHarness:
    def __init__(self, failures=None):
        self.failures = failures or {}
        self.calls = []
        self.events = []
        self.logs = []
        self.acquired = True
        self.renewed = True
        self.service = SimpleNamespace(GENERATION_LOCK_TTL=180)
        harness = self

        class Lock:
            def acquire(self, *, blocking):
                harness.calls.append(('acquire', blocking))
                harness.fail('acquire')
                return harness.acquired

            def extend(self, ttl, *, replace_ttl):
                harness.calls.append(('extend', ttl, replace_ttl))
                harness.fail('extend')
                return harness.renewed

            def release(self):
                harness.calls.append(('release',))
                harness.fail('release')

        class Event:
            def __init__(self):
                self.ordinal = len(harness.events) + 1
                harness.events.append(self)
                self.flag = False
                harness.fail(f'event-{self.ordinal}')

            def set(self):
                harness.calls.append(('set', self.ordinal))
                if self.ordinal == 1:
                    harness.fail('stop')
                self.flag = True

            def is_set(self):
                return self.flag

            def wait(self, _interval):
                return self.flag

        class Thread:
            def __init__(self, *, target, name, daemon):
                harness.calls.append(('thread', name, daemon))
                harness.fail('thread-init')
                self.target = target

            def start(self):
                harness.calls.append(('start',))
                harness.fail('start')

            def join(self, *, timeout):
                harness.calls.append(('join', timeout))
                harness.fail('join')

        self.lock = Lock()
        self.service.generation_lock = lambda _user, _prompt: self.lock
        tree = ast.parse(ROUTE.read_text(encoding='utf-8'), filename=str(ROUTE))
        helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                      and node.name == '_insights_generation_boundary')
        namespace = {
            'contextmanager': contextmanager, 'Event': Event, 'Thread': Thread,
            'logger': SimpleNamespace(error=lambda *args: self.logs.append(args)),
        }
        exec(compile(ast.Module(body=[helper], type_ignores=[]), str(ROUTE), 'exec'), namespace)
        self.boundary = namespace['_insights_generation_boundary']

    def fail(self, stage):
        if stage in self.failures:
            raise self.failures[stage]

    def enter(self):
        return self.boundary(self.service, 7, 'synthetic prompt')

    @property
    def releases(self):
        return self.calls.count(('release',))


class InsightsGenerationLifecycleTests(unittest.TestCase):
    def test_normal_exit_renews_and_releases_once_with_bounded_join(self):
        harness = BoundaryHarness()
        with harness.enter() as renew:
            self.assertTrue(renew())
        self.assertEqual(harness.releases, 1)
        self.assertEqual(harness.calls[-2:], [('join', 1), ('release',)])
        self.assertTrue(harness.events[0].flag)
        self.assertIn(('extend', 180, True), harness.calls)

    def test_body_failure_is_preserved_after_cleanup(self):
        failure = ValueError('synthetic body error')
        harness = BoundaryHarness()
        with self.assertRaises(ValueError) as caught:
            with harness.enter():
                raise failure
        self.assertIs(caught.exception, failure)
        self.assertEqual(harness.releases, 1)

    def assert_setup_releases(self, stage):
        failure = MemoryError('synthetic allocation failure') if stage.startswith('event-') else RuntimeError('synthetic thread setup failure')
        harness = BoundaryHarness({stage: failure})
        with self.assertRaises(type(failure)) as caught:
            with harness.enter():
                self.fail('Failed renewal setup must not enter the protected body')
        self.assertIs(caught.exception, failure)
        self.assertEqual(harness.releases, 1)
        self.assertFalse(any(call[0] == 'join' for call in harness.calls), 'Do not join an unstarted thread')

    def test_first_event_allocation_failure_releases_owned_lock(self):
        self.assert_setup_releases('event-1')

    def test_second_event_allocation_failure_releases_owned_lock(self):
        self.assert_setup_releases('event-2')

    def test_thread_construction_failure_releases_owned_lock(self):
        self.assert_setup_releases('thread-init')

    def test_thread_start_failure_releases_owned_lock(self):
        self.assert_setup_releases('start')

    def test_invalid_renewal_interval_releases_owned_lock(self):
        harness = BoundaryHarness()
        harness.service.GENERATION_LOCK_TTL = object()
        with self.assertRaises(TypeError):
            with harness.enter():
                self.fail('Invalid renewal setup must not enter the body')
        self.assertEqual(harness.releases, 1)

    def test_stop_failure_still_attempts_bounded_join_and_release(self):
        failure = RuntimeError('synthetic stop failure')
        harness = BoundaryHarness({'stop': failure})
        with self.assertRaises(RuntimeError) as caught:
            with harness.enter():
                pass
        self.assertIs(caught.exception, failure)
        self.assertEqual(harness.releases, 1)
        self.assertIn(('join', 1), harness.calls)

    def test_join_failure_still_releases_owned_lock(self):
        failure = RuntimeError('synthetic join failure')
        harness = BoundaryHarness({'join': failure})
        with self.assertRaises(RuntimeError) as caught:
            with harness.enter():
                pass
        self.assertIs(caught.exception, failure)
        self.assertEqual(harness.releases, 1)

    def test_cleanup_errors_do_not_replace_a_body_error_or_expose_messages(self):
        failure = ValueError('synthetic body failure')
        harness = BoundaryHarness({'stop': RuntimeError('private synthetic stop detail'),
                                   'join': OSError('private synthetic join detail')})
        with self.assertRaises(ValueError) as caught:
            with harness.enter():
                raise failure
        self.assertIs(caught.exception, failure)
        self.assertEqual(failure.__notes__, ['Generation renewal cleanup failed: RuntimeError'])
        self.assertEqual(harness.releases, 1)
        self.assertIn(('join', 1), harness.calls)
        self.assertNotIn('private synthetic', repr(harness.logs))

    def test_cleanup_error_does_not_replace_a_thread_start_error(self):
        failure = RuntimeError('synthetic start failure')
        harness = BoundaryHarness({'start': failure, 'stop': ValueError('private synthetic stop detail')})
        with self.assertRaises(RuntimeError) as caught:
            with harness.enter():
                self.fail('No body after failed start')
        self.assertIs(caught.exception, failure)
        self.assertEqual(failure.__notes__, ['Generation renewal cleanup failed: ValueError'])
        self.assertEqual(harness.releases, 1)
        self.assertNotIn('private synthetic', repr(harness.logs))

    def test_cleanup_interruption_is_not_swallowed_and_still_releases(self):
        for stage in ('stop', 'join'):
            with self.subTest(stage=stage):
                failure = KeyboardInterrupt()
                harness = BoundaryHarness({stage: failure})
                with self.assertRaises(KeyboardInterrupt) as caught:
                    with harness.enter():
                        pass
                self.assertIs(caught.exception, failure)
                self.assertEqual(harness.releases, 1)
                self.assertIn(('join', 1), harness.calls)

    def test_setup_interruption_does_not_swallow_or_skip_release(self):
        failure = KeyboardInterrupt()
        harness = BoundaryHarness({'start': failure})
        with self.assertRaises(KeyboardInterrupt) as caught:
            with harness.enter():
                self.fail('No body after interrupted start')
        self.assertIs(caught.exception, failure)
        self.assertEqual(harness.releases, 1)

    def test_release_failure_keeps_existing_type_only_log_and_body_error_policy(self):
        failure = ValueError('synthetic body failure')
        harness = BoundaryHarness({'release': RuntimeError('private synthetic release detail')})
        with self.assertRaises(ValueError) as caught:
            with harness.enter():
                raise failure
        self.assertIs(caught.exception, failure)
        self.assertEqual(harness.releases, 1)
        self.assertEqual(harness.logs[-1][-1], 'RuntimeError')
        self.assertNotIn('private synthetic', repr(harness.logs))

    def test_narrow_service_without_a_lock_preserves_compatibility(self):
        harness = BoundaryHarness()
        harness.service = SimpleNamespace()
        with harness.enter() as renew:
            self.assertTrue(renew())
        self.assertEqual(harness.calls, [])

    def test_unacquired_lock_is_unavailable_and_never_released(self):
        for failure in (None, RuntimeError('private synthetic acquire detail')):
            with self.subTest(error_type=type(failure).__name__):
                harness = BoundaryHarness({'acquire': failure} if failure else {})
                harness.acquired = False
                with harness.enter() as renew:
                    self.assertIsNone(renew)
                self.assertEqual(harness.releases, 0)
                self.assertFalse(any(call[0] == 'thread' for call in harness.calls))
                self.assertNotIn('private synthetic', repr(harness.logs))

    def test_nonrenewable_owned_lock_is_unavailable_but_released_once(self):
        harness = BoundaryHarness()
        harness.lock.extend = None
        with harness.enter() as renew:
            self.assertIsNone(renew)
        self.assertEqual(harness.releases, 1)
        self.assertFalse(any(call[0] == 'thread' for call in harness.calls))

    def test_renewal_failure_stays_fail_closed_and_does_not_repeat_extend(self):
        for failure in (None, RuntimeError('private synthetic renewal detail')):
            with self.subTest(error_type=type(failure).__name__):
                harness = BoundaryHarness({'extend': failure} if failure else {})
                harness.renewed = False
                with harness.enter() as renew:
                    self.assertFalse(renew())
                    self.assertFalse(renew())
                self.assertEqual(harness.releases, 1)
                self.assertEqual(harness.calls.count(('extend', 180, True)), 1)
                self.assertNotIn('private synthetic', repr(harness.logs))


if __name__ == '__main__':
    unittest.main()
