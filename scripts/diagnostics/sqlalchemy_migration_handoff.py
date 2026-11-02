"""Replace a finished fixture preparer; no application or PostgreSQL work."""
import math
import os
import sys
from time import monotonic


def execute(python, environment, selected):
    """Explicit supervised migration lane only; exec failures have no fallback.

    The caller must finish verified package/bytecode/native preparation first.
    PID1 and the migration runner retain metrics, deadlines and PG cleanup.
    """
    if (sys.platform != 'linux' or os.getuid() == 0 or os.getppid() != 1
            or selected != '2.1.6' or python != '/work/candidate-venv/bin/python'
            or environment.get('CP_LAYOUT_EXEC_LANE') != 'approved-full-migration'
            or environment.get('CP_COMPARE_VERSION') != selected
            or environment.get('PYTHONPATH') != '/comparison'
            or environment.get('PYTEST_PLUGINS') != 'compare_timing'
            or environment.get('PYTEST_DISABLE_PLUGIN_AUTOLOAD') != '1'):
        raise RuntimeError('Explicit supervised migration handoff required')
    remaining = float(environment['CP_MIGRATION_DEADLINE']) - monotonic()
    if not math.isfinite(remaining) or not 0 < remaining <= 1750:
        raise RuntimeError('Approved migration deadline required')
    print('VERIFIED_MIGRATION_PREPARER_EXEC_HANDOFF', flush=True)
    os.execve(python, [python, '-I', '-B', '/probe/run_one_pg_test.py'], environment)
    raise RuntimeError('Migration exec unexpectedly returned')
