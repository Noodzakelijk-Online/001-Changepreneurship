"""
Tests for LLMClient's explicit provider/model pinning (Sprint 4).

Regression guard for a real bug: LLMConsensus used to build N "distinct
provider" clients by mutating process-wide os.environ["LLM_PROVIDER"], which
silently did nothing whenever LLM_PROVIDER_CHAIN was also set (this repo's
default) — LLMClient always preferred the chain over the single-provider env
var, so every "distinct" client actually ran the same shared fallback chain.
It also leaked the last config into every other request on the same worker.
The fix: an explicit `provider=` constructor argument pins the instance and
bypasses LLM_PROVIDER_CHAIN entirely, with no env mutation involved.
"""
from src.services.llm_client import LLMClient


def test_explicit_provider_bypasses_chain_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER_CHAIN", "groq,gemini,mistral")
    monkeypatch.setenv("LLM_PROVIDER", "groq")

    client = LLMClient(provider="mistral")

    assert client.provider == "mistral"
    assert client.provider_chain == ["mistral"]


def test_no_explicit_provider_still_uses_chain_env(monkeypatch):
    """Preserve pre-existing fallback-chain behavior for callers with no override."""
    monkeypatch.setenv("LLM_PROVIDER_CHAIN", "groq,gemini,mistral")

    client = LLMClient()

    assert client.provider_chain == ["groq", "gemini", "mistral"]


def test_no_explicit_provider_and_no_chain_env_falls_back_to_single_provider(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER_CHAIN", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "gemini")

    client = LLMClient()

    assert client.provider_chain == ["gemini"]


def test_explicit_provider_and_model_are_used_verbatim(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "should-be-overridden")

    client = LLMClient(provider="groq", model="llama-3.1-8b-instant")

    assert client.provider == "groq"
    assert client.model == "llama-3.1-8b-instant"


def test_two_pinned_clients_do_not_leak_into_each_other(monkeypatch):
    """The original bug: constructing client B could silently change client A's
    behavior via shared os.environ mutation. Pinned instances must be independent."""
    monkeypatch.setenv("LLM_PROVIDER_CHAIN", "groq,gemini,mistral")

    client_a = LLMClient(provider="groq")
    client_b = LLMClient(provider="mistral")

    assert client_a.provider_chain == ["groq"]
    assert client_b.provider_chain == ["mistral"]  # unaffected by client_a's construction
