"""Fixed internal preparation process; OS guard precedes all private material."""
from contextlib import redirect_stdout
import json
import logging
import math
from pathlib import Path
import sys
from time import monotonic

MAX_FRAME_BYTES = 2_097_152


def emit(frame):
    raw = json.dumps(frame, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode() + b'\n'
    if len(raw) > MAX_FRAME_BYTES:
        raise ValueError('Preparation reply exceeds bound')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()


def read_frame():
    raw = sys.stdin.buffer.readline(MAX_FRAME_BYTES + 1)
    if not raw or len(raw) > MAX_FRAME_BYTES or not raw.endswith(b'\n'):
        raise ValueError('Invalid preparation input frame')
    result = json.loads(raw.decode('utf-8', errors='strict'))
    if not isinstance(result, dict):
        raise ValueError('Invalid preparation input shape')
    return result


def main():
    if len(sys.argv) != 2 or sys.stdin.buffer.readline(32) != b'CP-INSIGHTS-PREPARE-1\n':
        return 2
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.services.ai_network_worker import arm_parent_guard
    arm_parent_guard(int(sys.argv[1]))
    emit({'kind': 'guard-ready', 'version': 1})
    configuration = read_frame()
    logging.disable(logging.CRITICAL)
    with redirect_stdout(sys.stderr):
        from src.services.insights_preparation_service import create_preparation_app, prepare_insights
        app = create_preparation_app(configuration)
    emit({'kind': 'warm-ready', 'version': 1})
    request = read_frame()
    deadline = request.get('deadline')
    if (set(request) != {'op', 'session_token', 'deadline'} or request['op'] != 'prepare'
            or not isinstance(request['session_token'], str) or len(request['session_token']) > 4096
            or type(deadline) not in (int, float) or not math.isfinite(deadline)
            or not 0 < deadline - monotonic() <= 120):
        return 2
    with redirect_stdout(sys.stderr):
        try:
            kind, value = prepare_insights(app, request['session_token'], deadline)
        except Exception:
            kind, value = 'unavailable', {'status_code': 503}
    if monotonic() >= deadline:
        return 2  # never emit a late success
    emit({'kind': kind, 'value': value})
    return 0


if __name__ == '__main__':
    try:
        exit_status = main()
    except BaseException:
        exit_status = 2
    raise SystemExit(exit_status)
