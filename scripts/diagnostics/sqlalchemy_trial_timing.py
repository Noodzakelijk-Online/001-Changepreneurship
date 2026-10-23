"""Optional fixed-schema pytest observer; never changes a test's verdict.

Accept PostgreSQL and the whole-owner erasure diagnostic without logging
absolute paths or parameter values. This observes tests, not application data.
"""
import json
import math
import re
import subprocess
import sys
from threading import Event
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
    try:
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
        sys.__stdout__.write('\n[CP-COMPARE]' + json.dumps(item, sort_keys=True) + '\n')
        sys.__stdout__.flush()
    except Exception:
        # Include optional node/event/JSON allocations, not only the write.
        # Process interruptions remain honored; lost evidence is not a verdict.
        return


def pytest_runtest_logstart(nodeid, location):
    record('start', nodeid)


def pytest_runtest_logreport(report):
    record('phase', report.nodeid, phase=report.when, outcome=report.outcome,
           duration=report.duration)


def pytest_runtest_logfinish(nodeid, location):
    record('finish', nodeid)


# Match only fixed messages from the trusted exception class. Never serialize
# exception text, provider class names, traces, frames or arbitrary arguments.
_PREPARATION_REASONS = {
    'Preparation warmup unconfirmed': 'WARMUP_UNCONFIRMED',
    'HTTP outer control warmup unconfirmed': 'OUTER_WARMUP_UNCONFIRMED',
    'Preparation guard unavailable': 'GUARD_UNAVAILABLE',
    'Preparation warmup unavailable': 'WARMUP_UNAVAILABLE',
    'Preparation acknowledgement unavailable': 'ACK_UNAVAILABLE',
    'Preparation write ownership unavailable': 'WRITE_OWNERSHIP_UNAVAILABLE',
    'Preparation write completion unconfirmed': 'WRITE_UNCONFIRMED',
}
_BUILTIN_ERRORS = ((OSError, 'OS_ERROR'), (TimeoutError, 'TIMEOUT_ERROR'),
    (EOFError, 'EOF_ERROR'), (ValueError, 'VALUE_ERROR'), (TypeError, 'TYPE_ERROR'),
    (RuntimeError, 'RUNTIME_ERROR'), (BrokenPipeError, 'BROKEN_PIPE'))


def _exception_categories(error, unavailable):
    categories, seen = [], set()
    for _ in range(4):
        if id(error) in seen or error is None:
            break
        seen.add(id(error))
        kind = type(error)
        if kind is unavailable:
            args = error.args
            category = (_PREPARATION_REASONS.get(args[0], 'PREPARATION_OTHER')
                if len(args) == 1 and type(args[0]) is str and len(args[0]) <= 96 else 'PREPARATION_OTHER')
        else:
            category = next((label for cls, label in _BUILTIN_ERRORS if kind is cls), 'OTHER')
        categories.append(category)
        if category == 'OTHER':
            break  # unknown exception objects may implement arbitrary getters
        error = error.__context__
    return categories


def _boolean_field(fields, name):
    value = fields.get(name)
    return value if type(value) is bool else None


def pytest_exception_interact(node, call, report):
    """Observe a retained startup error after cleanup, never assert authority.

    raise-from-None hides, but does not discard, Python's exception context.
    No application import, process I/O, cleanup call or error mutation is used.
    State is sampled AFTER cleanup; it cannot establish the failure's cause.
    """
    try:
        safe = safe_node(node.nodeid)
        if safe is None or report.outcome != 'failed' or call.when != 'call':
            return
        module = sys.modules.get('src.services.insights_preparation_runtime')
        if module is None:
            return
        known = vars(module)
        unavailable = known.get('PreparationUnavailable')
        error = call.excinfo.value
        if type(error) is not unavailable:
            return
        owner = vars(error).get('cleanup_owner')
        owners = [known.get('InsightsPreparationRunner'), known.get('_PrewarmedInsightsProcess')]
        http = sys.modules.get('src.services.insights_http_runtime')
        if http is not None:
            owners.append(vars(http).get('InsightsHTTPRunner'))
        if not any(type(owner) is cls for cls in owners):
            return
        fields = vars(owner)
        process = fields.get('_process')
        code = vars(process).get('returncode') if type(process) is subprocess.Popen else None
        if type(code) is not int or not -(2 ** 31) <= code < 2 ** 32:
            code = None
        deadline = fields.get('_startup_deadline')
        elapsed = (monotonic() >= deadline if type(deadline) in (float, int)
            and math.isfinite(deadline) else None)
        item = {'event': 'startup-failure-observation', 'node': safe,
            'exception_chain': _exception_categories(error, unavailable),
            'guard_ready': _boolean_field(fields, '_guard_ready'),
            'local_exit_confirmed': _boolean_field(fields, 'local_exit_confirmed'),
            'cleanup_confirmed': _boolean_field(fields, 'cleanup_confirmed'),
            'cached_process_returncode': code,
            'deadline_elapsed_at_observation': elapsed}
        for name in ('_invalid', '_write_failed', '_expired'):
            event = fields.get(name)
            value = Event.is_set(event) if type(event) is Event else None
            item['observed' + name] = value if type(value) is bool else None
        sys.__stdout__.write('\n[CP-COMPARE]' + json.dumps(item, sort_keys=True) + '\n')
        sys.__stdout__.flush()
    except Exception:
        # Non-runtest-hook exceptions could otherwise abort pytest itself.
        # Losing optional evidence never changes the original failed verdict.
        return
