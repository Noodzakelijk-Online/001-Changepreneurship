import pytest

from src.services import token_pricing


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


@pytest.mark.parametrize("invalid_rate", ["nan", "inf", "-1"])
def test_token_pricing_rejects_nonfinite_or_negative_rates(
    monkeypatch, invalid_rate,
):
    monkeypatch.setenv("LLM_INPUT_EUR_PER_M_TOKEN", invalid_rate)
    monkeypatch.setenv("LLM_OUTPUT_EUR_PER_M_TOKEN", "1")

    with pytest.raises(ValueError, match="finite non-negative"):
        token_pricing.configured()
