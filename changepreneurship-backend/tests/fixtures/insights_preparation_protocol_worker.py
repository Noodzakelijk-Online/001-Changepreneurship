"""Stdlib-only protocol counterexamples; no application, database or SDK."""
import json
from pathlib import Path
import sys
from time import sleep

parent, mode = sys.argv[1:]
if mode not in ('denied', 'boolean-guard', 'boolean-warm', 'malformed-prepared', 'nonfinite-payload', 'extra-frame', 'stall'):
    raise SystemExit(2)
if sys.stdin.buffer.readline(32) != b'CP-INSIGHTS-PREPARE-1\n':
    raise SystemExit(2)
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.services.ai_network_worker import arm_parent_guard
arm_parent_guard(int(parent))


def emit(value):
    sys.stdout.buffer.write(json.dumps(value).encode() + b'\n')
    sys.stdout.buffer.flush()


emit({'kind': 'guard-ready', 'version': True if mode == 'boolean-guard' else 1})
json.loads(sys.stdin.buffer.readline(65536))
emit({'kind': 'warm-ready', 'version': True if mode == 'boolean-warm' else 1})
json.loads(sys.stdin.buffer.readline(65536))
if mode == 'stall':
    sleep(10)
elif mode == 'malformed-prepared':
    emit({'kind': 'prepared', 'value': {}})
elif mode == 'nonfinite-payload':
    emit({'kind': 'prepared', 'value': {'owner_id': 1,
        'assessment': {'phases': [], 'responses': {'synthetic': float('nan')}},
        'prompt': {'system': 'synthetic', 'user': 'synthetic', 'context': None},
        'attempt_key': 'synthetic-private', 'cache_available': False,
        'cached_report': None, 'usage_quote': {'input_tokens': 1, 'output_tokens': 1, 'actual_cost_eur': '1'}}})
else:
    emit({'kind': 'denied', 'value': {'status_code': 401}})
    if mode == 'extra-frame':
        sleep(0.05)
        emit({'kind': 'denied', 'value': {'status_code': 401}})
