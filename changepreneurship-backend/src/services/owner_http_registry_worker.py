"""Fixed registry-only outer control; no SDK, main, payload or public listener."""
import json
import logging
from pathlib import Path
import sys

MAX_FRAME_BYTES = 16_384


def emit(value):
    raw = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('ascii') + b'\n'
    if len(raw) > MAX_FRAME_BYTES:
        raise ValueError('Outer registry frame exceeds bound')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def read_frame():
    raw = sys.stdin.buffer.readline(MAX_FRAME_BYTES + 1)
    if not raw or len(raw) > MAX_FRAME_BYTES or not raw.endswith(b'\n'):
        raise ValueError('Invalid outer registry input')
    value = json.loads(raw.decode('utf-8', errors='strict'))
    if not isinstance(value, dict):
        raise ValueError('Invalid outer registry input')
    return value


def _create_app(database_url, incarnation):
    from flask import Flask
    from src.models.assessment import db
    # Fixed control helpers need only their explicit mapper/FK closure, not
    # unrelated founder workspace, VOS, notification or product modules.
    import src.models.credits
    import src.models.owner_http_operation
    import src.models.data_consent_log
    app = Flask('outer-registry-' + incarnation)
    app.config.update(SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False, SQLALCHEMY_ECHO=False,
        SQLALCHEMY_ENGINE_OPTIONS={'pool_size': 1, 'max_overflow': 0,
            'pool_timeout': 1, 'pool_pre_ping': False, 'connect_args': {
                'connect_timeout': 2, 'application_name': app.name,
                'options': '-c statement_timeout=1000 -c lock_timeout=500 -c idle_in_transaction_session_timeout=1000'}})
    db.init_app(app)
    return app


def _run_sealer(database_url, authority):
    from src.services.owner_http_sealer import ParentSealer
    sealer = ParentSealer(database_url, authority)
    try:
        emit({'kind': 'warm-ready', 'version': 1})
        command = read_frame()
        if (set(command) != {'op', 'seq'} or type(command.get('seq')) is not int
                or command['seq'] != 1 or command.get('op') not in ('exit', 'unknown')):
            raise ValueError('Invalid outer registry command')
        value = sealer.seal(observed_exit=command['op'] == 'exit')
        emit({'kind': 'ok', 'seq': 1, 'value': value})
        return 0
    finally:
        sealer.close()


def main():
    if len(sys.argv) != 2 or sys.stdin.buffer.readline(32) != b'CP-OUTER-REGISTRY-1\n':
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.services.ai_network_worker import arm_parent_guard
    arm_parent_guard(int(sys.argv[1]))
    emit({'kind': 'guard-ready', 'version': 1})
    config = read_frame()
    from src.services.owner_http_registry_runtime import _validate_configuration, _wire_authority
    _validate_configuration(config)
    authority = _wire_authority(config['authority'])
    logging.disable(logging.CRITICAL)
    if config['role'] == 'sealer':
        return _run_sealer(config['database_url'], authority)
    app = _create_app(config['database_url'], authority.binding.supervisor_incarnation)
    from src.services import owner_http_operation_service as operations
    emit({'kind': 'warm-ready', 'version': 1})
    with app.app_context():
        prepared, bound = False, False
        for expected in range(1, 9):
            command = read_frame()
            operation, sequence = command.get('op'), command.get('seq')
            if (type(sequence) is not int or sequence != expected
                    or operation not in (('prepare', 'bind', 'authenticate-bind') if config['role'] == 'primary' else ('exit', 'unknown'))):
                raise ValueError('Invalid outer registry command')
            if operation == 'authenticate-bind':
                if (set(command) != {'op', 'seq', 'selected_token', 'bind_for_ai'} or not prepared or bound
                        or not isinstance(command['selected_token'], str)
                        or not 1 <= len(command['selected_token']) <= 8192
                        or type(command['bind_for_ai']) is not bool):
                    raise ValueError('Invalid outer registry authentication')
                bound = True
                value = operations.authenticate_and_bind_owner(authority.binding,
                    command['selected_token'], bind_for_ai=command['bind_for_ai'])
            elif operation == 'bind':
                if (set(command) != {'op', 'seq', 'user_id'} or not prepared or bound
                        or type(command['user_id']) is not int or command['user_id'] <= 0):
                    raise ValueError('Invalid outer registry binding')
                bound = True  # one attempt, no bind replay after false/uncertain
                value = operations.bind_owner(authority.binding, command['user_id'])
            else:
                if set(command) != {'op', 'seq'}:
                    raise ValueError('Invalid outer registry fields')
                if operation == 'prepare':
                    if prepared:
                        raise ValueError('Outer registry already prepared')
                    prepared = True
                    value = operations.prepare_operation(authority)
                elif operation == 'exit':
                    value = operations.confirm_observed_outer_exit(authority)
                else:
                    value = operations.record_outer_unknown(authority)
            # Commit is complete before any ACK. Missing ACK is not rollback.
            emit({'kind': 'ok', 'seq': sequence, 'value': value})
            if operation in ('exit', 'unknown'):
                return 0
    return 2


if __name__ == '__main__':
    try:
        status = main()
    except BaseException:
        status = 2  # never exception/config/credential/SQL text or fake ACK
    raise SystemExit(status)
