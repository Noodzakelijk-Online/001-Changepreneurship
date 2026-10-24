"""Test-only handshakes for diagnosing required concurrency boundaries."""


class ConcurrencyBoundaryHoldExpired(AssertionError):
    """A test's injected hold expired, not an application assertion failure."""


def _worker_outcome(worker):
    if not worker.done():
        return "worker_pending"
    if worker.cancelled():
        return "worker_cancelled"
    try:
        result = worker.result(timeout=0)
    except Exception as exc:
        # Exception messages, HTTP bodies and arbitrary reprs may contain
        # credentials or private venture input. Only report controlled shape.
        return f"worker_raised={type(exc).__name__[:64]}"
    status = result[0] if isinstance(result, tuple) and result else result
    if type(status) is int and 100 <= status <= 599:
        return f"worker_http={status}"
    return f"worker_returned={type(result).__name__[:64]}"


def wait_for_concurrency_boundary(boundary, worker, *, name, timeout=10):
    """Keep the existing handshake budget; inspect completed work without waiting."""
    if not boundary.wait(timeout=timeout):
        raise AssertionError(
            f"{name}: required boundary not reached within {timeout}s; "
            f"{_worker_outcome(worker)}"
        ) from None


def hold_concurrency_boundary(release, *, name, timeout=10):
    """A test timeout must fail, with a recognizable type even if a route catches it."""
    if not release.wait(timeout=timeout):
        raise ConcurrencyBoundaryHoldExpired(
            f"{name}: injected test hold expired after {timeout}s"
        ) from None
