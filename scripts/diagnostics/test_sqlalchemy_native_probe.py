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

NATIVE_NAMES = (
    'sqlalchemy.util._collections_cy', 'sqlalchemy.util._immutabledict_cy',
    'sqlalchemy.engine._processors_cy', 'sqlalchemy.engine._result_cy',
    'sqlalchemy.engine._row_cy', 'sqlalchemy.engine._util_cy',
    'sqlalchemy.sql._cache_key_cy', 'sqlalchemy.sql._util_cy',
)
SUFFIX = '.cpython-315-test.so'


def native_relative(name):
    path = Path(*name.split('.'))
    return path.with_name(path.name + SUFFIX)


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
            (directory / 'sqlalchemy-2.1.6.dist-info/METADATA').touch()
            for name in NATIVE_NAMES:
                file = directory / native_relative(name)
                file.parent.mkdir(parents=True, exist_ok=True)
                file.touch()
        self.package = SimpleNamespace(__version__='2.1.6', __file__=str(self.root / 'sqlalchemy/__init__.py'))
        self.native = SimpleNamespace(HAS_CYEXTENSION=True)
        self.extensions = {name: SimpleNamespace(__file__=str(self.root / native_relative(name)),
            _is_compiled=lambda: True) for name in NATIVE_NAMES}
        self.extension = self.extensions[NATIVE_NAMES[0]]
        self.metadata_root = self.root
        self.metadata = SimpleNamespace(version='2.1.6',
            files=[PurePosixPath('sqlalchemy-2.1.6.dist-info/METADATA')],
            locate_file=lambda path: self.metadata_root / str(path))
        modules = {'sqlalchemy': self.package, 'sqlalchemy.util._has_cython': self.native,
                   **self.extensions}
        self.patches = [patch.object(probe, 'import_module', side_effect=modules.__getitem__),
                        patch.object(probe, 'distribution', return_value=self.metadata),
                        patch.object(probe.sysconfig, 'get_config_var', return_value=SUFFIX)]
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
        self.extension.__file__ = str(self.other / native_relative(NATIVE_NAMES[0]))
        with self.assertRaisesRegex(RuntimeError, 'native extension loaded outside'):
            self.check()

    def test_foreign_noncollection_native_extension(self):
        name = 'sqlalchemy.engine._result_cy'
        self.extensions[name].__file__ = str(self.other / native_relative(name))
        with self.assertRaisesRegex(RuntimeError, 'native extension loaded outside'):
            self.check()

    def test_explicit_verified_native_root(self):
        for name in NATIVE_NAMES:
            self.extensions[name].__file__ = str(self.other / native_relative(name))
        result = probe.attest('2.1.6', self.root, self.other)
        self.assertEqual(result['native_modules'], 8)

    def test_explicit_native_root_does_not_relax_metadata_origin(self):
        self.metadata_root = self.other
        with self.assertRaisesRegex(RuntimeError, 'metadata resolved outside'):
            probe.attest('2.1.6', self.root, self.other)

    def test_exact_native_module_path(self):
        self.extensions[NATIVE_NAMES[1]].__file__ = self.extension.__file__
        with self.assertRaisesRegex(RuntimeError, 'exact module path'):
            self.check()

    def test_all_native_modules_must_report_compiled(self):
        self.extensions['sqlalchemy.engine._result_cy']._is_compiled = lambda: False
        with self.assertRaisesRegex(RuntimeError, 'compiled execution'):
            self.check()


if __name__ == '__main__':
    unittest.main()
