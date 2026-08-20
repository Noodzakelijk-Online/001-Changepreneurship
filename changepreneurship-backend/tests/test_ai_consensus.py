"""
Tests for AIConsensusService (Sprint 4 rewrite).

Locks in two things fixed during the LLMClient consolidation:
  1. It now reads the same env vars as the rest of the app (GEMINI_API_KEY,
     not the old GOOGLE_API_KEY) to decide which providers are available.
  2. When there's no data or no reachable provider, it returns an honest
     "insufficient data" result — never the old hardcoded fake insights
     ("Your business plan shows comprehensive market research...") that CEO
     §7.2 explicitly forbids (fabricating analysis that never happened).
"""
from src.services.ai_consensus import AIConsensusService
from src.services import ai_consensus as ai_consensus_module


def _clear_provider_keys(monkeypatch):
    for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "MISTRAL_API_KEY", "GOOGLE_API_KEY", "HUGGINGFACE_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def test_no_provider_keys_means_no_available_providers(monkeypatch):
    _clear_provider_keys(monkeypatch)

    service = AIConsensusService()

    assert service._available == []


def test_reads_gemini_api_key_not_google_api_key(monkeypatch):
    """The old implementation read GOOGLE_API_KEY — a naming mismatch with the
    rest of the app's LLM_CLIENT-based code, which uses GEMINI_API_KEY."""
    _clear_provider_keys(monkeypatch)
    monkeypatch.setenv("GOOGLE_API_KEY", "should-be-ignored-now")

    service = AIConsensusService()
    assert service._available == []  # GOOGLE_API_KEY alone must not enable gemini

    monkeypatch.setenv("GEMINI_API_KEY", "real-key")
    service = AIConsensusService()
    assert ("gemini", "Google Gemini") in service._available


def test_no_data_and_no_provider_returns_honest_insufficient_result(monkeypatch):
    _clear_provider_keys(monkeypatch)

    service = AIConsensusService()
    result = service.generate_consensus(user_responses={}, phase_data={}, user_id=0)

    assert result["success"] is True
    consensus = result["consensus"]
    assert consensus["confidence"] == "insufficient_data"
    assert consensus["key_insights"] == []
    assert consensus["models_consulted"] == 0
    # The exact fabricated strings from the old fallback must never appear.
    assert "comprehensive market research" not in str(consensus)


def test_configured_provider_with_real_responses_uses_mock_backend_and_returns_insights(monkeypatch):
    _clear_provider_keys(monkeypatch)
    monkeypatch.setenv("GROQ_API_KEY", "present")
    # LLM_API_KEY starting with "mock-" forces LLMClient onto the deterministic
    # mock backend regardless of the explicit provider= argument, so this test
    # never makes a real network call.
    monkeypatch.setenv("LLM_API_KEY", "mock-test")

    service = AIConsensusService()
    responses = {
        "self_discovery": [
            {"question_id": "q1", "response_value": "I want to build a tool that helps freelancers automate invoicing."}
        ]
    }

    result = service.generate_consensus(user_responses=responses, phase_data={}, user_id=0)

    assert result["success"] is True
    consensus = result["consensus"]
    assert consensus["models_consulted"] == 1
    assert consensus["confidence"] in ("medium", "high")
    assert len(consensus["key_insights"]) > 0
    assert result["llm_responses"][0]["model"] == "Groq Llama"


def test_local_consensus_fallback_is_truthfully_labelled(monkeypatch):
    _clear_provider_keys(monkeypatch)

    service = AIConsensusService()
    result = service.generate_consensus(user_responses={}, phase_data={}, user_id=0)

    assert result["governance"]["label"] == "RULE_BASED"


def test_whitespace_and_non_string_responses_do_not_claim_ai_provenance(
    monkeypatch,
):
    service = AIConsensusService()
    service._available = [
        ('groq', 'Groq Llama'),
        ('gemini', 'Google Gemini'),
    ]
    outcomes = iter(['   \n', {'invalid': 'response'}])
    monkeypatch.setattr(service, '_query', lambda *_args: next(outcomes))

    result = service.generate_consensus(
        user_responses={
            'self_discovery': [{
                'question_id': 'problem',
                'response_value': (
                    'Founders need a reliable way to reconcile invoices.'
                ),
            }],
        },
        phase_data={},
        user_id=0,
    )

    assert result['llm_responses'] == []
    assert result['consensus']['models_consulted'] == 0
    assert result['governance']['label'] == 'RULE_BASED'


def test_provider_exception_preserves_rule_based_fallback(monkeypatch):
    class FailedClient:
        def __init__(self, **_kwargs):
            pass

        def generate(self, **_kwargs):
            raise RuntimeError('provider unavailable')

    monkeypatch.setattr(ai_consensus_module, 'LLMClient', FailedClient)
    service = AIConsensusService()
    service._available = [('groq', 'Groq Llama')]

    result = service.generate_consensus(
        user_responses={
            'self_discovery': [{
                'question_id': 'problem',
                'response_value': (
                    'Founders need a reliable way to reconcile invoices.'
                ),
            }],
        },
        phase_data={},
        user_id=0,
    )

    assert result['llm_responses'] == []
    assert result['consensus']['models_consulted'] == 0
    assert result['governance']['label'] == 'RULE_BASED'
