"""Rate limiter instance — import this in routes to apply limits."""
import os
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from src.models.assessment import UserSession
from src.utils.auth import get_session_token

# In test mode (ENABLE_TEST_HELPERS=true) the E2E suite runs 500+ sequential
# tests against the same IP. Redis counters accumulate across runs within the
# same hour, causing spurious 429 failures. Keep the extension initialized
# with a high default quota so focused rate-limit tests can temporarily enable
# it and reset its storage; the shared test fixture disables it by default.
_test_mode = os.getenv("ENABLE_TEST_HELPERS", "false").lower() in ("1", "true", "yes")
_rate_limit_enabled = (
    _test_mode
    or os.getenv("RATELIMIT_ENABLED", "true").lower() not in ("0", "false", "no")
)
_defaults = (
    ["100000000 per day", "10000000 per hour"]
    if _test_mode
    else ["500 per day", "100 per hour"]
)


def authenticated_user_or_ip():
    """Use a stable user quota after authentication, otherwise the client IP."""
    from flask import current_app
    from src.services.insights_http_runtime import _is_pending_transport
    if _is_pending_transport(current_app):
        from src.services.insights_owned_auth import owned_identity
        identity = owned_identity()
        return f'user:{identity[0]}' if identity is not None else get_remote_address()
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
    enabled=_rate_limit_enabled,
    headers_enabled=True,
    retry_after="delta-seconds",
)


def init_limiter(app):
    """Initialize reusable storage, then leave helper-mode throttling off."""
    configured_enabled = app.config.get("RATELIMIT_ENABLED", True)
    if _test_mode:
        # Flask-Limiter skips storage setup when the app-level switch is false.
        # Initialize its in-memory store so focused tests can enable/reset it.
        app.config["RATELIMIT_ENABLED"] = True
    try:
        limiter.init_app(app)
    finally:
        app.config["RATELIMIT_ENABLED"] = configured_enabled
    if _test_mode:
        limiter.enabled = False
