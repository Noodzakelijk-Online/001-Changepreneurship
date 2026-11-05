"""Fresh real application imports, without the conftest engine-reset workaround."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


BACKEND_ROOT = Path(__file__).resolve().parents[1]


BOOT_SCRIPT = r'''
import json
import sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, sys.argv[1])
from src.main import app, db
from sqlalchemy import text
with app.app_context():
    db.session.execute(text('CREATE TABLE boot_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)'))
    db.session.execute(text("INSERT INTO boot_probe VALUES (1, 'synthetic-only')"))
    db.session.commit()
def read_probe():
    with app.app_context():
        assert db.session.execute(text('SELECT value FROM boot_probe WHERE id=1')).scalar_one() == 'synthetic-only'
read_probe()
# Sequential use in another thread, not concurrent transaction safety.
with ThreadPoolExecutor(max_workers=1) as executor:
    executor.submit(read_probe).result(timeout=5)
with app.app_context():
    print('APP_BOOT_RESULT=' + json.dumps({'pool': type(db.engine.pool).__name__,
        'recycle': db.engine.pool._recycle, 'backend': db.engine.url.get_backend_name()}))
'''


def _boot(database_url):
    # Child receives only synthetic non-production settings, never host keys.
    environment = {
        'PATH': os.environ.get('PATH', os.defpath),
        'SystemRoot': os.environ.get('SystemRoot', os.environ.get('SYSTEMROOT', r'C:\Windows')),
        'SystemDrive': os.environ.get('SystemDrive', 'C:'),
        'TEMP': os.environ.get('TEMP', r'C:\Temp'),
        'FLASK_ENV': 'testing', 'FLASK_SKIP_DOTENV': '1',
        'DATABASE_URL': database_url, 'AUTO_CREATE_SQLITE_SCHEMA': 'false',
        'ENABLE_TEST_HELPERS': 'false', 'RATELIMIT_ENABLED': 'false',
        'LLM_PROVIDER': 'mock', 'OTEL_SDK_DISABLED': 'true',
        'SECRET_KEY': 'synthetic-database-boot-test-key',
        'PYTHONDONTWRITEBYTECODE': '1',
    }
    return subprocess.run([sys.executable, '-I', '-B', '-c', BOOT_SCRIPT, str(BACKEND_ROOT)],
        cwd=BACKEND_ROOT, env=environment, capture_output=True, text=True, timeout=20)


@pytest.mark.parametrize('database_url', [
    'sqlite://', 'sqlite:///', 'sqlite:///:memory:', 'sqlite+pysqlite:///:memory:',
])
def test_real_application_boots_with_in_memory_sqlite(database_url):
    process = _boot(database_url)
    assert process.returncode == 0, process.stderr[-4000:]
    payload = next(line.removeprefix('APP_BOOT_RESULT=') for line in process.stdout.splitlines()
        if line.startswith('APP_BOOT_RESULT='))
    result = json.loads(payload)
    assert result['pool'] == 'StaticPool'
    assert result['backend'] == 'sqlite'
    assert result['recycle'] == -1  # no timer may erase the process-local database


def test_real_application_keeps_file_database_pool_options(tmp_path):
    process = _boot('sqlite:///' + str(tmp_path / 'boot.sqlite'))
    assert process.returncode == 0, process.stderr[-4000:]
    payload = next(line.removeprefix('APP_BOOT_RESULT=') for line in process.stdout.splitlines()
        if line.startswith('APP_BOOT_RESULT='))
    result = json.loads(payload)
    assert result == {'pool': 'QueuePool', 'recycle': 300, 'backend': 'sqlite'}
