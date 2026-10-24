"""Guarded native idle owner for control tests, not HTTP/SDK acceptance."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.services.ai_network_worker import arm_parent_guard
from src.services.insights_preparation_worker import emit, read_frame

if len(sys.argv) != 2 or sys.stdin.buffer.readline(32) != b'CP-INSIGHTS-PREPARE-1\n':
    raise SystemExit(2)
arm_parent_guard(int(sys.argv[1]))
emit({'kind': 'guard-ready', 'version': 1})
if read_frame() != {'idle': True}:
    raise SystemExit(2)
emit({'kind': 'warm-ready', 'version': 1})
sys.stdin.buffer.read(1)
