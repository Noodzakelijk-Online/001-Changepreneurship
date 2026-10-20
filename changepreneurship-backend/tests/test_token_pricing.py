import pytest
from fractions import Fraction

from src.services import token_pricing
from src.models.credits import billed_credits_for


@pytest.mark.parametrize(
    ('input_rate', 'output_rate', 'input_tokens', 'output_tokens', 'cost', 'credits'),
    [
        ('4.6', '1', 100_000, 0, '0.46', '11.5'),
        ('1', '8.2', 0, 100_000, '0.82', '20.5'),
        ('4.6', '8.2', 100_000, 100_000, '1.28', '32'),
        ('4.6', '1', 99_999, 0, '0.4599954', '11.499885'),
        ('4.6', '1', 100_001, 0, '0.4600046', '11.500115'),
    ],
)
def test_decimal_token_rates_produce_exact_fractional_credits(
    monkeypatch, input_rate, output_rate, input_tokens, output_tokens, cost, credits,
):
    # Neither binary rounding nor the old whole-credit rule may change costs.
    monkeypatch.setenv(token_pricing.INPUT_RATE_ENV, input_rate)
    monkeypatch.setenv(token_pricing.OUTPUT_RATE_ENV, output_rate)

    actual = token_pricing.cost_eur(input_tokens, output_tokens)

    assert actual == Fraction(cost)
    assert billed_credits_for(actual) == Fraction(credits)


def test_token_quote_uses_configured_input_and_output_rates(monkeypatch):
    monkeypatch.setenv("LLM_INPUT_EUR_PER_M_TOKEN", "2")
    monkeypatch.setenv("LLM_OUTPUT_EUR_PER_M_TOKEN", "6")

    quoted = token_pricing.quote("a" * 200, 100)
    assert token_pricing.configured() is True
    assert quoted["input_tokens"] == 200
    assert quoted["actual_cost_eur"] == pytest.approx((200 * 2 + 100 * 6) / 1_000_000)


def test_token_quote_hard_bounds_adversarial_unicode_and_chat_framing(
    monkeypatch,
):
    monkeypatch.setenv("LLM_INPUT_EUR_PER_M_TOKEN", "2")
    monkeypatch.setenv("LLM_OUTPUT_EUR_PER_M_TOKEN", "6")
    unit = "🧑🏽‍🚀e\u0301"
    text = unit * (110_000 // len(unit.encode("utf-8")))
    framing_tokens = 256

    quoted = token_pricing.quote(
        text,
        8192,
        framing_tokens=framing_tokens,
    )

    assert quoted["input_tokens"] == len(text.encode("utf-8")) + framing_tokens
    assert quoted["input_tokens"] > len(text)
    assert quoted["output_tokens"] == 8192
    assert quoted["actual_cost_eur"] == pytest.approx(
        (
            quoted["input_tokens"] * 2
            + quoted["output_tokens"] * 6
        )
        / 1_000_000
    )


def test_live_token_cost_refuses_missing_price_configuration(monkeypatch):
    monkeypatch.delenv("LLM_INPUT_EUR_PER_M_TOKEN", raising=False)
    monkeypatch.delenv("LLM_OUTPUT_EUR_PER_M_TOKEN", raising=False)
    assert token_pricing.configured() is False
    with pytest.raises(RuntimeError):
        token_pricing.cost_eur(10, 10)


@pytest.mark.parametrize(
    "invalid_rate",
    (
        "0",
        "-0",
        "0.0",
        "nan",
        "inf",
        "-inf",
        "-1",
        "5e-324",
        "not-a-number",
    ),
)
@pytest.mark.parametrize(
    "rate_name",
    (token_pricing.INPUT_RATE_ENV, token_pricing.OUTPUT_RATE_ENV),
)
def test_runtime_pricing_rejects_non_billable_rates_before_quote(
    monkeypatch,
    invalid_rate,
    rate_name,
):
    monkeypatch.setenv(token_pricing.INPUT_RATE_ENV, "1")
    monkeypatch.setenv(token_pricing.OUTPUT_RATE_ENV, "1")
    monkeypatch.setenv(rate_name, invalid_rate)

    assert token_pricing.configured() is False
    with pytest.raises(
        ValueError,
        match="finite positive number with non-zero per-token cost",
    ):
        token_pricing.quote("provider-bound prompt", 1)


def test_insights_route_uses_fail_closed_runtime_pricing_gate(monkeypatch):
    from src.routes import ai_routes

    monkeypatch.setenv(token_pricing.INPUT_RATE_ENV, "0")
    monkeypatch.setenv(token_pricing.OUTPUT_RATE_ENV, "0")

    assert ai_routes.token_pricing_configured() is False
    with pytest.raises(
        ValueError,
        match="finite positive number with non-zero per-token cost",
    ):
        ai_routes.quote("provider-bound prompt", 1)
