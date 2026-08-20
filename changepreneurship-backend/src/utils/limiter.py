"""Rate limiter instance — import this in routes to apply limits."""
import os
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from src.models.assessment import UserSession
from src.utils.auth import get_session_token

# In test mode (ENABLE_TEST_HELPERS=true) the E2E suite runs 500+ sequential
# tests against the same IP. Redis counters accumulate across runs within the
# same hour, causing spurious 429 failures. Disable rate limiting entirely.
_test_mode = os.getenv("ENABLE_TEST_HELPERS", "false").lower() in ("1", "true", "yes")
_defaults = (
    ["100000000 per day", "10000000 per hour"]
    if _test_mode
    else ["500 per day", "100 per hour"]
)


def authenticated_user_or_ip():
    """Use a stable user quota after authentication, otherwise the client IP."""
    token = get_session_token()
    if token:
        session = UserSession.query.filter_by(session_token=token, is_active=True).first()
        if session and not session.is_expired():
            return f'user:{session.user_id}'
    return get_remote_address()

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=_defaults,
    storage_uri=os.getenv("REDIS_URL", "memory://"),
    enabled=not _test_mode,
    headers_enabled=True,
    retry_after="delta-seconds",
)
