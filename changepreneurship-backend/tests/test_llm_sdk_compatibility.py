"""Real SDKs, offline transports: dormant helpers must not enable paid use.

Constructors are wrapped only to inject a MockTransport. Request serialization,
response parsing, exceptions, retries and client lifecycle run in the real SDK.
"""
import json
from importlib.metadata import version

import anthropic
import groq
import httpx
import httpx2
import openai
import pytest

from src.services.llm_client import LLMClient


PROVIDERS = ("openai", "azure-openai", "anthropic")


@pytest.fixture(autouse=True)
def isolated_provider_configuration(monkeypatch):
    # Synthetic keys, disabled audit/cache and no inherited SDK config/profile.
    for name in (
        "LLM_API_KEY", "LLM_TEMPERATURE", "LLM_PROVIDER_CHAIN",
        "OPENAI_API_VERSION", "OPENAI_BASE_URL", "OPENAI_LOG",
        "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE",
        "ANTHROPIC_CUSTOM_HEADERS", "ANTHROPIC_LOG",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("LLM_CACHE_ENABLED", "false")
    monkeypatch.setenv("LLM_AUDIT_LOGGING", "false")
    monkeypatch.setenv("LLM_TIMEOUT_SECONDS", "17")
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai-test-key")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-anthropic-test-key")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "synthetic-azure-test-key")
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://azure.example.test")
    monkeypatch.setenv("AZURE_OPENAI_API_VERSION", "2024-10-21")


def completion_payload(provider):
    if provider == "anthropic":
        return {
            "id": "msg_synthetic", "type": "message", "role": "assistant",
            "model": "synthetic-model", "stop_reason": "end_turn",
            "stop_sequence": None, "usage": {"input_tokens": 2, "output_tokens": 3},
            "content": [
                {"type": "thinking", "thinking": "private reasoning", "signature": "synthetic"},
                {"type": "text", "text": "  first"},
                {"type": "tool_use", "id": "tool_synthetic", "name": "private_tool", "input": {}},
                {"type": "text", "text": "second  "},
            ],
        }
    return {
        "id": "chat_synthetic", "object": "chat.completion", "created": 1,
        "model": "synthetic-model",
        "choices": [{"index": 0, "finish_reason": "stop", "message": {
            "role": "assistant", "content": "  useful answer  ",
        }}],
        "usage": {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5},
    }


def install_offline_sdk(monkeypatch, provider, handler):
    class RecordingTransport(httpx2.MockTransport):
        closed = 0

        def close(self):
            self.closed += 1
            super().close()

    transport = RecordingTransport(handler)
    module = anthropic if provider == "anthropic" else openai
    name = {
        "openai": "OpenAI", "azure-openai": "AzureOpenAI", "anthropic": "Anthropic",
    }[provider]
    constructor = getattr(module, name)
    state = {"kwargs": [], "clients": [], "http_clients": [], "transport": transport}

    def offline_constructor(**kwargs):
        state["kwargs"].append(kwargs.copy())
        http_client = module.DefaultHttpxClient(transport=transport, trust_env=False)
        state["http_clients"].append(http_client)
        client = constructor(**kwargs, http_client=http_client)
        state["clients"].append(client)
        return client

    monkeypatch.setattr(module, name, offline_constructor)
    return state


def invoke(client, provider, *, system="System instruction", options=None):
    method = {
        "openai": client._generate_openai,
        "azure-openai": client._generate_azure_openai,
        "anthropic": client._generate_anthropic,
    }[provider]
    return method("Synthetic founder prompt", system, options)


def assert_closed(state):
    assert len(state["clients"]) == 1
    assert state["clients"][0].is_closed()
    assert state["http_clients"][0].is_closed
    assert state["transport"].closed == 1


def test_real_sdk_versions_and_http_families_are_distinct():
    assert version("openai") == "3.35.1"
    assert version("anthropic") == "1.15.0"
    assert version("groq") == "1.7.0"
    assert httpx.Client is not httpx2.Client
    assert httpx.Request is not httpx2.Request
    assert httpx.ReadTimeout is not httpx2.ReadTimeout


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("system", [None, "System instruction"])
def test_real_sdk_request_timeout_serialization_and_close(monkeypatch, provider, system):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx2.Response(200, json=completion_payload(provider))

    state = install_offline_sdk(monkeypatch, provider, handler)
    client = LLMClient(provider=provider, model="synthetic-model")
    result = invoke(client, provider, system=system, options={"max_tokens": 123})
    assert result == ("first\nsecond" if provider == "anthropic" else "useful answer")
    assert len(requests) == 1
    request = requests[0]
    assert isinstance(request, httpx2.Request)
    assert not isinstance(request, httpx.Request)
    payload = json.loads(request.content)
    assert payload["model"] == "synthetic-model"
    assert payload["max_tokens"] == 123
    assert payload["messages"][-1] == {"role": "user", "content": "Synthetic founder prompt"}
    assert state["kwargs"][0]["timeout"] == 17.0
    assert state["kwargs"][0]["max_retries"] == 0
    assert request.extensions["timeout"] == {name: 17.0 for name in ("connect", "read", "write", "pool")}
    if provider == "anthropic":
        assert "temperature" not in payload
        assert "top_p" not in payload and "top_k" not in payload
        assert payload["system"] == (system or "")
        assert state["kwargs"][0]["open_telemetry"] is False
    else:
        assert payload["temperature"] == 0.2
        assert payload["messages"][:-1] == ([{"role": "system", "content": system}] if system else [])
    if provider == "azure-openai":
        assert state["kwargs"][0]["api_version"] == "2024-10-21"
        assert request.url.params["api-version"] == "2024-10-21"
        assert "/deployments/synthetic-model/chat/completions" in request.url.path
    assert_closed(state)


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("failure", [429, 500, "timeout", "malformed"])
def test_real_sdk_failure_is_one_attempt_and_closes(monkeypatch, provider, failure):
    requests = []

    def handler(request):
        requests.append(request)
        if failure == "timeout":
            raise httpx2.ReadTimeout("synthetic offline timeout", request=request)
        if failure == "malformed":
            return httpx2.Response(
                200, content=b"{malformed", headers={"Content-Type": "application/json"},
            )
        return httpx2.Response(failure, json={"error": {"message": "synthetic rejection", "type": "api_error"}})

    state = install_offline_sdk(monkeypatch, provider, handler)
    sdk = anthropic if provider == "anthropic" else openai
    expected = (
        sdk.APITimeoutError if failure == "timeout" else
        ValueError if failure == "malformed" else
        sdk.RateLimitError if failure == 429 else sdk.InternalServerError
    )
    with pytest.raises(expected) as error:
        invoke(LLMClient(provider=provider, model="synthetic-model"), provider)
    assert len(requests) == 1
    if failure == "timeout":
        assert isinstance(error.value.__cause__, httpx2.ReadTimeout)
        assert not isinstance(error.value.__cause__, httpx.ReadTimeout)
    elif failure in (429, 500):
        assert isinstance(error.value.response, httpx2.Response)
        assert not isinstance(error.value.response, httpx.Response)
    assert_closed(state)


@pytest.mark.parametrize("provider", PROVIDERS)
@pytest.mark.parametrize("timeout", [0, -1, True, None, float("inf")])
def test_unbounded_or_invalid_sdk_timeout_fails_before_client(monkeypatch, provider, timeout):
    state = install_offline_sdk(monkeypatch, provider, lambda _request: pytest.fail("no dispatch"))
    client = LLMClient(provider=provider, model="synthetic-model")
    client.timeout = timeout
    with pytest.raises(RuntimeError, match="positive integer"):
        invoke(client, provider)
    assert state["clients"] == []


@pytest.mark.parametrize("setting", ["temperature", "top_p", "top_k"])
def test_anthropic_explicit_sampling_is_not_silently_ignored(monkeypatch, setting):
    state = install_offline_sdk(monkeypatch, "anthropic", lambda _request: pytest.fail("no dispatch"))
    client = LLMClient(provider="anthropic", model="synthetic-model")
    with pytest.raises(RuntimeError, match="does not support sampling"):
        invoke(client, "anthropic", options={setting: 0.2})
    assert state["clients"] == []


def test_anthropic_explicit_shared_temperature_is_rejected_before_dispatch(monkeypatch):
    monkeypatch.setenv("LLM_TEMPERATURE", "0.2")
    state = install_offline_sdk(monkeypatch, "anthropic", lambda _request: pytest.fail("no dispatch"))
    with pytest.raises(RuntimeError, match="LLM_TEMPERATURE"):
        invoke(LLMClient(provider="anthropic", model="synthetic-model"), "anthropic")
    assert state["clients"] == []


def test_anthropic_disables_environment_enabled_sdk_telemetry(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_OPEN_TELEMETRY", "true")
    monkeypatch.setenv("ANTHROPIC_OPEN_TELEMETRY_TRACES_CONTENT_MODE", "content")
    monkeypatch.setenv("ANTHROPIC_OPEN_TELEMETRY_PROPAGATION", "true")
    requests = []

    def handler(request):
        requests.append(request)
        return httpx2.Response(200, json=completion_payload("anthropic"))

    state = install_offline_sdk(monkeypatch, "anthropic", handler)
    invoke(LLMClient(provider="anthropic", model="synthetic-model"), "anthropic")
    assert state["kwargs"][0]["open_telemetry"] is False
    assert len(requests) == 1
    assert "traceparent" not in requests[0].headers
    assert "tracestate" not in requests[0].headers
    assert_closed(state)


@pytest.mark.parametrize("api_version", [None, "", "   "])
def test_azure_requires_explicit_api_version_for_status_and_call(monkeypatch, api_version):
    monkeypatch.delenv("OPENAI_API_VERSION", raising=False)
    if api_version is None:
        monkeypatch.delenv("AZURE_OPENAI_API_VERSION", raising=False)
    else:
        monkeypatch.setenv("AZURE_OPENAI_API_VERSION", api_version)
    state = install_offline_sdk(monkeypatch, "azure-openai", lambda _request: pytest.fail("no dispatch"))
    client = LLMClient(provider="azure-openai", model="synthetic-model")
    assert client.get_provider_status() == {"providers": {"azure-openai": False}, "active_provider": None}
    with pytest.raises(RuntimeError, match="AZURE_OPENAI_API_VERSION"):
        invoke(client, "azure-openai")
    assert state["clients"] == []


def test_azure_accepts_sdk_standard_api_version_env(monkeypatch):
    monkeypatch.delenv("AZURE_OPENAI_API_VERSION", raising=False)
    monkeypatch.setenv("OPENAI_API_VERSION", "2024-10-21")
    client = LLMClient(provider="azure-openai", model="synthetic-model")
    assert client.azure_api_version == "2024-10-21"
    assert client.get_provider_status()["providers"] == {"azure-openai": True}


@pytest.mark.parametrize("provider", (*PROVIDERS, "groq"))
def test_generate_still_blocks_unmetered_dispatch_before_sdk_cache_and_audit(monkeypatch, provider):
    client = LLMClient(provider=provider, model="synthetic-model")
    monkeypatch.setattr(client, "_try_provider", lambda *_args: pytest.fail("unmetered dispatch"))
    monkeypatch.setattr(client.cache, "get", lambda *_args: pytest.fail("unmetered cache read"))
    monkeypatch.setattr(client.audit_logger, "log_request", lambda **_kwargs: pytest.fail("prompt audit"))
    assert client.generate("Synthetic private founder prompt") == ""


def test_groq_httpx_transport_still_operates_after_both_httpx2_sdks(monkeypatch):
    for provider in ("openai", "anthropic"):
        state = install_offline_sdk(monkeypatch, provider, lambda _request, p=provider: httpx2.Response(200, json=completion_payload(p)))
        invoke(LLMClient(provider=provider, model="synthetic-model"), provider)
        assert_closed(state)
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=completion_payload("groq"))

    http_client = groq.DefaultHttpxClient(transport=httpx.MockTransport(handler), trust_env=False)
    with groq.Groq(api_key="synthetic-groq-test-key", http_client=http_client, max_retries=0, timeout=17.0) as client:
        response = client.chat.completions.create(model="synthetic-model", messages=[{"role": "user", "content": "Synthetic prompt"}])
    assert response.choices[0].message.content.strip() == "useful answer"
    assert len(requests) == 1
    assert isinstance(requests[0], httpx.Request)
    assert not isinstance(requests[0], httpx2.Request)
    assert http_client.is_closed
    assert httpx.Client is not httpx2.Client
