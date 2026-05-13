"""Rate limiter instance — import this in routes to apply limits."""
import os
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

# In test mode (ENABLE_TEST_HELPERS=true) the E2E suite runs 300+ sequential
# tests against the same IP and same user — rate limits must be raised to avoid
# spurious 429 failures that have nothing to do with application correctness.
_test_mode = os.getenv("ENABLE_TEST_HELPERS", "false").lower() in ("1", "true", "yes")
_defaults = (
    ["20000 per day", "2000 per hour"]
    if _test_mode
    else ["500 per day", "100 per hour"]
)

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=_defaults,
    storage_uri=os.getenv("REDIS_URL", "memory://"),
)
