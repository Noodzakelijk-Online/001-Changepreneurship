"""Real guarded registry warmup, without founder ORM imports or DB connection."""
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

backend = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(backend))
from src.services import ai_execution_registry_worker as worker
import psycopg


class NoFounderRuntime:
    def find_spec(self, fullname, path=None, target=None):
        if (fullname == 'flask' or fullname.startswith('flask.')
                or fullname == 'flask_sqlalchemy' or fullname.startswith('flask_sqlalchemy.')
                or fullname == 'src.models' or fullname.startswith('src.models.')
                or fullname == 'src.services.ai_execution_service'
                or fullname == 'src.services.owner_http_operation_service'):
            raise AssertionError('SDK registry warmup loaded founder ORM/app runtime')


def no_connection(*args, **kwargs):
    raise AssertionError('SDK registry warmup must not connect to a database')


psycopg.connect = no_connection
sys.meta_path.insert(0, NoFounderRuntime())
configuration = {'database_url': 'postgresql+psycopg://synthetic@127.0.0.1:1/unused',
    'incarnation': str(uuid4())}
raw = b'CP-REGISTRY-2\n' + json.dumps(configuration).encode('ascii') + b'\n'
output = BytesIO()
original_out = sys.stdout
sys.stdin, sys.stdout = SimpleNamespace(buffer=BytesIO(raw)), SimpleNamespace(buffer=output)
sys.argv = [str(backend / 'src/services/ai_execution_registry_worker.py'), str(os.getppid())]
try:
    try:
        worker.main()
    except ValueError as error:
        assert str(error) == 'Invalid registry frame'
    else:
        raise AssertionError('Absent preparation cannot create a claim or ACK')
finally:
    sys.stdout = original_out
frames = [json.loads(line) for line in output.getvalue().splitlines()]
assert frames == [{'kind': 'ready', 'version': 1}, {'kind': 'warm-ready', 'version': 1}]
assert not any(name == 'flask' or name.startswith('src.models') for name in sys.modules)
print(json.dumps({'sdk_guarded_model_free_warmup_without_connection': True}), flush=True)
