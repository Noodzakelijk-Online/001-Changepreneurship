import base64
import os
import secrets
import subprocess
import sys
from pathlib import Path

import pytest

from src.utils.production_config import (
    is_placeholder_configuration_value,
    is_production_environment,
    is_valid_stripe_webhook_secret,
    stripe_secret_key_mode,
    validate_production_environment,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
TEST_FERNET_KEY = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")


def _valid_environment(**overrides):
    environment = {
        "SECRET_KEY": "s" * 64,
        "ENCRYPTION_KEY": TEST_FERNET_KEY,
        "DATABASE_URL": "postgresql://app:secure-password@postgres:5432/changepreneurship",
        "REDIS_URL": "redis://:secure-password@redis:6379/0",
        "ALLOWED_ORIGINS": "https://changepreneurship.example",
        "ENABLE_TEST_HELPERS": "false",
        "UPLOAD_MALWARE_SCANNER": "clamav",
        "UPLOAD_MALWARE_SCANNER_HOST": "clamav",
        "UPLOAD_MALWARE_SCANNER_PORT": "3310",
        "UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS": "5",
    }
    environment.update(overrides)
    return environment


def test_production_config_accepts_a_safe_no_provider_configuration():
    assert validate_production_environment(_valid_environment()) == []


def test_production_environment_normalizes_case_and_whitespace():
    assert is_production_environment({'FLASK_ENV': ' Production '}) is True
    assert is_production_environment({'FLASK_ENV': 'development'}) is False


def test_placeholder_and_boolean_configuration_normalize_whitespace():
    assert is_placeholder_configuration_value("   ") is True
    errors = validate_production_environment(
        _valid_environment(ENABLE_TEST_HELPERS=" true ")
    )
    assert any("ENABLE_TEST_HELPERS" in error for error in errors)


def test_production_config_requires_a_valid_external_connection_encryption_key():
    missing_key_environment = _valid_environment()
    missing_key_environment.pop("ENCRYPTION_KEY")
    assert any(
        "ENCRYPTION_KEY" in error
        for error in validate_production_environment(missing_key_environment)
    )

    for encryption_key in (
        "",
        "CHANGE_ME",
        "not-a-fernet-key",
        base64.urlsafe_b64encode(b"x" * 31).decode(),
        base64.urlsafe_b64encode(b"x" * 33).decode(),
    ):
        errors = validate_production_environment(_valid_environment(ENCRYPTION_KEY=encryption_key))
        assert any("ENCRYPTION_KEY" in error for error in errors)

    assert validate_production_environment(
        _valid_environment(ENCRYPTION_KEY=TEST_FERNET_KEY)
    ) == []


def test_production_startup_rejects_an_invalid_encryption_key_without_disclosing_it():
    invalid_key = "invalid-key-value-that-must-not-be-logged"
    environment = os.environ.copy()
    environment.update(_valid_environment(
        FLASK_ENV="production",
        ENABLE_TEST_HELPERS="false",
        ENCRYPTION_KEY=invalid_key,
    ))

    result = subprocess.run(
        [sys.executable, "-c", "import src.main"],
        cwd=BACKEND_ROOT,
        env=environment,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        # The full application import can be slower under parallel suite load;
        # retain a bounded startup-hang guard without a flaky short deadline.
        timeout=60,
        check=False,
    )

    output = result.stderr + result.stdout
    assert result.returncode != 0
    assert "ENCRYPTION_KEY must be a valid non-placeholder Fernet key" in output
    assert invalid_key not in output


def test_production_config_rejects_placeholders_and_unsafe_origins():
    errors = validate_production_environment(_valid_environment(
        SECRET_KEY="CHANGE_ME_secret",
        DATABASE_URL="sqlite:///app.db",
        REDIS_URL="",
        ALLOWED_ORIGINS="https://*.example,https://changepreneurship.example/path",
        ENABLE_TEST_HELPERS="true",
    ))
    assert any("SECRET_KEY" in error for error in errors)
    assert any("DATABASE_URL" in error for error in errors)
    assert any("REDIS_URL" in error for error in errors)
    assert any("ALLOWED_ORIGINS" in error for error in errors)
    assert any("ENABLE_TEST_HELPERS" in error for error in errors)


def test_production_config_rejects_unsafe_rollout_flags():
    errors = validate_production_environment(_valid_environment(
        SANDBOX_EXECUTOR_ENABLED="yes",
        RATELIMIT_ENABLED="false",
    ))
    assert any("SANDBOX_EXECUTOR_ENABLED" in error for error in errors)
    assert any("RATELIMIT_ENABLED" in error for error in errors)


def test_production_config_requires_email_suppression_and_daily_caps():
    errors = validate_production_environment(_valid_environment(
        EMAIL_EXECUTOR_ENABLED="true",
    ))
    assert any("SMTP_SUPPRESSION_LIST_SHA256" in error for error in errors)
    assert any("SMTP_RECIPIENT_DAILY_LIMIT" in error for error in errors)
    assert any("SMTP_CONNECTION_DAILY_LIMIT" in error for error in errors)

    assert validate_production_environment(_valid_environment(
        EMAIL_EXECUTOR_ENABLED="true",
        SMTP_SUPPRESSION_LIST_SHA256="none",
        SMTP_RECIPIENT_DAILY_LIMIT="2",
        SMTP_CONNECTION_DAILY_LIMIT="100",
    )) == []


def test_production_config_rejects_unbounded_or_malformed_email_safety_values():
    errors = validate_production_environment(_valid_environment(
        EMAIL_EXECUTOR_ENABLED="true",
        SMTP_SUPPRESSION_LIST_SHA256="not-a-sha256",
        SMTP_RECIPIENT_DAILY_LIMIT="11",
        SMTP_CONNECTION_DAILY_LIMIT="501",
    ))
    assert any("SMTP_SUPPRESSION_LIST_SHA256" in error for error in errors)
    assert any("SMTP_RECIPIENT_DAILY_LIMIT" in error for error in errors)
    assert any("SMTP_CONNECTION_DAILY_LIMIT" in error for error in errors)


def test_production_config_requires_clamav_upload_scanning():
    errors = validate_production_environment(_valid_environment(
        UPLOAD_MALWARE_SCANNER="disabled",
        UPLOAD_MALWARE_SCANNER_HOST="",
        UPLOAD_MALWARE_SCANNER_PORT="0",
        UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS="nan",
    ))

    assert any("UPLOAD_MALWARE_SCANNER" in error for error in errors)
    assert any("UPLOAD_MALWARE_SCANNER_HOST" in error for error in errors)
    assert any("UPLOAD_MALWARE_SCANNER_PORT" in error for error in errors)


def test_production_config_requires_pricing_for_a_live_provider():
    errors = validate_production_environment(_valid_environment(GROQ_API_KEY="live-key"))
    assert any("LLM_INPUT_EUR_PER_M_TOKEN" in error for error in errors)
    assert any("LLM_OUTPUT_EUR_PER_M_TOKEN" in error for error in errors)
    assert validate_production_environment(_valid_environment(
        GROQ_API_KEY="live-key", LLM_INPUT_EUR_PER_M_TOKEN="0.15", LLM_OUTPUT_EUR_PER_M_TOKEN="0.60",
    )) == []

    for invalid_rate in ("nan", "inf", "-inf", "-0.01", "not-a-number"):
        errors = validate_production_environment(_valid_environment(
            GROQ_API_KEY="live-key",
            LLM_INPUT_EUR_PER_M_TOKEN=invalid_rate,
            LLM_OUTPUT_EUR_PER_M_TOKEN="0.60",
        ))
        assert any("LLM_INPUT_EUR_PER_M_TOKEN" in error for error in errors)


@pytest.mark.parametrize(
    ("input_rate", "output_rate", "invalid_variables"),
    (
        ("0", "0.60", ("LLM_INPUT_EUR_PER_M_TOKEN",)),
        ("0.15", "0", ("LLM_OUTPUT_EUR_PER_M_TOKEN",)),
        (
            "-0",
            "0.0",
            ("LLM_INPUT_EUR_PER_M_TOKEN", "LLM_OUTPUT_EUR_PER_M_TOKEN"),
        ),
        ("5e-324", "0.60", ("LLM_INPUT_EUR_PER_M_TOKEN",)),
        ("0.15", "5e-324", ("LLM_OUTPUT_EUR_PER_M_TOKEN",)),
    ),
)
def test_production_config_rejects_zero_live_provider_rates(
    input_rate,
    output_rate,
    invalid_variables,
):
    errors = validate_production_environment(_valid_environment(
        GROQ_API_KEY="live-key",
        LLM_INPUT_EUR_PER_M_TOKEN=input_rate,
        LLM_OUTPUT_EUR_PER_M_TOKEN=output_rate,
    ))

    for variable in invalid_variables:
        assert any(
            error == (
                f"{variable} must be a positive number with non-zero per-token "
                "cost for a live provider"
            )
            for error in errors
        )


def test_production_config_requires_the_metered_provider_credential():
    errors = validate_production_environment(_valid_environment(
        LLM_PROVIDER="groq",
        OPENAI_API_KEY="unrelated-provider-key",
        LLM_INPUT_EUR_PER_M_TOKEN="0.15",
        LLM_OUTPUT_EUR_PER_M_TOKEN="0.60",
    ))

    assert any("GROQ_API_KEY" in error for error in errors)
    assert "unrelated-provider-key" not in "\n".join(errors)


@pytest.mark.parametrize(
    "provider",
    ("openai", "anthropic", "gemini", "mistral", "azure-openai", "ollama", ""),
)
def test_production_config_rejects_provider_runtime_mismatch(provider):
    errors = validate_production_environment(_valid_environment(
        LLM_PROVIDER=provider,
    ))

    assert any("LLM_PROVIDER" in error for error in errors)
    if provider:
        assert provider not in "\n".join(errors)


@pytest.mark.parametrize(
    "model",
    ("", "   ", " padded-model", "padded-model ", "CHANGE_ME-model"),
)
def test_production_config_rejects_invalid_explicit_model_without_disclosure(model):
    errors = validate_production_environment(_valid_environment(
        LLM_MODEL=model,
    ))

    assert any("LLM_MODEL" in error for error in errors)
    if model.strip():
        assert model not in "\n".join(errors)


def test_production_config_rejects_placeholder_provider_values_without_leaking_them():
    for variable in (
        "GROQ_API_KEY",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "MISTRAL_API_KEY",
        "LLM_API_KEY",
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_ENDPOINT",
        "LLM_MODEL",
    ):
        placeholder = f"CHANGE_ME-{variable}-must-not-be-logged"
        overrides = {
            variable: placeholder,
            "LLM_INPUT_EUR_PER_M_TOKEN": "0.15",
            "LLM_OUTPUT_EUR_PER_M_TOKEN": "0.60",
        }
        if variable == "AZURE_OPENAI_ENDPOINT":
            overrides["AZURE_OPENAI_API_KEY"] = "configured-key"
        elif variable == "LLM_MODEL":
            overrides["GROQ_API_KEY"] = "configured-key"

        errors = validate_production_environment(
            _valid_environment(**overrides)
        )

        assert any(variable in error for error in errors)
        assert placeholder not in "\n".join(errors)


def test_production_startup_rejects_placeholder_provider_key_without_disclosure():
    placeholder = "CHANGE_ME-provider-secret-that-must-not-be-logged"
    environment = os.environ.copy()
    environment.update(_valid_environment(
        FLASK_ENV="production",
        GROQ_API_KEY=placeholder,
        LLM_INPUT_EUR_PER_M_TOKEN="0.15",
        LLM_OUTPUT_EUR_PER_M_TOKEN="0.60",
    ))

    result = subprocess.run(
        [sys.executable, "-c", "import src.main"],
        cwd=BACKEND_ROOT,
        env=environment,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )

    output = result.stderr + result.stdout
    assert result.returncode != 0
    assert "Provider configuration values must not be placeholders" in output
    assert placeholder not in output


def test_production_config_rejects_mock_provider_configuration():
    for overrides in (
        {'LLM_PROVIDER': 'mock'},
        {'LLM_PROVIDER_CHAIN': 'groq,mock'},
        {'LLM_API_KEY': 'mock-test-key'},
    ):
        errors = validate_production_environment(_valid_environment(**overrides))
        assert any('Mock LLM providers' in error for error in errors)


def test_production_config_requires_a_verified_checkout_configuration():
    errors = validate_production_environment(_valid_environment(STRIPE_SECRET_KEY="sk_live_valid"))
    assert any("STRIPE_WEBHOOK_SECRET" in error for error in errors)
    assert any("PUBLIC_BASE_URL" in error for error in errors)
    assert validate_production_environment(_valid_environment(
        STRIPE_SECRET_KEY="sk_live_valid", STRIPE_WEBHOOK_SECRET="whsec_valid", PUBLIC_BASE_URL="https://changepreneurship.example",
    )) == []


@pytest.mark.parametrize(
    "public_base_url",
    (
        "https://user@changepreneurship.example",
        "https://user:password@changepreneurship.example",
        "https://changepreneurship.example?next=https://evil.example",
        "https://changepreneurship.example#fragment",
        "https://changepreneurship.example/billing",
        "https://changepreneurship.example/",
        "https://changepreneurship.example:not-a-port",
        "https://changepreneurship.example:0",
        "https://changepreneurship.example:65536",
        "https://changepreneurship.example:",
        r"https://changepreneurship.example\@evil.example",
        r"https://changepreneurship.example\evil.example",
        "https://0x7f000001",
        "https://0x0a000001",
        "https://0xa9fea9fe",
        "https://0x7f.0.0.1",
        "https://2130706433",
        "https://0177.0.0.1",
        "https://127.1",
        "https://example.123",
        "https://example.0x7f",
        "https://example.0177",
        "https://foo.1",
        "https://foo.0x0",
        "https://0x1.0.0.0.1",
        "https://10.0.0.0x",
        "https://127.0.0.0x",
        "https://169.254.169.0x",
        "https://127.0.0.1",
        "https://10.0.0.1",
        "https://169.254.169.254",
        "https://0.0.0.0",
        "https://224.0.0.1",
        "https://8.8.8.8",
        "https://[::1]",
        "https://[ff02::1]",
        "https://[2606:4700:4700::1111]",
        "https://localhost",
        "https://intranet",
        "https://billing.internal",
        "https://billing.local",
        "https://xn--a.example",
        "https://xn--0.example.com",
        "https://xn--abc.example.com",
        "https://changepreneurship.xn--a",
        "https://changepreneurship.example:443",
    ),
)
def test_production_config_rejects_noncanonical_checkout_origin(public_base_url):
    errors = validate_production_environment(_valid_environment(
        STRIPE_SECRET_KEY="sk_live_valid",
        STRIPE_WEBHOOK_SECRET="whsec_valid",
        PUBLIC_BASE_URL=public_base_url,
    ))

    assert any(
        error == (
            "PUBLIC_BASE_URL must be a canonical HTTPS origin when Stripe is enabled"
        )
        for error in errors
    )


@pytest.mark.parametrize(
    "public_base_url",
    (
        "https://changepreneurship.com",
        "https://xn--p1ai.example",
        "https://changepreneurship.xn--p1ai",
        "https://example.xn--fa-hia",
        "https://example.xn--strae-oqa",
        "https://changepreneurship.example:8443",
    ),
)
def test_production_config_accepts_canonical_public_dns_checkout_origin(
    public_base_url,
):
    assert validate_production_environment(_valid_environment(
        STRIPE_SECRET_KEY="sk_live_valid",
        STRIPE_WEBHOOK_SECRET="whsec_valid",
        PUBLIC_BASE_URL=public_base_url,
    )) == []


@pytest.mark.parametrize(
    "webhook_secret",
    ("", "   ", "CHANGE_ME", "not-a-stripe-signing-secret", "whsec_"),
)
def test_production_config_rejects_blank_placeholder_or_malformed_webhook_secret(
    webhook_secret,
):
    errors = validate_production_environment(_valid_environment(
        STRIPE_SECRET_KEY="sk_live_valid",
        STRIPE_WEBHOOK_SECRET=webhook_secret,
        PUBLIC_BASE_URL="https://changepreneurship.example",
    ))

    assert any("STRIPE_WEBHOOK_SECRET" in error for error in errors)
    if webhook_secret.strip():
        assert webhook_secret not in "\n".join(errors)
    assert is_valid_stripe_webhook_secret(webhook_secret) is False


def test_production_config_accepts_only_live_stripe_server_keys_without_leaking_them():
    for unsafe_key in (
        "sk_test_private-do-not-log",
        "rk_test_private-do-not-log",
        "unrecognized-private-do-not-log",
    ):
        errors = validate_production_environment(_valid_environment(
            STRIPE_SECRET_KEY=unsafe_key,
            STRIPE_WEBHOOK_SECRET="whsec_valid",
            PUBLIC_BASE_URL="https://changepreneurship.example",
        ))
        assert any("live Stripe server key" in error for error in errors)
        assert unsafe_key not in "\n".join(errors)

    restricted_live_key = "rk_" + "live_" + "restricted"
    assert validate_production_environment(_valid_environment(
        STRIPE_SECRET_KEY=restricted_live_key,
        STRIPE_WEBHOOK_SECRET="whsec_valid",
        PUBLIC_BASE_URL="https://changepreneurship.example",
    )) == []
    assert stripe_secret_key_mode("sk_test_example") is False
    assert stripe_secret_key_mode("rk_live_example") is True
    assert stripe_secret_key_mode("not-a-server-key") is None


@pytest.mark.parametrize(
    ("field", "padded_value"),
    (
        ("STRIPE_SECRET_KEY", " sk_live_private-do-not-log"),
        ("STRIPE_SECRET_KEY", "sk_live_private-do-not-log "),
        ("STRIPE_WEBHOOK_SECRET", " whsec_private-do-not-log"),
        ("STRIPE_WEBHOOK_SECRET", "whsec_private-do-not-log "),
        ("PUBLIC_BASE_URL", " https://changepreneurship.example"),
        ("PUBLIC_BASE_URL", "https://changepreneurship.example "),
    ),
)
def test_production_config_rejects_padded_stripe_values_without_leaking_them(
    field,
    padded_value,
):
    environment = _valid_environment(
        STRIPE_SECRET_KEY="sk_live_valid",
        STRIPE_WEBHOOK_SECRET="whsec_valid",
        PUBLIC_BASE_URL="https://changepreneurship.example",
    )
    environment[field] = padded_value

    errors = validate_production_environment(environment)

    assert any(field in error for error in errors)
    assert padded_value not in "\n".join(errors)


def test_stripe_secret_helpers_reject_surrounding_whitespace():
    assert stripe_secret_key_mode(" sk_test_example") is None
    assert stripe_secret_key_mode("rk_live_example ") is None
    assert is_valid_stripe_webhook_secret(" whsec_valid") is False
    assert is_valid_stripe_webhook_secret("whsec_valid ") is False
