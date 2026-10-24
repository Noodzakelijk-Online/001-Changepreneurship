"""Actual worker guard/frame boundary; stop before Groq or any network call."""
import json
import os
from pathlib import Path
import runpy
import sys

variant = sys.argv[1]
assert variant in ('valid', 'invalid', 'empty')
backend = Path(__file__).resolve().parents[2]
worker = backend / 'src/services/ai_network_worker.py'
wrapper = backend.parent / 'scripts/diagnostics/ai_worker_loopback_wrapper.py'
events = []
original_run_path = runpy.run_path


class BeforeSDK(BaseException):
    pass


class ImportBoundary:
    def find_spec(self, fullname, path=None, target=None):
        root = fullname.partition('.')[0]
        if root == 'httpx':
            assert events == ['guard', 'ready', 'validated'], 'HTTPX imported before validated input'
        if root == 'groq':
            assert variant == 'valid' and events == ['guard', 'ready', 'validated']
            import httpx
            assert httpx.Client.__name__ == 'OfflineClient', 'Offline transport hook did not reach live globals'
            assert httpx.Client.__module__ != 'httpx'
            raise BeforeSDK


def observed_worker(path, *args, **kwargs):
    assert Path(path) == worker and not args and kwargs == {'run_name': 'cp_native_worker_under_test'}
    functions = original_run_path(path, **kwargs)
    live = functions['main'].__globals__
    guard, emit, validate = live['arm_parent_guard'], live['emit'], live['validate_frame']

    def guarded(parent):
        assert not events and parent == os.getppid()
        guard(parent)  # genuine installed guard, never a stand-in or early ACK
        events.append('guard')

    def emitted(frame):
        assert events == ['guard'] and frame == {'kind': 'ready', 'version': 1}
        events.append('ready')
        return emit(frame)

    def validated(frame):
        result = validate(frame)
        assert events == ['guard', 'ready'] and result is frame
        events.append('validated')
        return result

    live.update(arm_parent_guard=guarded, emit=emitted, validate_frame=validated)
    return functions


namespace = original_run_path(wrapper, run_name='cp_loopback_order_probe')
sys.meta_path.insert(0, ImportBoundary())
runpy.run_path = observed_worker
sys.argv = [str(wrapper), str(worker), str(os.getppid()), '1', 'success', 'unused-synthetic-marker']
try:
    code = namespace['main']()
except BeforeSDK:
    assert variant == 'valid' and events == ['guard', 'ready', 'validated']
except ValueError:
    assert variant == 'invalid' and events == ['guard', 'ready']
    assert 'httpx' not in sys.modules and 'groq' not in sys.modules
else:
    assert variant == 'empty' and code == 0 and events == ['guard', 'ready']
    assert 'httpx' not in sys.modules and 'groq' not in sys.modules
print(json.dumps({'loopback_order_confirmed': variant}), flush=True)
