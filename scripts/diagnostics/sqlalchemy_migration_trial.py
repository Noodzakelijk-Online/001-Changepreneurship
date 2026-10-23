"""Full unchanged migration module in one disposable Linux PostgreSQL fixture.

Explicit fixture mounts/limits are required; never an application installer.
--supervise bounds package preparation, tests and cleanup below 30 minutes.
The candidate layout helper invokes this file at /probe/run_one_pg_test.py.
"""
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tarfile
from time import monotonic
import xml.etree.ElementTree as ET

ARCHIVE_SHA = '9b944b654a77275390659f4e5d6af5421cafa3f0ec039031a09fafffacb8fd9c'
DATABASE = 'postgresql+psycopg://deadline_ci@127.0.0.1:55432/cp_migration_ci'
NODE = 'tests/test_postgres_migration_path.py'


def metrics():
    events = dict(line.split() for line in Path('/sys/fs/cgroup/memory.events').read_text().splitlines())
    print(json.dumps({'migration_cgroup_events': events,
        'migration_cgroup_peak': Path('/sys/fs/cgroup/memory.peak').read_text().strip()}), flush=True)
    if int(events.get('oom_kill', '0')):
        raise RuntimeError('Migration fixture recorded an OOM kill')


def stop_group(process):
    # Stop all migration grandchildren too, not only their pytest parent.
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
    if process.poll() is None:
        raise RuntimeError('Migration test process exit unconfirmed')


def supervise():
    if sys.platform != 'linux' or os.getuid() == 0 or os.getpid() != 1:
        raise RuntimeError('Disposable nonroot Linux fixture only')
    # Container PID1 needs an explicit handler. Its hard exit tears down the
    # entire PID namespace, including detached PostgreSQL/pytest sessions.
    # This is an unclean failure, never a graceful-stop observation.
    def hard_abort(signum, frame):
        os._exit(124)

    signal.signal(signal.SIGALRM, hard_abort)
    signal.alarm(1800)
    environment = dict(os.environ)
    environment['CP_MIGRATION_DEADLINE'] = str(monotonic() + 1750)
    process = subprocess.Popen([sys.executable, '-I', '-B',
        '/layout/cached_native_linux.py'], env=environment, start_new_session=True)
    try:
        return process.wait(timeout=1770)
    except subprocess.TimeoutExpired:
        print('MIGRATION_OUTER_BUDGET_EXPIRED', flush=True)
        stop_group(process)
        return 1
    finally:
        metrics()


def main():
    if sys.platform != 'linux' or os.getuid() == 0 or version('SQLAlchemy') != '2.1.6':
        raise RuntimeError('Only isolated native candidate Linux fixture allowed')
    if Path('/sys/fs/cgroup/memory.max').read_text().strip() != str(512 * 1024 * 1024):
        raise RuntimeError('Exact approved 512 MiB limit required')
    deadline = float(os.environ['CP_MIGRATION_DEADLINE'])
    if not 0 < deadline - monotonic() <= 1750:
        raise RuntimeError('Bounded supervisor deadline required')
    archive = Path('/snapshot.tar')
    if sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA:
        raise RuntimeError('Frozen source archive mismatch')
    with tarfile.open(archive) as snapshot:
        snapshot.extractall('/work', members=(member for member in snapshot
            if member.name.split('/')[0] in ('changepreneurship-backend', 'scripts')
            or member.name in ('docs/API_RETENTION_MANIFEST.json', '.github/workflows/ci.yml')),
            filter='data')
    backend = Path('/work/changepreneurship-backend')
    for name in ('requirements.txt', 'requirements-test.txt', 'constraints-py315.txt'):
        if (backend / name).read_bytes() != (Path('/deps') / name).read_bytes():
            raise RuntimeError('Frozen dependency input mismatch: ' + name)
    environment = dict(os.environ)
    environment.update(FLASK_ENV='testing', FLASK_SKIP_DOTENV='1',
        PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
        AUTO_CREATE_SQLITE_SCHEMA='false', ENABLE_TEST_HELPERS='false',
        RATELIMIT_ENABLED='false', SECRET_KEY='synthetic-migration-only-secret',
        SANDBOX_WEBHOOK_SECRET='synthetic-migration-only-webhook', LLM_PROVIDER='mock',
        GROQ_API_KEY='', OPENAI_API_KEY='', ANTHROPIC_API_KEY='',
        DATABASE_URL=DATABASE, POSTGRES_MIGRATION_DATABASE_URL=DATABASE,
        POSTGRES_MIGRATION_DATABASE_CONFIRMED_DISPOSABLE='true')
    environment.pop('POSTGRES_RUNTIME_DATABASE_URL', None)
    environment.pop('POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE', None)
    pg_environment = dict(environment)
    pg_environment.update(LD_LIBRARY_PATH='/opt/cp-pg18/lib:/opt/cp-pg-libs/usr/lib:/opt/cp-pg-libs/lib',
        ICU_DATA='/opt/cp-pg-share/icu/78.1')
    pg = Path('/opt/cp-pg18/bin')
    data = '/tmp/cp_migration_data'
    started = False
    process = None
    try:
        subprocess.run([str(pg / 'initdb'), '-D', data, '-U', 'deadline_ci',
            '--auth=trust', '--no-locale', '--encoding=UTF8'], env=pg_environment, check=True, timeout=30)
        subprocess.run([str(pg / 'pg_ctl'), '-D', data, '-l', '/reports/postgres.log',
            '-w', '-t', '30', '-o', '-p 55432 -c listen_addresses=127.0.0.1 '
            '-c unix_socket_directories=/tmp -c shared_buffers=16MB -c max_connections=16 '
            '-c fsync=off -c full_page_writes=off', 'start'], env=pg_environment, check=True, timeout=40)
        started = True
        subprocess.run([str(pg / 'createdb'), '-h', '127.0.0.1', '-p', '55432',
            '-U', 'deadline_ci', 'cp_migration_ci'], env=pg_environment, check=True, timeout=15)
        # No create_all/stamp: the unchanged test must inspect a fresh empty DB.
        print('FULL_UNCHANGED_MIGRATION_MODULE_START', flush=True)
        process = subprocess.Popen([sys.executable, '-B', '-m', 'pytest',
            '-p', 'no:cacheprovider', NODE, '-vv', '--tb=short',
            '--junitxml=/reports/migration-path.xml'], cwd=backend, env=environment,
            stdin=subprocess.DEVNULL, start_new_session=True)
        next_heartbeat = monotonic() + 45
        while process.poll() is None:
            remaining = deadline - monotonic() - 45  # original PG stop reserve
            if remaining <= 0:
                print('FULL_MIGRATION_TEST_BUDGET_EXPIRED', flush=True)
                stop_group(process)
                return 1
            try:
                process.wait(timeout=min(5, remaining))
            except subprocess.TimeoutExpired:
                pass
            if monotonic() >= next_heartbeat:
                print('FULL_MIGRATION_STILL_RUNNING_NO_VERDICT', flush=True)
                next_heartbeat = monotonic() + 45
        if process.returncode != 0:
            return 1
        report = ET.parse('/reports/migration-path.xml').getroot()
        suites = list(report.iter('testsuite'))
        if (sum(int(suite.attrib['tests']) for suite in suites) != 3
                or any(int(suite.attrib.get(field, '0')) for suite in suites
                    for field in ('failures', 'errors', 'skipped'))):
            raise RuntimeError('Complete three-case migration report required')
        print('FULL_MIGRATION_THREE_CASE_REPORT_CONFIRMED', flush=True)
        return 0
    finally:
        if process is not None and process.poll() is None:
            stop_group(process)
        if started:
            subprocess.run([str(pg / 'pg_ctl'), '-D', data, '-m', 'fast', '-w',
                '-t', '30', 'stop'], env=pg_environment, check=True, timeout=40)
            print('DISPOSABLE_MIGRATION_POSTGRES_GRACEFULLY_STOPPED', flush=True)
        metrics()


if __name__ == '__main__':
    raise SystemExit(supervise() if sys.argv[1:] == ['--supervise'] else main())
