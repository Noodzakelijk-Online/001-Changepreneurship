"""Offline observer contracts, not PostgreSQL/HTTP behavior verification."""
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'changepreneurship-backend'))
from src.services import insights_preparation_runtime as runtime

SPEC = spec_from_file_location('trial_timing', Path(__file__).with_name('sqlalchemy_trial_timing.py'))
observer = module_from_spec(SPEC)
SPEC.loader.exec_module(observer)
ERASURE = '../scripts/diagnostics/probe_registered_http_erasure.py::test_account_erasure_must_wait_for_original_http_owner_exit[preparation]'
POSTGRES = 'tests/test_postgres_outer_registry_runtime.py::test_unbound_record_is_sealed_only_after_original_owner_exit'


class TimingContracts(unittest.TestCase):
    def setUp(self):
        self.output = StringIO()
        replacement = patch.object(observer.sys, '__stdout__', self.output)
        replacement.start()
        self.addCleanup(replacement.stop)

    def events(self):
        return [json.loads(line.removeprefix('[CP-COMPARE]')) for line in self.output.getvalue().splitlines() if line]

    def test_erasure_is_observed_instead_of_aborting_pytest(self):
        observer.pytest_runtest_logstart(ERASURE, ('unused', 1, 'unused'))
        observer.pytest_runtest_logreport(SimpleNamespace(nodeid=ERASURE, when='call', outcome='passed', duration=0.2))
        observer.pytest_runtest_logfinish(ERASURE, ('unused', 1, 'unused'))
        events = self.events()
        self.assertEqual([event['event'] for event in events], ['start', 'phase', 'finish'])
        self.assertEqual(events[1]['duration'], 0.2)
        self.assertNotIn('[preparation]', self.output.getvalue())

    def test_postgres_node_remains_observed(self):
        observer.pytest_runtest_logstart(POSTGRES, ())
        self.assertTrue(self.events()[0]['node'].startswith('test_postgres_'))

    def test_parameter_values_and_absolute_paths_are_not_logged(self):
        node = '/private/location/test_postgres_example.py::test_example[do-not-log-this-parameter]'
        observer.pytest_runtest_logstart(node, ())
        self.assertEqual(self.events()[0]['node'], 'test_postgres_example.py::test_example')
        self.assertNotIn('private', self.output.getvalue())
        self.assertNotIn('do-not-log', self.output.getvalue())

    def test_parameter_delimiters_cannot_replace_the_logged_function(self):
        node = 'tests/test_postgres_example.py::test_example[synthetic::test_private_customer[foo]'
        observer.pytest_runtest_logstart(node, ())
        self.assertEqual(self.events()[0]['node'], 'test_postgres_example.py::test_example')
        self.assertNotIn('private_customer', self.output.getvalue())

    def test_unrelated_or_malformed_nodes_are_ignored_without_failure(self):
        for node in ('tests/test_other.py::test_example', None, POSTGRES + '\ninvalid', 'missing_function'):
            observer.pytest_runtest_logstart(node, ())
        self.assertEqual(self.events(), [])

    def test_invalid_report_fields_are_ignored(self):
        for values in (('other', 'passed', 1), ('call', 'other', 1), ('call', 'passed', float('nan')),
                       ('call', 'passed', float('inf')), ('call', 'passed', -1), ('call', 'passed', True),
                       ('call', 'passed', None)):
            observer.pytest_runtest_logreport(SimpleNamespace(nodeid=POSTGRES, when=values[0], outcome=values[1], duration=values[2]))
        self.assertEqual(self.events(), [])

    def test_lost_optional_output_does_not_change_test_verdict(self):
        self.output.close()
        observer.pytest_runtest_logstart(ERASURE, ())

    def test_json_allocation_failure_cannot_abort_pytest(self):
        with patch.object(observer.json, 'dumps', side_effect=MemoryError('synthetic-only')):
            observer.pytest_runtest_logreport(SimpleNamespace(nodeid=POSTGRES,
                when='call', outcome='failed', duration=0.2))
        self.assertEqual(self.output.getvalue(), '')

    def test_pre_emission_allocation_failure_cannot_abort_pytest(self):
        with patch.object(observer, 'safe_node', side_effect=MemoryError('synthetic-only')):
            observer.pytest_runtest_logstart(POSTGRES, ())
        self.assertEqual(self.output.getvalue(), '')

    def test_optional_observer_honors_process_interruptions(self):
        for interruption in (KeyboardInterrupt, SystemExit):
            with self.subTest(interruption=interruption.__name__):
                with patch.object(observer, 'safe_node', side_effect=interruption):
                    with self.assertRaises(interruption):
                        observer.pytest_runtest_logstart(POSTGRES, ())

    def startup_error(self):
        config = {'database_url': 'postgresql+psycopg://synthetic@invalid/db',
            'redis_url': '', 'secret_key': 'synthetic-protocol-secret-only', 'provider': 'mock',
            'model': 'synthetic-model', 'api_key': 'do-not-log-private-key',
            'input_rate': '1', 'output_rate': '1', 'operator_stop': ''}
        with patch.object(runtime, '_spawn_worker', side_effect=OSError('do-not-log-private-key')):
            try:
                runtime.InsightsPreparationRunner(config, startup_deadline=runtime.monotonic() + 5)
            except runtime.PreparationUnavailable as error:
                return error
        raise AssertionError('Real constructor did not fail')

    def interact(self, error, outcome='failed'):
        call = SimpleNamespace(when='call', excinfo=SimpleNamespace(value=error))
        report = SimpleNamespace(outcome=outcome)
        observer.pytest_exception_interact(SimpleNamespace(nodeid=POSTGRES), call, report)
        self.assertEqual(report.outcome, outcome)

    def test_real_constructor_hidden_context_has_payload_free_observation(self):
        error = self.startup_error()
        owner = error.cleanup_owner
        context = error.__context__
        self.interact(error)
        event, = self.events()
        self.assertEqual(event['event'], 'startup-failure-observation')
        self.assertEqual(event['exception_chain'], ['WARMUP_UNCONFIRMED', 'OS_ERROR'])
        self.assertFalse(event['guard_ready'])
        self.assertFalse(event['cleanup_confirmed'])
        self.assertIs(error.cleanup_owner, owner)
        self.assertIs(error.__context__, context)
        self.assertTrue(error.__suppress_context__)
        self.assertNotIn('do-not-log', self.output.getvalue())
        self.assertNotIn('postgresql', self.output.getvalue())

    def test_unknown_exception_name_and_message_are_never_observed(self):
        class PrivateCustomerException(Exception):
            def __str__(self):
                raise AssertionError('No string conversion allowed')

            def __repr__(self):
                raise AssertionError('No repr allowed')

        error = self.startup_error()
        error.__context__ = PrivateCustomerException('do-not-log-private-payload')
        self.interact(error)
        self.assertEqual(self.events()[0]['exception_chain'], ['WARMUP_UNCONFIRMED', 'OTHER'])
        self.assertNotIn('PrivateCustomer', self.output.getvalue())
        self.assertNotIn('do-not-log', self.output.getvalue())

    def test_context_cycle_is_bounded(self):
        error = self.startup_error()
        error.__context__ = error
        self.interact(error)
        self.assertEqual(self.events()[0]['exception_chain'], ['WARMUP_UNCONFIRMED'])

    def test_nonfailure_or_unrelated_error_has_no_startup_observation(self):
        self.interact(self.startup_error(), outcome='passed')
        self.interact(ValueError('do-not-log'))
        self.assertEqual(self.events(), [])

    def test_lost_output_cannot_change_original_constructor_failure(self):
        error = self.startup_error()
        self.output.close()
        self.interact(error)
        self.assertEqual(str(error), 'Preparation warmup unconfirmed')


if __name__ == '__main__':
    unittest.main()
