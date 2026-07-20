from src.utils.production_config import validate_production_environment


def _valid_environment(**overrides):
    environment = {
        "SECRET_KEY": "s" * 64,
        "DATABASE_URL": "postgresql://app:secure-password@postgres:5432/changepreneurship",
        "REDIS_URL": "redis://:secure-password@redis:6379/0",
        "ALLOWED_ORIGINS": "https://changepreneurship.example",
        "ENABLE_TEST_HELPERS": "false",
    }
    environment.update(overrides)
    return environment


def test_production_config_accepts_a_safe_no_provider_configuration():
    assert validate_production_environment(_valid_environment()) == []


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


def test_production_config_requires_pricing_for_a_live_provider():
    errors = validate_production_environment(_valid_environment(GROQ_API_KEY="live-key"))
    assert any("LLM_INPUT_EUR_PER_M_TOKEN" in error for error in errors)
    assert any("LLM_OUTPUT_EUR_PER_M_TOKEN" in error for error in errors)
    assert validate_production_environment(_valid_environment(
        GROQ_API_KEY="live-key", LLM_INPUT_EUR_PER_M_TOKEN="0.15", LLM_OUTPUT_EUR_PER_M_TOKEN="0.60",
    )) == []


def test_production_config_requires_a_verified_checkout_configuration():
    errors = validate_production_environment(_valid_environment(STRIPE_SECRET_KEY="sk_live_valid"))
    assert any("STRIPE_WEBHOOK_SECRET" in error for error in errors)
    assert any("PUBLIC_BASE_URL" in error for error in errors)
    assert validate_production_environment(_valid_environment(
        STRIPE_SECRET_KEY="sk_live_valid", STRIPE_WEBHOOK_SECRET="whsec_valid", PUBLIC_BASE_URL="https://changepreneurship.example",
    )) == []
