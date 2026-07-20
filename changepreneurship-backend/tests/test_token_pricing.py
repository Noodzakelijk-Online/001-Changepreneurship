import pytest

from src.services import token_pricing


def test_token_quote_uses_configured_input_and_output_rates(monkeypatch):
    monkeypatch.setenv("LLM_INPUT_EUR_PER_M_TOKEN", "2")
    monkeypatch.setenv("LLM_OUTPUT_EUR_PER_M_TOKEN", "6")

    quoted = token_pricing.quote("a" * 200, 100)
    assert token_pricing.configured() is True
    assert quoted["input_tokens"] == 100
    assert quoted["actual_cost_eur"] == pytest.approx((100 * 2 + 100 * 6) / 1_000_000)


def test_live_token_cost_refuses_missing_price_configuration(monkeypatch):
    monkeypatch.delenv("LLM_INPUT_EUR_PER_M_TOKEN", raising=False)
    monkeypatch.delenv("LLM_OUTPUT_EUR_PER_M_TOKEN", raising=False)
    assert token_pricing.configured() is False
    with pytest.raises(RuntimeError):
        token_pricing.cost_eur(10, 10)
