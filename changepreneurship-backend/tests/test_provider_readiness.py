import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import src.services.insights_report_service as insights_report_module
from src.services.insights_report_service import InsightsPrompt, InsightsReportService
from src.utils.provider_readiness import provider_readiness


def test_provider_readiness_reports_missing_prerequisites_without_values():
    result = provider_readiness({"LLM_PROVIDER": "groq", "GROQ_API_KEY": "private-provider-key"})

    assert result["network_call_performed"] is False
    assert result["provider_configured"] is True
    assert result["required_variables_present"] == ["GROQ_API_KEY"]
    assert result["required_variables_missing"] == []
    assert result["model_configured"] is True
    assert result["pricing_configured"] is False
    assert result["provider_feature_enabled"] is True
    assert result["account_verification_required"] is True
    assert "private-provider-key" not in json.dumps(result)
    assert "LLM_INPUT_EUR_PER_M_TOKEN" in result["manual_next_action"]


def test_provider_readiness_fails_closed_for_stopped_or_non_metered_provider():
    stopped = provider_readiness({
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": "configured",
        "LLM_INPUT_EUR_PER_M_TOKEN": "1",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2",
        "OPERATOR_SAFETY_STOP": "ai_provider",
    })
    alternate = provider_readiness({
        "LLM_PROVIDER": "openai",
        "OPENAI_API_KEY": "configured",
        "LLM_INPUT_EUR_PER_M_TOKEN": "1",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2",
    })

    assert stopped["provider_feature_enabled"] is False
    assert "remove ai_provider" in stopped["manual_next_action"]
    assert alternate["provider_configured"] is False
    assert alternate["provider_feature_enabled"] is False
    assert "current metered insights path" in alternate["manual_next_action"]


def test_provider_readiness_requires_the_metered_provider_credential():
    result = provider_readiness({
        "LLM_PROVIDER": "groq",
        "OPENAI_API_KEY": "unrelated-provider-key",
        "LLM_INPUT_EUR_PER_M_TOKEN": "1",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2",
    })

    assert result["provider_configured"] is False
    assert result["required_variables_present"] == []
    assert result["required_variables_missing"] == ["GROQ_API_KEY"]
    assert "unrelated-provider-key" not in json.dumps(result)


@pytest.mark.parametrize(
    ("input_rate", "output_rate"),
    (
        ("0", "2"),
        ("1", "0"),
        ("-0", "0.0"),
        ("5e-324", "2"),
        ("1", "5e-324"),
    ),
)
def test_provider_readiness_rejects_zero_pricing(input_rate, output_rate):
    result = provider_readiness({
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": "configured-provider-key",
        "LLM_INPUT_EUR_PER_M_TOKEN": input_rate,
        "LLM_OUTPUT_EUR_PER_M_TOKEN": output_rate,
    })

    assert result["provider_configured"] is True
    assert result["pricing_configured"] is False
    assert "LLM_INPUT_EUR_PER_M_TOKEN" in result["manual_next_action"]
    assert "LLM_OUTPUT_EUR_PER_M_TOKEN" in result["manual_next_action"]


def test_provider_readiness_cli_never_prints_secret():
    backend_root = Path(__file__).resolve().parents[1]
    env = {
        **os.environ,
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": "do-not-print-this-provider-key",
        "LLM_INPUT_EUR_PER_M_TOKEN": "1.25",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2.50",
        "OPERATOR_SAFETY_STOP": "",
    }
    completed = subprocess.run(
        [sys.executable, "provider_readiness.py"],
        cwd=backend_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "do-not-print-this-provider-key" not in completed.stdout
    assert json.loads(completed.stdout)["account_verification_required"] is True


def test_provider_readiness_rejects_placeholder_credentials_and_cli_exits_nonzero():
    placeholder = "CHANGE_ME-do-not-print-this-provider-placeholder"
    result = provider_readiness({
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": placeholder,
        "LLM_INPUT_EUR_PER_M_TOKEN": "1.25",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2.50",
    })

    assert result["provider_configured"] is False
    assert result["required_variables_present"] == []
    assert result["required_variables_missing"] == ["GROQ_API_KEY"]
    assert result["required_variables_invalid"] == ["GROQ_API_KEY"]
    assert placeholder not in json.dumps(result)
    assert "placeholder provider configuration" in result["manual_next_action"]

    backend_root = Path(__file__).resolve().parents[1]
    env = {
        **os.environ,
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": placeholder,
        "LLM_INPUT_EUR_PER_M_TOKEN": "1.25",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2.50",
        "OPERATOR_SAFETY_STOP": "",
    }
    completed = subprocess.run(
        [sys.executable, "provider_readiness.py"],
        cwd=backend_root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 2
    assert placeholder not in completed.stdout
    assert json.loads(completed.stdout)["provider_configured"] is False


def test_provider_readiness_rejects_placeholder_model_identifier():
    result = provider_readiness({
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": "configured-provider-key",
        "LLM_MODEL": "CHANGE_ME-model",
        "LLM_INPUT_EUR_PER_M_TOKEN": "1.25",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2.50",
    })

    assert result["provider_configured"] is True
    assert result["model_configured"] is False
    assert "non-placeholder model identifier" in result["manual_next_action"]


@pytest.mark.parametrize(
    "model",
    ("", "   ", " padded-model", "padded-model ", "CHANGE_ME-model"),
)
def test_provider_readiness_preserves_and_rejects_invalid_explicit_model(model):
    result = provider_readiness({
        "LLM_PROVIDER": "groq",
        "GROQ_API_KEY": "configured-provider-key",
        "LLM_MODEL": model,
        "LLM_INPUT_EUR_PER_M_TOKEN": "1.25",
        "LLM_OUTPUT_EUR_PER_M_TOKEN": "2.50",
    })

    assert result["model"] == model
    assert result["model_configured"] is False
    assert "non-placeholder model identifier" in result["manual_next_action"]


@pytest.mark.parametrize(
    ("provider", "model"),
    (
        ("openai", InsightsReportService.DEFAULT_MODEL),
        ("groq", ""),
        ("groq", "   "),
        ("groq", " padded-model"),
        ("groq", "padded-model "),
        ("groq", "CHANGE_ME-model"),
    ),
)
def test_insights_runtime_never_contacts_groq_with_unsupported_configuration(
    monkeypatch,
    provider,
    model,
):
    provider_calls = []

    class UnexpectedGroq:
        def __init__(self, **_kwargs):
            provider_calls.append("client-created")

    monkeypatch.setenv("LLM_PROVIDER", provider)
    monkeypatch.setenv("LLM_MODEL", model)
    monkeypatch.setenv("GROQ_API_KEY", "configured-provider-key")
    monkeypatch.setattr(insights_report_module, "Groq", UnexpectedGroq)

    report = InsightsReportService()._call_groq(
        InsightsPrompt("system", "user")
    )

    assert report == {"_fallback": True}
    assert provider_calls == []
