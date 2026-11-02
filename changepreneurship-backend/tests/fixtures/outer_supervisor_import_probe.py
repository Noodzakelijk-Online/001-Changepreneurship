"""Fresh actual supervisor import; block database/founder dependencies entirely."""
import importlib.abc
import json
from pathlib import Path
import sys
from time import monotonic

FORBIDDEN = ('flask', 'sqlalchemy', 'src.models', 'src.services.owner_http_operation_service')
class NoDatabaseImports(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if any(fullname == prefix or fullname.startswith(prefix + '.') for prefix in FORBIDDEN):
            raise AssertionError('Supervisor imported a forbidden database/founder dependency: ' + fullname)

assert not any(name == prefix or name.startswith(prefix + '.') for name in sys.modules for prefix in FORBIDDEN)
sys.meta_path.insert(0, NoDatabaseImports())
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
started = monotonic()
from src.services import owner_http_registry_runtime as runtime
authority = runtime.new_operation_authority()
wire = runtime._authority_wire(authority)
assert runtime._wire_authority(wire).binding.operation_id == authority.binding.operation_id
binding = runtime._binding_wire(authority.binding)
assert 'exit_capability' not in binding
assert runtime._wire_binding(binding).operation_id == authority.binding.operation_id
runtime._validate_wire_configuration({'database_url': 'postgresql+psycopg://synthetic@127.0.0.1:1/unused',
    'role': 'primary', 'authority': wire})
from src.services.insights_http_runtime import _valid_response
from src.services.insights_report_identity import _wire_digest
frame = {'kind': 'registered-response-ready', 'status_code': 200,
    'headers': [], 'body': 'e30=', 'nonce': '1' * 32, 'incarnation': '2' * 32}
frame['digest'] = _wire_digest(frame['status_code'], frame['headers'], frame['body'], frame['nonce'], frame['incarnation'])
assert _valid_response(frame)
assert not _valid_response(dict(frame, digest='0' * 64))
assert not any(name == prefix or name.startswith(prefix + '.') for name in sys.modules for prefix in FORBIDDEN)
print(json.dumps({'supervisor_import_without_database_models': True,
    'registered_response_validation_without_database_models': True, 'seconds': monotonic() - started}))
