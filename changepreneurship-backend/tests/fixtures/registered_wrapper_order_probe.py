"""Controlled wrapper-order test, not an OS-guard or native SQL acceptance probe."""
import importlib.abc
import json
from pathlib import Path
import runpy
import sys

backend = Path(__file__).resolve().parents[2]
mode = sys.argv[1] if len(sys.argv) == 2 else 'success'
assert mode in ('success', 'invalid-quote', 'missing-ack', 'backend-loss', 'raw-rebegin',
    'close-mutation', 'redis-lease-loss', 'settlement-ack-loss', 'resolution-ack-loss',
    'erasure-preparation', 'erasure-sdk-exited', 'erasure-resolution')
sys.path.insert(0, str(backend))
from src.services import insights_preparation_service as preparation

forbidden = ('flask', 'sqlalchemy', 'src.models')
entry_reached = False
observed = []
sentinel = object()


class NoEarlyORM(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if not entry_reached and any(fullname == prefix or fullname.startswith(prefix + '.') for prefix in forbidden):
            raise AssertionError('Registered wrapper loaded ORM/models before production entrypoint')


sys.meta_path.insert(0, NoEarlyORM())


def original_model_factory(configuration):
    from sqlalchemy import event
    from sqlalchemy.orm import Session
    callback = preparation._create_insights_model_app.__globals__['assert_founder_hydration_after_binding']
    assert event.contains(Session, 'loaded_as_persistent', callback)
    assert configuration == {'controlled_order_probe': True}
    observed.append('listener-before-original-factory')
    return sentinel


preparation._create_insights_model_app = original_model_factory
original_run_path = runpy.run_path


def controlled_production_entry(path, *args, **kwargs):
    global entry_reached
    assert Path(path) == backend / 'src/services/insights_http_worker.py'
    assert not args and kwargs == {'run_name': '__main__'}
    assert not any(name == prefix or name.startswith(prefix + '.') for name in sys.modules for prefix in forbidden)
    observed.append('light-before-entrypoint')
    entry_reached = True  # Controlled seam only; never an OS-guard observation.
    assert preparation._create_insights_model_app is not original_model_factory
    assert preparation._create_insights_model_app({'controlled_order_probe': True}) is sentinel
    return {}


runpy.run_path = controlled_production_entry
fixture = backend / 'tests/fixtures/insights_registered_http_worker.py'
sys.argv = [str(fixture), str(backend / 'src/services/insights_http_worker.py'),
    '1', '1', mode, '/tmp/synthetic-wrapper-order-control']
original_run_path(str(fixture), run_name='__main__')
assert observed == ['light-before-entrypoint', 'listener-before-original-factory']
print(json.dumps({'wrapper_light_before_entrypoint_probe': True, 'listener_precedes_original_factory': True, 'mode': mode}))
