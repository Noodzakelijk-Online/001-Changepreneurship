"""Offline contract tests; actual binary loading is a separate runtime probe."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

SPEC = spec_from_file_location('sqlalchemy_native_probe', Path(__file__).with_name('probe_sqlalchemy_native.py'))
probe = module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


class CandidateIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'selected'
        self.other = Path(self.temporary.name) / 'other'
        for directory in (self.root, self.other):
            (directory / 'sqlalchemy').mkdir(parents=True)
            (directory / 'sqlalchemy-2.1.6.dist-info').mkdir()
            (directory / 'sqlalchemy/__init__.py').touch()
            (directory / 'sqlalchemy/native.cpython-315-test.so').touch()
            (directory / 'sqlalchemy-2.1.6.dist-info/METADATA').touch()
        self.package = SimpleNamespace(__version__='2.1.6', __file__=str(self.root / 'sqlalchemy/__init__.py'))
        self.native = SimpleNamespace(HAS_CYEXTENSION=True)
        self.extension = SimpleNamespace(__file__=str(self.root / 'sqlalchemy/native.cpython-315-test.so'))
        self.metadata_root = self.root
        self.metadata = SimpleNamespace(version='2.1.6',
            files=[PurePosixPath('sqlalchemy-2.1.6.dist-info/METADATA')],
            locate_file=lambda path: self.metadata_root / str(path))
        modules = {'sqlalchemy': self.package, 'sqlalchemy.util._has_cython': self.native,
                   'sqlalchemy.util._collections_cy': self.extension}
        self.patches = [patch.object(probe, 'import_module', side_effect=modules.__getitem__),
                        patch.object(probe, 'distribution', return_value=self.metadata),
                        patch.object(probe.sysconfig, 'get_config_var', return_value='.cpython-315-test.so')]
        for replacement in self.patches:
            replacement.start()
            self.addCleanup(replacement.stop)

    def check(self):
        return probe.attest('2.1.6', self.root)

    def test_selected_identity(self):
        self.assertTrue(self.check()['native_enabled'])

    def test_import_version_mismatch(self):
        self.package.__version__ = '2.1.5'
        with self.assertRaisesRegex(RuntimeError, 'version mismatch'):
            self.check()

    def test_metadata_version_mismatch(self):
        self.metadata.version = '2.1.5'
        with self.assertRaisesRegex(RuntimeError, 'version mismatch'):
            self.check()

    def test_foreign_package(self):
        self.package.__file__ = str(self.other / 'sqlalchemy/__init__.py')
        with self.assertRaisesRegex(RuntimeError, 'imported outside'):
            self.check()

    def test_foreign_metadata_even_with_selected_adjacent_package(self):
        # A misleading locate_file('sqlalchemy') must not establish METADATA identity.
        record = self.metadata.files[0]
        self.metadata.locate_file = lambda path: self.other / str(path) if path == record else self.root / str(path)
        with self.assertRaisesRegex(RuntimeError, 'metadata resolved outside'):
            self.check()

    def test_missing_distribution_record(self):
        self.metadata.files = []
        with self.assertRaisesRegex(RuntimeError, 'metadata identity unavailable'):
            self.check()

    def test_pure_python_fallback(self):
        self.native.HAS_CYEXTENSION = False
        with self.assertRaisesRegex(RuntimeError, 'pure-Python fallback rejected'):
            self.check()

    def test_wrong_native_abi_suffix(self):
        self.extension.__file__ = self.package.__file__
        with self.assertRaisesRegex(RuntimeError, 'interpreter ABI'):
            self.check()

    def test_foreign_native_extension(self):
        self.extension.__file__ = str(self.other / 'sqlalchemy/native.cpython-315-test.so')
        with self.assertRaisesRegex(RuntimeError, 'native extension loaded outside'):
            self.check()


if __name__ == '__main__':
    unittest.main()
