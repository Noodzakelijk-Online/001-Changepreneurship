"""Fail-closed validation for the Docker production process.

Compose interpolation can prove that a value exists, but it cannot distinguish a
real secret from a copied ``CHANGE_ME`` placeholder.  These checks run before
Flask starts accepting requests.
"""
from __future__ import annotations

import base64
import binascii
import ipaddress
import math
import os
from typing import Mapping
from urllib.parse import urlparse

import idna

from src.services.token_pricing import is_valid_rate as is_valid_metered_rate
from src.utils.operator_safety_stop import (
    ENVIRONMENT_VARIABLE as OPERATOR_SAFETY_STOP_ENV,
    OperatorSafetyStopConfigurationError,
    parse_operator_safety_stop,
)


PLACEHOLDER_MARKERS = ("change_me", "placeholder", "dev-only", "insecure")
METERED_LLM_PROVIDER = "groq"
LIVE_PROVIDER_KEYS = (
    "GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY",
    "LLM_API_KEY", "AZURE_OPENAI_API_KEY",
)
PROVIDER_CONFIGURATION_VALUES = (
    *LIVE_PROVIDER_KEYS,
    "AZURE_OPENAI_ENDPOINT",
    "LLM_MODEL",
)
_TRUE_VALUES = {"1", "true", "yes"}
_HEX_DIGITS = frozenset("0123456789abcdef")
_NON_PUBLIC_DNS_SUFFIXES = frozenset({
    "corp",
    "home",
    "home.arpa",
    "internal",
    "lan",
    "local",
    "localdomain",
    "localhost",
})


def is_production_environment(env: Mapping[str, str] | None = None) -> bool:
    """Return whether the configured Flask environment is production.

    Environment values come from deployment configuration and may be supplied
    with incidental casing or whitespace. Normalize them once so every safety
    gate treats ``Production`` exactly like ``production``.
    """
    source = os.environ if env is None else env
    return (source.get("FLASK_ENV", "development") or "").strip().lower() == "production"


def is_placeholder_configuration_value(value: str | None) -> bool:
    """Return whether a configured value is empty or visibly non-operational."""
    if not isinstance(value, str):
        return True
    normalized = value.strip().lower()
    return not normalized or any(
        marker in normalized
        for marker in PLACEHOLDER_MARKERS
    )


def configured_llm_provider(env: Mapping[str, str]) -> str:
    """Return the normalized provider selected for the metered insights path."""
    configured = env.get("LLM_PROVIDER")
    if configured is None:
        return METERED_LLM_PROVIDER
    return configured.strip().lower()


def is_usable_provider_configuration_value(value: str | None) -> bool:
    """Reject missing, padded, or visibly non-operational provider values."""
    return (
        isinstance(value, str)
        and value == value.strip()
        and not is_placeholder_configuration_value(value)
    )


def is_valid_llm_model(value: str | None) -> bool:
    """Return whether a model identifier is safe to pass to the live client."""
    return (
        is_usable_provider_configuration_value(value)
        and not any(character.isspace() for character in value)
    )


def _is_enabled(value: str | None) -> bool:
    return (value or "").strip().lower() in _TRUE_VALUES


def _is_valid_fernet_key(value: str | None) -> bool:
    if is_placeholder_configuration_value(value):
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


def stripe_secret_key_mode(value: str | None) -> bool | None:
    """Return the Stripe server-key mode without exposing the key itself.

    ``True`` means live mode, ``False`` means test mode, and ``None`` means the
    value is not a recognized Stripe server-side secret/restricted key.  The
    helper intentionally validates only the documented mode-bearing prefix;
    Stripe remains the authority for whether a key is active and permitted.
    """
    if not isinstance(value, str):
        return None
    normalized = value.strip()
    if normalized != value:
        return None
    if normalized.startswith(("sk_live_", "rk_live_")):
        return True
    if normalized.startswith(("sk_test_", "rk_test_")):
        return False
    return None


def is_valid_stripe_webhook_secret(value: str | None) -> bool:
    """Return whether a non-placeholder value has Stripe's signing-secret prefix."""
    if is_placeholder_configuration_value(value):
        return False
    normalized = value.strip()
    if normalized != value:
        return False
    return normalized.startswith("whsec_") and len(normalized) > len("whsec_")


def _is_whatwg_ipv4_number(part: str) -> bool:
    """Return whether a URL host label enters WHATWG's IPv4 number parser."""
    normalized = part.lower()
    return (
        normalized.startswith("0x")
        and all(character in _HEX_DIGITS for character in normalized[2:])
    ) or normalized.isdigit()


def _looks_like_whatwg_ipv4(hostname: str) -> bool:
    """Detect hosts browsers attempt to normalize as legacy numeric IPv4."""
    return _is_whatwg_ipv4_number(hostname.rsplit(".", 1)[-1])


def _is_valid_punycode_label(label: str) -> bool:
    """Return whether a label round-trips under browser-aligned IDNA2008."""
    if not label.startswith("xn--"):
        return False
    try:
        decoded = idna.decode(label, uts46=True, std3_rules=True)
        canonical = idna.encode(
            decoded,
            uts46=True,
            std3_rules=True,
        ).decode("ascii")
    except idna.IDNAError:
        return False
    return canonical == label


def _canonical_url_host(hostname: str) -> str | None:
    """Return a canonical public DNS host, or ``None`` for unsafe authorities."""
    if not hostname or "%" in hostname:
        return None
    try:
        hostname.encode("ascii")
    except UnicodeEncodeError:
        return None

    try:
        ipaddress.ip_address(hostname)
    except ValueError:
        pass
    else:
        return None

    if len(hostname) > 253:
        return None
    labels = hostname.split(".")
    final_label = labels[-1]
    if (
        len(labels) < 2
        or _looks_like_whatwg_ipv4(hostname)
        or not (
            final_label.isalpha()
            or _is_valid_punycode_label(final_label)
        )
        or any(
            label.startswith("xn--") and not _is_valid_punycode_label(label)
            for label in labels
        )
        or any(
            hostname == suffix or hostname.endswith(f".{suffix}")
            for suffix in _NON_PUBLIC_DNS_SUFFIXES
        )
        or any(
            not label
            or len(label) > 63
            or label[0] == "-"
            or label[-1] == "-"
            or not all(
                character.isalnum() or character == "-"
                for character in label
            )
            for label in labels
        )
    ):
        return None
    return hostname.lower()


def is_valid_public_https_origin(value: str | None) -> bool:
    """Return whether ``value`` is one canonical public-DNS HTTPS origin."""
    if (
        not isinstance(value, str)
        or value != value.strip()
        or is_placeholder_configuration_value(value)
        or "\\" in value
        or any(character.isspace() for character in value)
    ):
        return False

    try:
        parsed = urlparse(value)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        return False

    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or not hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path
        or parsed.params
        or parsed.query
        or parsed.fragment
        or port == 443
        or (port is not None and not 1 <= port <= 65535)
    ):
        return False

    canonical_host = _canonical_url_host(hostname)
    if canonical_host is None:
        return False
    canonical_authority = (
        canonical_host if port is None else f"{canonical_host}:{port}"
    )
    return value == f"https://{canonical_authority}"


def validate_production_environment(env: Mapping[str, str] | None = None) -> list[str]:
    """Return all production configuration faults without disclosing secrets."""
    env = os.environ if env is None else env
    errors: list[str] = []

    secret_key = env.get("SECRET_KEY")
    if is_placeholder_configuration_value(secret_key) or len(secret_key or "") < 32:
        errors.append("SECRET_KEY must be a non-placeholder value of at least 32 characters")

    if not _is_valid_fernet_key(env.get("ENCRYPTION_KEY")):
        errors.append("ENCRYPTION_KEY must be a valid non-placeholder Fernet key")

    database_url = env.get("DATABASE_URL", "")
    if is_placeholder_configuration_value(database_url) or not database_url.startswith(("postgresql://", "postgresql+")):
        errors.append("DATABASE_URL must be a non-placeholder PostgreSQL URL")

    redis_url = env.get("REDIS_URL", "")
    if is_placeholder_configuration_value(redis_url) or not redis_url.startswith(("redis://", "rediss://")):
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

    selected_provider = configured_llm_provider(env)
    configured_providers = {
        selected_provider,
        *(provider.strip().lower() for provider in env.get("LLM_PROVIDER_CHAIN", "").split(",")),
    }
    if "mock" in configured_providers or env.get("LLM_API_KEY", "").strip().lower().startswith("mock-"):
        errors.append("Mock LLM providers are test-only and must not be configured in production")

    if "LLM_PROVIDER" in env and selected_provider != METERED_LLM_PROVIDER:
        errors.append(
            "LLM_PROVIDER must select the supported metered insights provider"
        )

    if "LLM_MODEL" in env and not is_valid_llm_model(env.get("LLM_MODEL")):
        errors.append(
            "LLM_MODEL must be an unpadded, non-placeholder model identifier"
        )

    if any(env.get(key) for key in LIVE_PROVIDER_KEYS):
        invalid_provider_values = sorted(
            key
            for key in PROVIDER_CONFIGURATION_VALUES
            if env.get(key)
            and key != "LLM_MODEL"
            and not is_usable_provider_configuration_value(env.get(key))
        )
        if invalid_provider_values:
            errors.append(
                "Provider configuration values must not be placeholders or padded: "
                + ", ".join(invalid_provider_values)
            )
        if not is_usable_provider_configuration_value(env.get("GROQ_API_KEY")):
            errors.append(
                "GROQ_API_KEY must be configured for the metered insights provider"
            )
        if not is_valid_metered_rate(env.get("LLM_INPUT_EUR_PER_M_TOKEN")):
            errors.append(
                "LLM_INPUT_EUR_PER_M_TOKEN must be a positive number with non-zero "
                "per-token cost for a live provider"
            )
        if not is_valid_metered_rate(env.get("LLM_OUTPUT_EUR_PER_M_TOKEN")):
            errors.append(
                "LLM_OUTPUT_EUR_PER_M_TOKEN must be a positive number with non-zero "
                "per-token cost for a live provider"
            )

    stripe_values = (env.get("STRIPE_SECRET_KEY"), env.get("STRIPE_WEBHOOK_SECRET"))
    if any(stripe_values):
        stripe_key = env.get("STRIPE_SECRET_KEY")
        if (
            is_placeholder_configuration_value(stripe_key)
            or stripe_secret_key_mode(stripe_key) is not True
        ):
            errors.append(
                "STRIPE_SECRET_KEY must be a live Stripe server key when Stripe is enabled"
            )
        if not is_valid_stripe_webhook_secret(env.get("STRIPE_WEBHOOK_SECRET")):
            errors.append(
                "STRIPE_WEBHOOK_SECRET must be a non-placeholder Stripe signing "
                "secret when Stripe is enabled"
            )
        if not is_valid_public_https_origin(env.get("PUBLIC_BASE_URL")):
            errors.append(
                "PUBLIC_BASE_URL must be a canonical HTTPS origin when Stripe is enabled"
            )

    return errors
