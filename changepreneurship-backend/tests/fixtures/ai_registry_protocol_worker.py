"""Synthetic idle registry protocol only; never imports Core or opens a DB."""
from pathlib import Path
import sys
from threading import Event
from uuid import UUID

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from src.services.ai_network_worker import arm_parent_guard
from src.services.ai_execution_registry_worker import emit, read_frame

if len(sys.argv) != 2 or sys.stdin.buffer.readline(32) != b'CP-REGISTRY-2\n':
    raise SystemExit(2)
arm_parent_guard(int(sys.argv[1]))
emit({'kind': 'ready', 'version': 1})
configuration = read_frame()
if (set(configuration) != {'database_url', 'incarnation'}
        or configuration['database_url'] != 'postgresql+psycopg://synthetic@invalid/registry_protocol_only'
        or str(UUID(configuration['incarnation'])) != configuration['incarnation']):
    raise SystemExit(2)
emit({'kind': 'warm-ready', 'version': 1})
# Deliberately ignore pipe EOF: parent-death tests must observe native lifetime
# protection, not a cooperative exit caused by stdin closing with the parent.
Event().wait(30)
