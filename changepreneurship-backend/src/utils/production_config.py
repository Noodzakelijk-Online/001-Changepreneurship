"""Fail-closed validation for the Docker production process.

Compose interpolation can prove that a value exists, but it cannot distinguish a
real secret from a copied ``CHANGE_ME`` placeholder.  These checks run before
Flask starts accepting requests.
"""
from __future__ import annotations

import base64
import binascii
import math
import os
from typing import Mapping
from urllib.parse import urlparse

from src.utils.operator_safety_stop import (
    ENVIRONMENT_VARIABLE as OPERATOR_SAFETY_STOP_ENV,
    OperatorSafetyStopConfigurationError,
    parse_operator_safety_stop,
)


PLACEHOLDER_MARKERS = ("change_me", "placeholder", "dev-only", "insecure")
LIVE_PROVIDER_KEYS = (
    "GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY",
    "LLM_API_KEY", "AZURE_OPENAI_API_KEY",
)
_TRUE_VALUES = {"1", "true", "yes"}
_HEX_DIGITS = frozenset("0123456789abcdef")


def is_production_environment(env: Mapping[str, str] | None = None) -> bool:
    """Return whether the configured Flask environment is production.

    Environment values come from deployment configuration and may be supplied
    with incidental casing or whitespace. Normalize them once so every safety
    gate treats ``Production`` exactly like ``production``.
    """
    source = os.environ if env is None else env
    return (source.get("FLASK_ENV", "development") or "").strip().lower() == "production"


def _value_is_placeholder(value: str | None) -> bool:
    return not value or any(marker in value.lower() for marker in PLACEHOLDER_MARKERS)


def _is_valid_rate(value: str | None) -> bool:
    try:
        return value is not None and float(value) >= 0
    except ValueError:
        return False


def _is_enabled(value: str | None) -> bool:
    return (value or "").lower() in _TRUE_VALUES


def _is_valid_fernet_key(value: str | None) -> bool:
    if _value_is_placeholder(value):
        return False
    try:
        decoded = base64.b64decode(value.encode("ascii"), altchars=b"-_", validate=True)
    except (binascii.Error, UnicodeEncodeError, ValueError):
        return False
    return len(decoded) == 32


def _is_bounded_positive_integer(value: str | None, maximum: int) -> bool:
    try:
        return value is not None and 1 <= int(value) <= maximum
    except (TypeError, ValueError):
        return False


def _is_valid_smtp_suppression_list(value: str | None) -> bool:
    normalized = (value or "").strip().lower()
    if normalized == "none":
        return True
    entries = [entry.strip() for entry in normalized.split(",") if entry.strip()]
    return bool(entries) and all(
        len(entry) == 64 and set(entry) <= _HEX_DIGITS
        for entry in entries
    )


def validate_production_environment(env: Mapping[str, str] | None = None) -> list[str]:
    """Return all production configuration faults without disclosing secrets."""
    env = os.environ if env is None else env
    errors: list[str] = []

    secret_key = env.get("SECRET_KEY")
    if _value_is_placeholder(secret_key) or len(secret_key or "") < 32:
        errors.append("SECRET_KEY must be a non-placeholder value of at least 32 characters")

    if not _is_valid_fernet_key(env.get("ENCRYPTION_KEY")):
        errors.append("ENCRYPTION_KEY must be a valid non-placeholder Fernet key")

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

    if _is_enabled(env.get("ENABLE_TEST_HELPERS", "false")):
        errors.append("ENABLE_TEST_HELPERS must be false in production")

    if _is_enabled(env.get("SANDBOX_EXECUTOR_ENABLED", "false")):
        errors.append("SANDBOX_EXECUTOR_ENABLED must be false in production")

    if _is_enabled(env.get("EMAIL_EXECUTOR_ENABLED", "false")):
        if not _is_valid_smtp_suppression_list(
            env.get("SMTP_SUPPRESSION_LIST_SHA256")
        ):
            errors.append(
                "SMTP_SUPPRESSION_LIST_SHA256 must be 'none' or a comma-separated "
                "set of lowercase SHA-256 recipient hashes when email execution is enabled"
            )
        if not _is_bounded_positive_integer(
            env.get("SMTP_RECIPIENT_DAILY_LIMIT"),
            10,
        ):
            errors.append(
                "SMTP_RECIPIENT_DAILY_LIMIT must be an integer from 1 to 10 "
                "when email execution is enabled"
            )
        if not _is_bounded_positive_integer(
            env.get("SMTP_CONNECTION_DAILY_LIMIT"),
            500,
        ):
            errors.append(
                "SMTP_CONNECTION_DAILY_LIMIT must be an integer from 1 to 500 "
                "when email execution is enabled"
            )

    if not _is_enabled(env.get("RATELIMIT_ENABLED", "true")):
        errors.append("RATELIMIT_ENABLED must be enabled in production")

    try:
        parse_operator_safety_stop(env.get(OPERATOR_SAFETY_STOP_ENV))
    except OperatorSafetyStopConfigurationError:
        errors.append(
            f"{OPERATOR_SAFETY_STOP_ENV} must be blank, all, or a comma-separated "
            "set of ai_provider, external_actions, and stripe_checkout"
        )

    if env.get("UPLOAD_MALWARE_SCANNER", "").strip().lower() != "clamav":
        errors.append("UPLOAD_MALWARE_SCANNER must be clamav in production")
    if not env.get("UPLOAD_MALWARE_SCANNER_HOST", "").strip():
        errors.append("UPLOAD_MALWARE_SCANNER_HOST must be set in production")
    try:
        scanner_port = int(env.get("UPLOAD_MALWARE_SCANNER_PORT", ""))
        scanner_timeout = float(env.get("UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS", ""))
        if not 0 < scanner_port < 65536 or not math.isfinite(scanner_timeout) or scanner_timeout <= 0:
            raise ValueError
    except ValueError:
        errors.append("UPLOAD_MALWARE_SCANNER_PORT and UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS must be positive")

    configured_providers = {
        env.get("LLM_PROVIDER", "").strip().lower(),
        *(provider.strip().lower() for provider in env.get("LLM_PROVIDER_CHAIN", "").split(",")),
    }
    if "mock" in configured_providers or env.get("LLM_API_KEY", "").startswith("mock-"):
        errors.append("Mock LLM providers are test-only and must not be configured in production")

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
