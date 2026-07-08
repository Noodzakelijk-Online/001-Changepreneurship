"""Rate limiter instance — import this in routes to apply limits."""
import os
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# In test mode (ENABLE_TEST_HELPERS=true) the E2E suite runs 500+ sequential
# tests against the same IP. Redis counters accumulate across runs within the
# same hour, causing spurious 429 failures. Disable rate limiting entirely.
_test_mode = os.getenv("ENABLE_TEST_HELPERS", "false").lower() in ("1", "true", "yes")
_defaults = (
    ["100000000 per day", "10000000 per hour"]
    if _test_mode
    else ["500 per day", "100 per hour"]
)

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=_defaults,
    storage_uri=os.getenv("REDIS_URL", "memory://"),
    enabled=not _test_mode,
)
