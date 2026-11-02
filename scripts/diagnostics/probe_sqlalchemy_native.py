"""Fail closed if an isolated SQLAlchemy trial silently loses native extensions.

Run with the trial interpreter, including its isolated worker interpreter.
This checks package identity and loaded native code, not database acceptance.
No installation, network request, database connection or pin change occurs.
"""
import argparse
from importlib import import_module
from importlib.metadata import distribution
import json
from pathlib import Path
import sys
import sysconfig

NATIVE_MODULES = (
    'sqlalchemy.util._collections_cy', 'sqlalchemy.util._immutabledict_cy',
    'sqlalchemy.engine._processors_cy', 'sqlalchemy.engine._result_cy',
    'sqlalchemy.engine._row_cy', 'sqlalchemy.engine._util_cy',
    'sqlalchemy.sql._cache_key_cy', 'sqlalchemy.sql._util_cy',
)


def attest(expected_version, expected_root, expected_native_root=None):
    root = Path(expected_root).resolve(strict=True)
    native_root = root if expected_native_root is None else Path(expected_native_root).resolve(strict=True)
    package = import_module('sqlalchemy')
    metadata = distribution('SQLAlchemy')
    if package.__version__ != expected_version or metadata.version != expected_version:
        raise RuntimeError('SQLAlchemy import/metadata version mismatch')
    if not Path(package.__file__).resolve(strict=True).is_relative_to(root):
        raise RuntimeError('SQLAlchemy imported outside the selected package root')
    records = [entry for entry in metadata.files or ()
               if len(entry.parts) == 2 and entry.parts[0].endswith('.dist-info')
               and entry.parts[1] == 'METADATA']
    if len(records) != 1:
        raise RuntimeError('SQLAlchemy distribution metadata identity unavailable')
    if not Path(metadata.locate_file(records[0])).resolve(strict=True).is_relative_to(root):
        raise RuntimeError('SQLAlchemy metadata resolved outside the selected package root')
    native = import_module('sqlalchemy.util._has_cython')
    if native.HAS_CYEXTENSION is not True:
        raise RuntimeError('SQLAlchemy native extensions unavailable; pure-Python fallback rejected')
    suffix = sysconfig.get_config_var('EXT_SUFFIX')
    if not suffix:
        raise RuntimeError('SQLAlchemy loaded extension does not match the interpreter ABI')
    for name in NATIVE_MODULES:
        extension = import_module(name)
        extension_path = Path(extension.__file__).resolve(strict=True)
        if not extension_path.name.endswith(suffix):
            raise RuntimeError('SQLAlchemy loaded extension does not match the interpreter ABI')
        if not extension_path.is_relative_to(native_root):
            raise RuntimeError('SQLAlchemy native extension loaded outside the selected native root')
        relative = Path(*name.split('.'))
        expected_path = native_root / relative.with_name(relative.name + suffix)
        if extension_path != expected_path.resolve(strict=True):
            raise RuntimeError('SQLAlchemy native extension does not match its exact module path')
        if extension._is_compiled() is not True:
            raise RuntimeError('SQLAlchemy native extension does not report compiled execution')
    return {'sqlalchemy': package.__version__, 'native_enabled': True,
            'native_modules': len(NATIVE_MODULES),
            'extension_suffix': suffix, 'python': '.'.join(map(str, sys.version_info[:3]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-version', required=True)
    parser.add_argument('--expected-package-root', required=True)
    parser.add_argument('--expected-native-root', help='Explicit verified native input root for split-source trials; defaults strictly to package root')
    args = parser.parse_args()
    print(json.dumps(attest(args.expected_version, args.expected_package_root, args.expected_native_root), sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
