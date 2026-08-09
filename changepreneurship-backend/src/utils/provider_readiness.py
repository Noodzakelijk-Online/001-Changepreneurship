"""Sanitized readiness diagnostics for the repository's live metered AI path.

This module deliberately performs no network request and never returns a
credential value.  It answers only whether the repository-controlled
prerequisites for an authorized provider verification are present.
"""
from __future__ import annotations

import os
from typing import Mapping

from src.services.insights_report_service import InsightsReportService
from src.services.token_pricing import (
    INPUT_RATE_ENV,
    OUTPUT_RATE_ENV,
    is_valid_rate as is_valid_metered_rate,
)
from src.utils.operator_safety_stop import (
    AI_PROVIDER,
    is_capability_stopped,
    operator_safety_stop_status,
)
from src.utils.production_config import (
    configured_llm_provider,
    is_usable_provider_configuration_value,
    is_valid_llm_model,
)


SUPPORTED_PROVIDER_VARIABLES = {
    "groq": ("GROQ_API_KEY",),
}
METERED_PROVIDER = InsightsReportService.PROVIDER


def _present(value: str | None) -> bool:
    return bool((value or "").strip())


def _usable(value: str | None) -> bool:
    return is_usable_provider_configuration_value(value)


def _provider_variables(
    provider: str,
    env: Mapping[str, str],
) -> tuple[list[str], list[str], list[str]]:
    candidates = SUPPORTED_PROVIDER_VARIABLES.get(provider, ())
    present = [name for name in candidates if _usable(env.get(name))]
    invalid = [
        name
        for name in candidates
        if _present(env.get(name)) and not _usable(env.get(name))
    ]
    missing = [name for name in candidates if name not in present]
    return present, missing, invalid


def provider_readiness(env: Mapping[str, str] | None = None) -> dict[str, object]:
    """Return a redacted readiness record without contacting any provider."""
    source = os.environ if env is None else env
    selected_provider = configured_llm_provider(source)
    present, missing, invalid = _provider_variables(
        selected_provider,
        source,
    )
    pricing_configured = (
        is_valid_metered_rate(source.get(INPUT_RATE_ENV))
        and is_valid_metered_rate(source.get(OUTPUT_RATE_ENV))
    )
    configured_model = source.get("LLM_MODEL")
    model = (
        InsightsReportService.DEFAULT_MODEL
        if configured_model is None
        else configured_model
    )
    model_configured = is_valid_llm_model(model)
    stop_status = operator_safety_stop_status(source)
    feature_enabled = (
        stop_status["configuration_valid"]
        and selected_provider == METERED_PROVIDER
        and not is_capability_stopped(AI_PROVIDER, source)
    )
    provider_configured = (
        selected_provider == METERED_PROVIDER
        and selected_provider in SUPPORTED_PROVIDER_VARIABLES
        and not missing
        and not invalid
    )

    if selected_provider not in SUPPORTED_PROVIDER_VARIABLES:
        next_action = (
            f"Set LLM_PROVIDER={METERED_PROVIDER} for the current metered insights path; "
            "other provider clients are not authorized as a live billed fallback."
        )
    elif invalid:
        next_action = (
            "Replace placeholder provider configuration through the protected "
            "deployment secret store, then rerun this diagnostic: "
            + ", ".join(invalid)
        )
    elif missing:
        next_action = (
            "Inject the missing provider variable(s) through the protected deployment "
            "secret store, then rerun this diagnostic: " + ", ".join(missing)
        )
    elif not model_configured:
        next_action = (
            "Set LLM_MODEL to an authorized, non-placeholder model identifier, "
            "then rerun this diagnostic."
        )
    elif not pricing_configured:
        next_action = (
            f"Configure {INPUT_RATE_ENV} and {OUTPUT_RATE_ENV} from the authorized account's "
            "current billing terms, then rerun this diagnostic."
        )
    elif not stop_status["configuration_valid"]:
        next_action = "Correct OPERATOR_SAFETY_STOP; invalid stop configuration fails closed."
    elif not feature_enabled:
        next_action = (
            "After incident approval, remove ai_provider from OPERATOR_SAFETY_STOP and rerun "
            "this diagnostic."
        )
    else:
        next_action = (
            "Repository prerequisites are ready. Verify account/model permission and quota, "
            "then execute docs/PROVIDER_VERIFICATION_RUNBOOK.md with a disposable, explicitly "
            "consented test founder."
        )

    return {
        "diagnostic_kind": "provider_readiness",
        "network_call_performed": False,
        "provider": selected_provider,
        "metered_provider": METERED_PROVIDER,
        "provider_configured": provider_configured,
        "required_variables_present": sorted(present),
        "required_variables_missing": sorted(missing),
        "required_variables_invalid": sorted(invalid),
        "model": model,
        "model_configured": model_configured,
        "pricing_configured": pricing_configured,
        "provider_feature_enabled": feature_enabled,
        "operator_stop_configuration_valid": stop_status["configuration_valid"],
        "account_verification_required": True,
        "manual_next_action": next_action,
        "supported_provider_environment_variables": {
            provider: list(names)
            for provider, names in sorted(SUPPORTED_PROVIDER_VARIABLES.items())
        },
    }
