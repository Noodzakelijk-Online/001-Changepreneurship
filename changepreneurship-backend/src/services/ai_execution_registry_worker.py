"""Private registry-only process. Never import src.main, SDKs or founder input.

OS ownership precedes DB credentials; fixed, owner-bound operations call the
same production registry service. An ACK is emitted only after its commit.
"""
import json
import logging
from pathlib import Path
import sys
from uuid import UUID

MAX_FRAME_BYTES = 16_384


def emit(value):
    raw = json.dumps(value, allow_nan=False, separators=(',', ':')).encode('utf-8') + b'\n'
    if len(raw) > MAX_FRAME_BYTES:
        raise ValueError('Registry reply exceeds bound')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def read_frame():
    raw = sys.stdin.buffer.readline(MAX_FRAME_BYTES + 1)
    if not raw or len(raw) > MAX_FRAME_BYTES or not raw.endswith(b'\n'):
        raise ValueError('Invalid registry frame')
    result = json.loads(raw.decode('utf-8', errors='strict'))
    if not isinstance(result, dict):
        raise ValueError('Invalid registry frame')
    return result


def main():
    if len(sys.argv) != 2 or sys.stdin.buffer.readline(32) != b'CP-REGISTRY-2\n':
        return 2
    # Only this installed source's fixed backend root is importable under -I.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.services.ai_network_worker import arm_parent_guard
    arm_parent_guard(int(sys.argv[1]))
    emit({'kind': 'ready', 'version': 1})
    config = read_frame()
    if (set(config) != {'database_url', 'incarnation'}
            or not isinstance(config['database_url'], str) or not 1 <= len(config['database_url']) <= 8192):
        raise ValueError('Invalid registry configuration')
    incarnation = str(UUID(config['incarnation']))
    logging.disable(logging.CRITICAL)
    from src.services.ai_execution_registry_store import ExecutionRegistryStore
    executions = ExecutionRegistryStore(config['database_url'], incarnation)
    try:
        return _run(executions, config, incarnation)
    finally:
        executions.close()


def _run(executions, config, incarnation):
    # Imports/engine configuration only: no owner, reservation, claim or query.
    emit({'kind': 'warm-ready', 'version': 1})
    preparation = read_frame()
    keys = {'op', 'user_id', 'reservation_id', 'attempt_key'}
    if (set(preparation) not in (keys, keys | {'outer_binding'})
            or preparation['op'] != 'prepare'
            or any(type(preparation[key]) is not int or preparation[key] <= 0 for key in ('user_id', 'reservation_id'))):
        raise ValueError('Invalid registry preparation')
    outer_binding = None
    if 'outer_binding' in preparation:
        from src.services.owner_http_registry_runtime import _wire_binding
        outer_binding = _wire_binding(preparation['outer_binding'])
    config.update(preparation)
    user_id = config['user_id']
    with executions:
        claim = executions.prepare_execution(user_id, config['reservation_id'], config['attempt_key'], incarnation,
            **({'outer_binding': outer_binding} if outer_binding is not None else {}))
        emit({'kind': 'prepared', 'seq': 0, 'execution_id': claim.execution_id, 'token': claim.token})
        expected = 1
        while True:
            command = read_frame()
            seq = command.get('seq')
            if type(seq) is not int or seq != expected or command.get('op') not in ('admit', 'poll', 'exit', 'unknown'):
                raise ValueError('Invalid registry command')
            expected += 1
            operation = command['op']
            if operation == 'exit':
                if set(command) != {'seq', 'op', 'provider_outcome', 'input_attempted'} or type(command['input_attempted']) is not bool:
                    raise ValueError('Invalid exit evidence')
                value = executions.record_observed_local_exit(user_id, claim,
                    command['provider_outcome'], input_attempted=command['input_attempted'])
            else:
                if set(command) != {'seq', 'op'}:
                    raise ValueError('Invalid registry operation fields')
                if operation == 'admit':
                    value = executions.admit_execution(user_id, claim,
                        **({'outer_binding': outer_binding} if outer_binding is not None else {}))
                elif operation == 'poll':
                    value = executions.execution_stop_requested(user_id, claim)
                else:
                    value = executions.record_execution_unknown(user_id, claim)
            # Each production helper has committed/rolled back its own fresh
            # operation before this ACK. No owner lock spans SDK I/O.
            emit({'kind': 'ok', 'seq': seq, 'value': value})
            if operation in ('exit', 'unknown'):
                return 0


if __name__ == '__main__':
    try:
        status = main()
    except BaseException:
        # No exception/SQL/config/credential text, and no fabricated no-op ACK.
        status = 2
    raise SystemExit(status)
