from src.services.llm_client import LLMClient


def _status(monkeypatch, provider: str, **configured):
    for name in (
        'LLM_PROVIDER_CHAIN', 'LLM_API_KEY', 'OPENAI_API_KEY', 'ANTHROPIC_API_KEY',
        'GROQ_API_KEY', 'GEMINI_API_KEY', 'MISTRAL_API_KEY',
        'AZURE_OPENAI_ENDPOINT', 'AZURE_OPENAI_API_KEY',
        'AZURE_OPENAI_API_VERSION', 'OPENAI_API_VERSION',
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('LLM_PROVIDER', provider)
    for name, value in configured.items():
        monkeypatch.setenv(name, value)
    return LLMClient().get_provider_status()


def test_provider_status_requires_the_provider_credential(monkeypatch):
    assert _status(monkeypatch, 'openai')['providers'] == {'openai': False}
    assert _status(monkeypatch, 'anthropic')['providers'] == {'anthropic': False}
    assert _status(monkeypatch, 'azure-openai')['providers'] == {'azure-openai': False}


def test_provider_status_is_redacted_and_accepts_supported_key_names(monkeypatch):
    openai = _status(monkeypatch, 'openai', OPENAI_API_KEY='dummy')
    anthropic = _status(monkeypatch, 'anthropic', ANTHROPIC_API_KEY='dummy')
    azure = _status(
        monkeypatch, 'azure-openai',
        AZURE_OPENAI_ENDPOINT='https://azure.example',
        AZURE_OPENAI_API_KEY='dummy',
        AZURE_OPENAI_API_VERSION='2024-10-21',
    )

    assert openai == {'providers': {'openai': True}, 'active_provider': 'openai'}
    assert anthropic == {'providers': {'anthropic': True}, 'active_provider': 'anthropic'}
    assert azure == {'providers': {'azure-openai': True}, 'active_provider': 'azure-openai'}
    assert 'secret' not in repr((openai, anthropic, azure))
