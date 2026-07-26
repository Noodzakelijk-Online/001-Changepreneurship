from datetime import datetime, timedelta

from src.models.assessment import Assessment, User, UserSession, db
from src.routes import ai_routes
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


def test_phase_summary_route_does_not_require_external_ai_consent(app, client, monkeypatch):
    with app.app_context():
        user = User(
            username='local-summary-founder',
            email='local-summary-founder@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token='local-summary-token',
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        ))
        db.session.add(Assessment(
            user_id=user.id,
            phase_id='self_discovery',
            phase_name='Self Discovery',
            is_completed=True,
            progress_percentage=100,
        ))
        db.session.commit()

    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: False)
    response = client.post(
        '/api/ai/phase-summary',
        json={'phase_id': 'self_discovery'},
        headers={'Authorization': 'Bearer local-summary-token'},
    )

    assert response.status_code == 200
    assert response.json['success'] is True
    assert response.json['summary']['governance_label'] == 'RULE_BASED'


def test_live_insights_report_still_requires_external_ai_consent(app, client, monkeypatch):
    with app.app_context():
        user = User(
            username='live-insights-founder',
            email='live-insights-founder@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        db.session.add(UserSession(
            user_id=user.id,
            session_token='live-insights-token',
            expires_at=datetime.utcnow() + timedelta(days=1),
            is_active=True,
        ))
        db.session.commit()

    monkeypatch.setattr(ai_routes, 'has_consent', lambda *_args: False)
    response = client.get(
        '/api/ai/insights-report',
        headers={'Authorization': 'Bearer live-insights-token'},
    )

    assert response.status_code == 403
    assert response.json['consent_required'] == ['AI_PROCESSING']


def test_phase1_provider_helper_is_disabled():
    assert Phase1NarrativeService()._call_groq('founder data', None) is None
