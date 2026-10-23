"""Offline observer contracts, not PostgreSQL/HTTP behavior verification."""
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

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


if __name__ == '__main__':
    unittest.main()
