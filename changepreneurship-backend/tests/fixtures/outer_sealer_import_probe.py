"""Fresh sealer warmup: real guard/protocol, no Flask/models or database I/O."""
from io import BytesIO
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace

backend = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(backend))
from src.services.owner_http_registry_runtime import _authority_wire, new_operation_authority
from src.services import owner_http_registry_worker as worker
import psycopg


class NoFounderRuntime:
    def find_spec(self, fullname, path=None, target=None):
        if (fullname == 'flask' or fullname.startswith('flask.')
                or fullname == 'flask_sqlalchemy' or fullname.startswith('flask_sqlalchemy.')
                or fullname == 'src.models' or fullname.startswith('src.models.')
                or fullname == 'src.services.owner_http_operation_service'):
            raise AssertionError('Sealer warmup loaded founder ORM/app runtime')


def no_connection(*args, **kwargs):
    raise AssertionError('Sealer warmup must not connect to a database')


psycopg.connect = no_connection
sys.meta_path.insert(0, NoFounderRuntime())
configuration = {'database_url': 'postgresql+psycopg://synthetic@127.0.0.1:1/unused',
    'role': 'sealer', 'authority': _authority_wire(new_operation_authority())}
raw = b'CP-OUTER-REGISTRY-1\n' + json.dumps(configuration).encode('ascii') + b'\n'
output = BytesIO()
original_out = sys.stdout
sys.stdin, sys.stdout = SimpleNamespace(buffer=BytesIO(raw)), SimpleNamespace(buffer=output)
sys.argv = [str(backend / 'src/services/owner_http_registry_worker.py'), str(os.getppid())]
try:
    try:
        worker.main()
    except ValueError as error:
        assert str(error) == 'Invalid outer registry input'  # EOF, not a fake command/ACK
    else:
        raise AssertionError('An absent sealer command cannot complete')
finally:
    sys.stdout = original_out
frames = [json.loads(line) for line in output.getvalue().splitlines()]
assert frames == [{'kind': 'guard-ready', 'version': 1}, {'kind': 'warm-ready', 'version': 1}]
assert not any(name == 'flask' or name.startswith('src.models') for name in sys.modules)
print(json.dumps({'sealer_guarded_model_free_warmup_without_connection': True}), flush=True)
