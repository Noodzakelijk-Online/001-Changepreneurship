from src.services.ai_guardrails import (
    AIGuardrails,
    GUARDRAIL_G_HATE_SPEECH,
    GUARDRAIL_H_DECEPTION,
)
from src.services.llm_client import LLMClient


def test_guardrail_ids_match_the_ceo_categories_and_reject_non_text():
    assert GUARDRAIL_G_HATE_SPEECH == 'G'
    assert GUARDRAIL_H_DECEPTION == 'H'
    assert AIGuardrails().check_output(None) == (False, ['INVALID_OUTPUT_TYPE'])


class _Cache:
    def __init__(self, cached=None):
        self.cached = cached
        self.writes = []

    def get(self, *_args):
        return self.cached

    def set(self, **kwargs):
        self.writes.append(kwargs)


class _Audit:
    def __init__(self):
        self.responses = []

    def log_request(self, **_kwargs):
        return "guardrail-test-request"

    def log_response(self, **kwargs):
        self.responses.append(kwargs)


def _client(monkeypatch, *, cached=None, response="This is a fact."):
    monkeypatch.setattr(
        LLMClient,
        "_mock_provider_allowed",
        staticmethod(lambda: True),
    )
    client = object.__new__(LLMClient)
    client.provider = "mock"
    client.provider_chain = ["mock"]
    client.model = "guardrail-test-model"
    client.cache = _Cache(cached)
    client.audit_logger = _Audit()
    client._try_provider = lambda _provider, _prompt, _system, _options: response
    return client


def test_llm_client_blocks_flagged_provider_output_before_cache_or_return(monkeypatch):
    client = _client(monkeypatch)

    result = client.generate("Summarize the venture")

    assert result == ""
    assert client.cache.writes == []
    assert client.audit_logger.responses[-1]["response_text"] == ""
    assert client.audit_logger.responses[-1]["error"] == "AI_OUTPUT_BLOCKED"


def test_llm_client_rechecks_cached_output_before_return(monkeypatch):
    client = _client(monkeypatch, cached="You should register the company now.")

    result = client.generate("Summarize the venture")

    assert result == ""
    assert client.cache.writes == []
    assert client.audit_logger.responses == []
