"""Production control worker with fixed post-commit ACK faults only."""
from pathlib import Path
import sys

script, parent, fault = sys.argv[1:]
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.services import owner_http_registry_worker as worker

original_emit = worker.emit


def emit(frame):
    target = {'prepare-ack': 1, 'bind-ack': 2, 'exit-ack': 1}.get(fault)
    if frame.get('kind') == 'ok' and frame.get('seq') == target:
        # The actual production helper has already committed. Do not pretend
        # that losing/corrupting the acknowledgement rolled it back.
        return original_emit(dict(frame, seq=frame['seq'] + 100))
    if frame.get('kind') == 'ok' and fault == 'oversized':
        sys.stdout.buffer.write(b'x' * 16_385 + b'\n')
        sys.stdout.buffer.flush()
        return
    return original_emit(frame)


worker.emit = emit
sys.argv = [script, parent]
try:
    status = worker.main()
except BaseException:
    status = 2
raise SystemExit(status)
