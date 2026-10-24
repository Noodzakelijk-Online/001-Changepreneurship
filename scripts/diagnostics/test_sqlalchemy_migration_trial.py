"""Offline fixed-field snapshot contracts, not database migration acceptance."""
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = spec_from_file_location('migration_trial', Path(__file__).with_name('sqlalchemy_migration_trial.py'))
trial = module_from_spec(SPEC)
SPEC.loader.exec_module(trial)


class MigrationSnapshotContracts(unittest.TestCase):
    def setUp(self):
        self.output = StringIO()
        replacement = patch.object(trial.sys, '__stdout__', self.output)
        replacement.start()
        self.addCleanup(replacement.stop)

    def data(self, path):
        return {'memory.current': '300\n', 'memory.peak': '400\n',
            'memory.stat': 'file 100\nanon 180\nshmem 60\nkernel 20\nfuture_private_key 999\n'}[path.name]

    def test_fixed_keys_only_and_shared_memory_is_not_double_counted(self):
        with patch.object(trial.Path, 'read_text', lambda path: self.data(path)):
            trial.memory_snapshot('before-test')
        event = json.loads(self.output.getvalue().strip().removeprefix('[CP-MIGRATION-MEMORY]'))
        self.assertEqual(event['current'], 300)
        self.assertEqual(event['peak'], 400)
        self.assertEqual(event['stat'], {'anon': 180, 'file': 100, 'shmem': 60, 'kernel': 20})
        self.assertNotIn('total', event)  # file already includes shmem
        self.assertNotIn('future_private_key', self.output.getvalue())

    def test_unknown_observation_label_never_reads_or_logs(self):
        with patch.object(trial.Path, 'read_text', side_effect=AssertionError('No read allowed')):
            trial.memory_snapshot('private-synthetic-path')
        self.assertEqual(self.output.getvalue(), '')

    def test_optional_read_failure_does_not_change_test_verdict(self):
        with patch.object(trial.Path, 'read_text', side_effect=OSError('do-not-log')):
            trial.memory_snapshot('running')
        self.assertEqual(self.output.getvalue(), '')

    def test_memory_exhaustion_in_optional_snapshot_cannot_skip_cleanup(self):
        with patch.object(trial.Path, 'read_text', side_effect=MemoryError('synthetic-exhaustion')):
            trial.memory_snapshot('before-cleanup')
        self.assertEqual(self.output.getvalue(), '')

    def test_malformed_or_negative_numbers_are_not_emitted(self):
        for raw in ('private-value', '-1'):
            with patch.object(trial.Path, 'read_text', return_value=raw):
                trial.memory_snapshot('running')
        self.assertEqual(self.output.getvalue(), '')

    def test_closed_output_does_not_change_test_verdict(self):
        self.output.close()
        with patch.object(trial.Path, 'read_text', lambda path: self.data(path)):
            trial.memory_snapshot('running')

    def test_small_wal_is_exact_opt_in_for_the_supervised_lane(self):
        base = trial.postgres_options({})
        bounded = trial.postgres_options({'CP_MIGRATION_WAL_PROFILE': 'bounded-reserve',
            'CP_LAYOUT_EXEC_LANE': 'approved-full-migration'})
        self.assertEqual(bounded, base + ' -c min_wal_size=32MB -c max_wal_size=64MB')
        self.assertIn('fsync=off', base)
        self.assertIn('full_page_writes=off', base)
        self.assertNotIn('wal_level', bounded)
        self.assertNotIn('archive_mode', bounded)

    def test_unknown_or_unsupervised_wal_profile_is_rejected(self):
        for environment in ({'CP_MIGRATION_WAL_PROFILE': 'invalid'},
                {'CP_MIGRATION_WAL_PROFILE': 'bounded-reserve'}):
            with self.assertRaises(RuntimeError):
                trial.postgres_options(environment)


if __name__ == '__main__':
    unittest.main()
