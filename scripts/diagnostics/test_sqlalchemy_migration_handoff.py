"""Offline lane/exec contracts; actual full-module verification is separate."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = spec_from_file_location('migration_handoff', Path(__file__).with_name('sqlalchemy_migration_handoff.py'))
handoff = module_from_spec(SPEC)
SPEC.loader.exec_module(handoff)


class ReplacedProcess(Exception):
    pass


class HandoffContracts(unittest.TestCase):
    def setUp(self):
        for replacement in (patch.object(handoff.sys, 'platform', 'linux'),
                patch.object(handoff.os, 'getuid', return_value=1000, create=True),
                patch.object(handoff.os, 'getppid', return_value=1),
                patch.object(handoff, 'monotonic', return_value=100),
                patch.object(handoff, 'print')):
            replacement.start()
            self.addCleanup(replacement.stop)
        self.environment = {'CP_LAYOUT_EXEC_LANE': 'approved-full-migration',
            'CP_COMPARE_VERSION': '2.1.6', 'CP_MIGRATION_DEADLINE': '200',
            'PYTHONPATH': '/comparison', 'PYTEST_PLUGINS': 'compare_timing',
            'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1'}

    def execute(self, **changes):
        handoff.execute('/work/candidate-venv/bin/python', self.environment | changes, '2.1.6')

    def test_exact_interpreter_runner_flags_and_environment_without_copy(self):
        with patch.object(handoff.os, 'execve', side_effect=ReplacedProcess) as replace:
            with self.assertRaises(ReplacedProcess):
                handoff.execute('/work/candidate-venv/bin/python', self.environment, '2.1.6')
        replace.assert_called_once_with('/work/candidate-venv/bin/python',
            ['/work/candidate-venv/bin/python', '-I', '-B', '/probe/run_one_pg_test.py'], self.environment)
        self.assertIs(replace.call_args.args[2], self.environment)

    def test_no_exec_without_exact_lane_and_preparation_environment(self):
        for key in ('CP_LAYOUT_EXEC_LANE', 'CP_COMPARE_VERSION', 'PYTHONPATH',
                'PYTEST_PLUGINS', 'PYTEST_DISABLE_PLUGIN_AUTOLOAD'):
            with patch.object(handoff.os, 'execve') as replace:
                with self.assertRaises(RuntimeError):
                    self.execute(**{key: 'invalid'})
                replace.assert_not_called()

    def test_invalid_deadlines_cannot_execute(self):
        for value in ('nan', 'inf', '-inf', '100', '99', '1851', 'invalid'):
            with patch.object(handoff.os, 'execve') as replace:
                with self.assertRaises((RuntimeError, ValueError)):
                    self.execute(CP_MIGRATION_DEADLINE=value)
                replace.assert_not_called()

    def test_root_or_wrong_parent_cannot_execute(self):
        for name, value in (('getuid', 0), ('getppid', 42)):
            with patch.object(handoff.os, name, return_value=value), patch.object(handoff.os, 'execve') as replace:
                with self.assertRaises(RuntimeError):
                    self.execute()
                replace.assert_not_called()

    def test_other_version_or_target_cannot_execute(self):
        for python, version in (('/bin/python', '2.1.6'), ('/work/candidate-venv/bin/python', '2.1.5')):
            with patch.object(handoff.os, 'execve') as replace:
                with self.assertRaises(RuntimeError):
                    handoff.execute(python, self.environment, version)
                replace.assert_not_called()

    def test_exec_failure_is_not_retried_or_replaced_by_subprocess(self):
        with patch.object(handoff.os, 'execve', side_effect=OSError('synthetic')) as replace:
            with self.assertRaises(OSError):
                self.execute()
        replace.assert_called_once()

    def test_unexpected_return_cannot_be_accepted_as_handoff(self):
        with patch.object(handoff.os, 'execve', return_value=None) as replace:
            with self.assertRaisesRegex(RuntimeError, 'unexpectedly returned'):
                self.execute()
        replace.assert_called_once()


if __name__ == '__main__':
    unittest.main()
