import base64
import os
import secrets
import subprocess
import sys
from pathlib import Path

from src.utils.production_config import (
    is_production_environment,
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
        timeout=30,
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
