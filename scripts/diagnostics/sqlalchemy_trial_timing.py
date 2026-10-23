"""Optional fixed-schema pytest observer; never changes a test's verdict.

Accept PostgreSQL and the whole-owner erasure diagnostic without logging
absolute paths or parameter values. This observes tests, not application data.
"""
import json
import math
import re
import sys
from time import monotonic

START = monotonic()
MODULE = re.compile(r'test_postgres_[a-z0-9_]+\.py\Z')
FUNCTION = re.compile(r'test_[a-z0-9_]{1,180}\Z')
PHASES = frozenset(('setup', 'call', 'teardown'))
OUTCOMES = frozenset(('passed', 'failed', 'skipped'))


def safe_node(nodeid):
    if not isinstance(nodeid, str):
        return None
    module_path, separator, tail = nodeid.partition('::')
    if not separator:
        return None
    module = module_path.replace('\\', '/').rsplit('/', 1)[-1]
    # Remove parameters before interpreting separators: parameter text can
    # itself contain '::test_...' and must never become a logged identifier.
    function = tail.split('[', 1)[0].rsplit('::', 1)[-1]
    if (not MODULE.fullmatch(module) and module != 'probe_registered_http_erasure.py') or not FUNCTION.fullmatch(function):
        return None
    return module + '::' + function


def record(event, nodeid, *, phase=None, outcome=None, duration=None):
    node = safe_node(nodeid)
    if node is None or event not in ('start', 'phase', 'finish'):
        return
    item = {'event': event, 'node': node, 'seconds': round(monotonic() - START, 6)}
    if event == 'phase':
        if phase not in PHASES or outcome not in OUTCOMES or isinstance(duration, bool):
            return
        try:
            elapsed = float(duration)
        except (TypeError, ValueError, OverflowError):
            return
        if not math.isfinite(elapsed) or elapsed < 0:
            return
        item.update(phase=phase, outcome=outcome, duration=round(elapsed, 6))
    try:
        sys.__stdout__.write('\n[CP-COMPARE]' + json.dumps(item, sort_keys=True) + '\n')
        sys.__stdout__.flush()
    except (OSError, ValueError):
        # Losing optional diagnostic output must not fabricate a test failure.
        return


def pytest_runtest_logstart(nodeid, location):
    record('start', nodeid)


def pytest_runtest_logreport(report):
    record('phase', report.nodeid, phase=report.when, outcome=report.outcome,
           duration=report.duration)


def pytest_runtest_logfinish(nodeid, location):
    record('finish', nodeid)
