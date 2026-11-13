"""Central anonymous-access contract for registered API endpoints."""
from __future__ import annotations

from types import MappingProxyType


# Endpoint names are used instead of path prefixes so new sibling routes do not
# silently inherit public access. Each entry is an explicit trust-boundary
# exception and must have its own authentication or signature verification.
ANONYMOUS_API_ENDPOINTS = MappingProxyType({
    "auth.login": "auth_entry",
    "auth.register": "auth_entry",
    "auth.forgot_password": "auth_recovery",
    "auth.reset_password": "auth_recovery",
    "auth.verify_email": "auth_verification",
    "onboarding_v1.public_onboarding_preview": "public_onboarding_preview",
    "validation_surveys.get_public_validation_survey": "public_validation_survey",
    "validation_surveys.submit_public_validation_survey": "public_validation_survey",
    "deliverables.get_public_shared_deliverable": "public_shared_deliverable",
    "system_diagnostics.record_public_funnel_event": "public_funnel_telemetry",
    "health": "health",
    "readiness": "readiness",
    "ai.health_check": "health",
    "dashboard.dashboard_health_check": "health",
    "billing.stripe_webhook": "signed_webhook",
    "privacy.recover_account_deletion": "erasure_receipt_bearer",
    "sandbox.sandbox_receive": "signed_callback",
    "cors_preflight": "cors_preflight",
})


def anonymous_access_reason(
    endpoint: str | None,
    *,
    testing: bool,
) -> str | None:
    """Return the explicit reason an endpoint may run without a user session."""
    if endpoint is None:
        return None
    reason = ANONYMOUS_API_ENDPOINTS.get(endpoint)
    if reason:
        return reason
    if testing and endpoint.startswith("test_helpers."):
        return "test_helper"
    return None
