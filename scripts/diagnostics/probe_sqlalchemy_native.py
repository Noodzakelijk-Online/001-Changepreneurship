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


def attest(expected_version, expected_root):
    root = Path(expected_root).resolve(strict=True)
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
    extension = import_module('sqlalchemy.util._collections_cy')
    extension_path = Path(extension.__file__).resolve(strict=True)
    if not suffix or not extension_path.name.endswith(suffix):
        raise RuntimeError('SQLAlchemy loaded extension does not match the interpreter ABI')
    if not extension_path.is_relative_to(root):
        raise RuntimeError('SQLAlchemy native extension loaded outside the selected package root')
    return {'sqlalchemy': package.__version__, 'native_enabled': True,
            'extension_suffix': suffix, 'python': '.'.join(map(str, sys.version_info[:3]))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-version', required=True)
    parser.add_argument('--expected-package-root', required=True)
    args = parser.parse_args()
    print(json.dumps(attest(args.expected_version, args.expected_package_root), sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
