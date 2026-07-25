from src.services.llm_client import LLMClient
from src.services.phase1_narrative_service import Phase1NarrativeService
from src.services.phase_summary_service import PhaseSummaryService


def test_generic_llm_client_blocks_unmetered_live_provider(monkeypatch):
    client = LLMClient(provider='groq')
    monkeypatch.setattr(
        client,
        '_try_provider',
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('provider must not be called')),
    )

    assert client.generate('founder data') == ''


def test_mock_llm_client_requires_explicit_non_production_test_helpers(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'true')
    client = LLMClient(provider='mock')
    monkeypatch.setattr(
        client,
        '_try_provider',
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('mock provider must not be called')),
    )

    assert client.generate('founder data') == ''
    assert client.get_provider_status()['providers'] == {'mock': False}


def test_mock_llm_client_treats_mixed_case_production_as_production(monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'Production')
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'true')
    client = LLMClient(provider='mock')

    assert client._mock_provider_allowed() is False
    assert client.get_provider_status()['providers'] == {'mock': False}


def test_phase_summary_is_local_even_when_a_provider_key_exists(monkeypatch):
    service = PhaseSummaryService()
    service.groq_key = 'configured'
    monkeypatch.setattr(
        service,
        '_call_groq',
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError('provider must not be called')),
    )

    result = service.generate_summary('self_discovery', 'Self Discovery', [object()], user_id=1)

    assert result['governance_label'] == 'RULE_BASED'
    assert result['phase_id'] == 'self_discovery'


def test_phase1_provider_helper_is_disabled():
    assert Phase1NarrativeService()._call_groq('founder data', None) is None
