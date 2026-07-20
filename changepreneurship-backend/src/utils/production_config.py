"""Fail-closed validation for the Docker production process.

Compose interpolation can prove that a value exists, but it cannot distinguish a
real secret from a copied ``CHANGE_ME`` placeholder.  These checks run before
Flask starts accepting requests.
"""
from __future__ import annotations

import os
from typing import Mapping
from urllib.parse import urlparse


PLACEHOLDER_MARKERS = ("change_me", "placeholder", "dev-only", "insecure")
LIVE_PROVIDER_KEYS = (
    "GROQ_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY",
    "LLM_API_KEY", "AZURE_OPENAI_API_KEY",
)


def _value_is_placeholder(value: str | None) -> bool:
    return not value or any(marker in value.lower() for marker in PLACEHOLDER_MARKERS)


def _is_valid_rate(value: str | None) -> bool:
    try:
        return value is not None and float(value) >= 0
    except ValueError:
        return False


def validate_production_environment(env: Mapping[str, str] | None = None) -> list[str]:
    """Return all production configuration faults without disclosing secrets."""
    env = os.environ if env is None else env
    errors: list[str] = []

    secret_key = env.get("SECRET_KEY")
    if _value_is_placeholder(secret_key) or len(secret_key or "") < 32:
        errors.append("SECRET_KEY must be a non-placeholder value of at least 32 characters")

    database_url = env.get("DATABASE_URL", "")
    if _value_is_placeholder(database_url) or not database_url.startswith(("postgresql://", "postgresql+")):
        errors.append("DATABASE_URL must be a non-placeholder PostgreSQL URL")

    redis_url = env.get("REDIS_URL", "")
    if _value_is_placeholder(redis_url) or not redis_url.startswith(("redis://", "rediss://")):
        errors.append("REDIS_URL must be a non-placeholder Redis URL")

    raw_origins = env.get("ALLOWED_ORIGINS", "")
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    if not origins:
        errors.append("ALLOWED_ORIGINS must contain at least one HTTPS origin")
    for origin in origins:
        parsed = urlparse(origin)
        if "*" in origin or parsed.scheme != "https" or not parsed.netloc or parsed.path not in ("", "/") or parsed.query or parsed.fragment:
            errors.append("ALLOWED_ORIGINS must contain only explicit HTTPS origins without paths")
            break

    if env.get("ENABLE_TEST_HELPERS", "false").lower() in {"1", "true", "yes"}:
        errors.append("ENABLE_TEST_HELPERS must be false in production")

    if any(env.get(key) for key in LIVE_PROVIDER_KEYS):
        if not _is_valid_rate(env.get("LLM_INPUT_EUR_PER_M_TOKEN")):
            errors.append("LLM_INPUT_EUR_PER_M_TOKEN must be a non-negative number for a live provider")
        if not _is_valid_rate(env.get("LLM_OUTPUT_EUR_PER_M_TOKEN")):
            errors.append("LLM_OUTPUT_EUR_PER_M_TOKEN must be a non-negative number for a live provider")

    stripe_values = (env.get("STRIPE_SECRET_KEY"), env.get("STRIPE_WEBHOOK_SECRET"))
    if any(stripe_values):
        if _value_is_placeholder(env.get("STRIPE_SECRET_KEY")):
            errors.append("STRIPE_SECRET_KEY must be a non-placeholder value when Stripe is enabled")
        if _value_is_placeholder(env.get("STRIPE_WEBHOOK_SECRET")):
            errors.append("STRIPE_WEBHOOK_SECRET must be a non-placeholder value when Stripe is enabled")
        public_base = env.get("PUBLIC_BASE_URL", "")
        parsed = urlparse(public_base)
        if _value_is_placeholder(public_base) or parsed.scheme != "https" or not parsed.netloc or parsed.path not in ("", "/"):
            errors.append("PUBLIC_BASE_URL must be an explicit HTTPS origin when Stripe is enabled")

    return errors
