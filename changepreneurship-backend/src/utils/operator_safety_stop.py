"""Fail-closed operator stops for outbound production capabilities."""
from __future__ import annotations

import os
from typing import Mapping


ENVIRONMENT_VARIABLE = "OPERATOR_SAFETY_STOP"
AI_PROVIDER = "ai_provider"
EXTERNAL_ACTIONS = "external_actions"
STRIPE_CHECKOUT = "stripe_checkout"
KNOWN_CAPABILITIES = frozenset({AI_PROVIDER, EXTERNAL_ACTIONS, STRIPE_CHECKOUT})

_GUIDANCE = {
    AI_PROVIDER: (
        "AI provider access is temporarily stopped by an operator. "
        "No provider request was sent. Please retry after service recovery."
    ),
    EXTERNAL_ACTIONS: (
        "External actions are temporarily stopped by an operator. "
        "No external action was sent. Complete it manually if urgent, "
        "or retry after service recovery."
    ),
    STRIPE_CHECKOUT: (
        "Credit checkout is temporarily stopped by an operator. "
        "No checkout session was created. Please retry after service recovery."
    ),
}


class OperatorSafetyStopConfigurationError(ValueError):
    """Raised when the deployment setting does not name a safe capability set."""


class OperatorSafetyStopActive(RuntimeError):
    """Raised immediately before a stopped capability would contact a provider."""

    code = "OPERATOR_SAFETY_STOP"

    def __init__(self, capability: str):
        self.capability = capability
        super().__init__(guidance_for(capability))


def parse_operator_safety_stop(value: str | None) -> frozenset[str]:
    """Parse the explicit comma-separated capability set; blank means off."""
    raw = (value or "").strip()
    if not raw:
        return frozenset()

    tokens = [token.strip().lower() for token in raw.split(",")]
    if any(not token for token in tokens):
        raise OperatorSafetyStopConfigurationError(
            f"{ENVIRONMENT_VARIABLE} contains an empty capability token"
        )
    if "all" in tokens:
        if len(tokens) != 1:
            raise OperatorSafetyStopConfigurationError(
                f"{ENVIRONMENT_VARIABLE}=all must be used by itself"
            )
        return KNOWN_CAPABILITIES
    if not set(tokens).issubset(KNOWN_CAPABILITIES):
        raise OperatorSafetyStopConfigurationError(
            f"{ENVIRONMENT_VARIABLE} contains an unknown capability"
        )
    return frozenset(tokens)


def operator_safety_stop_status(
    env: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Return only safe identifiers; invalid runtime configuration stops all."""
    source = os.environ if env is None else env
    try:
        active = parse_operator_safety_stop(source.get(ENVIRONMENT_VARIABLE))
        configuration_valid = True
    except OperatorSafetyStopConfigurationError:
        active = KNOWN_CAPABILITIES
        configuration_valid = False
    return {
        "configuration_valid": configuration_valid,
        "active_capabilities": sorted(active),
    }


def is_capability_stopped(
    capability: str,
    env: Mapping[str, str] | None = None,
) -> bool:
    if capability not in KNOWN_CAPABILITIES:
        raise ValueError("Unknown operator safety-stop capability")
    return capability in operator_safety_stop_status(env)["active_capabilities"]


def guidance_for(capability: str) -> str:
    try:
        return _GUIDANCE[capability]
    except KeyError as exc:
        raise ValueError("Unknown operator safety-stop capability") from exc


def require_capability_enabled(
    capability: str,
    env: Mapping[str, str] | None = None,
) -> None:
    """Re-read deployment state at the call boundary and fail closed."""
    if is_capability_stopped(capability, env):
        raise OperatorSafetyStopActive(capability)
