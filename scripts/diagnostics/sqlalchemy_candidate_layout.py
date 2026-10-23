"""Equal verified raw-source/native/checked-bytecode layouts; unchanged PG gate."""
from hashlib import sha256
from importlib.metadata import version
from importlib.util import MAGIC_NUMBER, source_hash
import json
import marshal
import os
from pathlib import Path
import py_compile
import shutil
import subprocess
import sys
import venv
import zipfile

assert sys.platform == 'linux' and version('SQLAlchemy') == '2.1.5'
selected = os.environ['CP_COMPARE_VERSION']
assert selected in ('2.1.5', '2.1.6')
source = Path('/comparison-package')
actual = {p.relative_to(source).as_posix(): p for p in source.rglob('*') if p.is_file()}
assert not any(p.is_symlink() for p in source.rglob('*'))
assert not any(name.endswith('.pyc') for name in actual)
if selected == '2.1.6':
    wheel = Path('/comparison/sqlalchemy-2.1.6-cp315-cp315-musllinux_1_2_x86_64.whl')
    assert sha256(wheel.read_bytes()).hexdigest() == 'c390f76f2fe408aa1a3121f3ca3d5c15698e14d913197417355fe3dc016f787d'
    with zipfile.ZipFile(wheel) as archive:
        entries = {entry.filename: entry for entry in archive.infolist() if not entry.is_dir()}
        assert actual.keys() == entries.keys()
        assert all(path.read_bytes() == archive.read(entries[name]) for name, path in actual.items())
else:
    cached = Path('/usr/local/lib/python3.15/site-packages')
    expected = {p.relative_to(cached).as_posix(): p
        for name in ('sqlalchemy', 'sqlalchemy-2.1.5.dist-info') for p in (cached / name).rglob('*')
        if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}
    assert actual.keys() == expected.keys()
    assert all(path.read_bytes() == expected[name].read_bytes() for name, path in actual.items())
print('READONLY_PACKAGE_BYTES_MATCH_TRUSTED_INPUT', selected, flush=True)
mount, = [line for line in Path('/proc/mounts').read_text().splitlines() if line.split()[1] == '/work']
assert 'noexec' in mount.split()[3].split(',')
target = Path('/work/candidate-venv')
assert not target.exists()
venv.EnvBuilder(with_pip=False, system_site_packages=True, symlinks=True).create(target)
site = target / 'lib/python3.15/site-packages'
for name in ('sqlalchemy', f'sqlalchemy-{selected}.dist-info'):
    shutil.copytree(source / name, site / name)
native_files = [p for p in (site / 'sqlalchemy').rglob('*.so')]
assert len(native_files) == 8
for native in native_files:
    relative = native.relative_to(site)
    assert native.read_bytes() == actual[relative.as_posix()].read_bytes()
    native.unlink()
    native.symlink_to(source / relative)
for name, original in actual.items():
    installed = site / name
    assert installed.read_bytes() == original.read_bytes()
    assert installed.is_symlink() == name.endswith('.so')
    if installed.is_symlink():
        assert installed.resolve(strict=True) == original.resolve(strict=True)
python_files = list((site / 'sqlalchemy').rglob('*.py'))
for file in python_files:
    compiled = Path(py_compile.compile(str(file), doraise=True,
        invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH))
    data = compiled.read_bytes()
    assert data[:4] == MAGIC_NUMBER and int.from_bytes(data[4:8], 'little') == 3
    assert data[8:16] == source_hash(file.read_bytes())
    assert marshal.loads(data[16:]) == compile(file.read_bytes(), str(file), 'exec', dont_inherit=True, optimize=0)
assert not any(p.is_symlink() and p.suffix != '.so' for p in site.rglob('*'))
print(json.dumps({'version': selected, 'verified_checked_hash_pyc': len(python_files),
    'native_symlinks': len(native_files), 'work_noexec': True}), flush=True)
python = str(target / 'bin/python')
subprocess.run([python, '-I', '-B', '/attestation.py', '--expected-version', selected,
    '--expected-package-root', str(site), '--expected-native-root', str(source)], check=True, timeout=10)
environment = dict(os.environ)
environment.update(PYTHONPATH='/comparison', PYTEST_PLUGINS='compare_timing', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
if environment.get('CP_LAYOUT_EXEC_LANE') is not None:
    # Explicit migration-only fixture lane. Native attestation above has
    # completed; do not retain its preparer as another resident Python parent.
    from importlib.util import module_from_spec, spec_from_file_location
    specification = spec_from_file_location('migration_handoff',
        Path(__file__).with_name('sqlalchemy_migration_handoff.py'))
    handoff = module_from_spec(specification)
    specification.loader.exec_module(handoff)
    handoff.execute(python, environment, selected)
    raise RuntimeError('Migration handoff unexpectedly returned')
try:
    raise SystemExit(subprocess.run([python, '-I', '-B', '/probe/run_one_pg_test.py'], env=environment).returncode)
finally:
    events = dict(line.split() for line in Path('/sys/fs/cgroup/memory.events').read_text().splitlines())
    print(json.dumps({'comparison_version': selected, 'cgroup_memory_events': events,
        'cgroup_memory_peak': Path('/sys/fs/cgroup/memory.peak').read_text().strip()}), flush=True)
