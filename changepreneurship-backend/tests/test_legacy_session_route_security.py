import pytest

from src.routes.ai_adoption_roadmap import AIAdoptionRoadmap
from src.routes.enhanced_assessment import EnhancedAssessmentEngine
from src.routes.purpose_discovery import PurposeDiscoveryModule
from src.routes.value_zone_validator import ValueZoneValidator


LEGACY_SESSION_ROUTES = (
    ('POST', '/api/enhanced-assessment/start'),
    ('POST', '/api/enhanced-assessment/complete-phase'),
    ('POST', '/api/enhanced-assessment/final-results'),
    ('GET', '/api/enhanced-assessment/status'),
    ('POST', '/api/purpose-discovery/five-whys'),
    ('POST', '/api/purpose-discovery/legacy-statement'),
    ('POST', '/api/purpose-discovery/impact-visualization'),
    ('GET', '/api/purpose-discovery/summary'),
    ('POST', '/api/ai-adoption/assess-readiness'),
    ('POST', '/api/ai-adoption/identify-opportunities'),
    ('POST', '/api/ai-adoption/create-roadmap'),
    ('GET', '/api/ai-adoption/complete-analysis'),
    ('POST', '/api/value-zone/analyze-passions'),
    ('POST', '/api/value-zone/analyze-skills'),
    ('POST', '/api/value-zone/analyze-market'),
    ('POST', '/api/value-zone/find-zones'),
    ('GET', '/api/value-zone/complete-analysis'),
)


def _register(client, username):
    response = client.post(
        '/api/auth/register',
        json={
            'username': username,
            'email': f'{username}@example.test',
            'password': 'Password12345!',
            'password_confirmation': 'Password12345!',
        },
    )
    assert response.status_code == 201
    return response.json


def _headers(registration):
    return {'Authorization': f"Bearer {registration['session_token']}"}


@pytest.mark.parametrize(('method', 'path'), LEGACY_SESSION_ROUTES)
def test_every_legacy_session_handler_rejects_anonymous_requests(client, method, path):
    response = client.open(
        path,
        method=method,
        json={} if method == 'POST' else None,
    )

    assert response.status_code == 401
    assert response.json == {
        'error': 'No session token provided',
        'success': False,
    }


@pytest.mark.parametrize(
    'path',
    (
        '/api/enhanced-assessment/start',
        '/api/purpose-discovery/five-whys',
        '/api/ai-adoption/assess-readiness',
        '/api/value-zone/analyze-passions',
    ),
)
def test_authentication_hook_preserves_cors_preflight(client, path):
    response = client.options(
        path,
        headers={
            'Origin': 'http://localhost:5173',
            'Access-Control-Request-Method': 'POST',
        },
    )

    assert response.status_code == 200
    assert response.headers['Access-Control-Allow-Origin'] == 'http://localhost:5173'


@pytest.mark.parametrize(
    ('path', 'owner_key', 'state'),
    (
        (
            '/api/enhanced-assessment/status',
            '_enhanced_assessment_owner_id',
            {'enhanced_assessment': {'private_marker': 'owner-only-marker'}},
        ),
        (
            '/api/purpose-discovery/summary',
            '_purpose_discovery_owner_id',
            {'five_whys_result': {'private_marker': 'owner-only-marker'}},
        ),
        (
            '/api/ai-adoption/complete-analysis',
            '_ai_adoption_owner_id',
            {'ai_readiness': {'private_marker': 'owner-only-marker'}},
        ),
        (
            '/api/value-zone/complete-analysis',
            '_value_zone_owner_id',
            {'passion_analysis': {'private_marker': 'owner-only-marker'}},
        ),
    ),
)
def test_session_state_is_cleared_when_the_authenticated_owner_changes(
    client,
    path,
    owner_key,
    state,
):
    owner = _register(client, 'legacy_session_owner')
    other = _register(client, 'legacy_session_other')

    with client.session_transaction() as browser_session:
        browser_session[owner_key] = owner['user']['id']
        browser_session.update(state)

    owner_response = client.get(path, headers=_headers(owner))
    assert owner_response.status_code == 200
    assert b'owner-only-marker' in owner_response.data

    other_response = client.get(path, headers=_headers(other))
    assert other_response.status_code == 200
    assert b'owner-only-marker' not in other_response.data

    with client.session_transaction() as browser_session:
        assert browser_session[owner_key] == other['user']['id']
        assert all(key not in browser_session for key in state)


def test_enhanced_assessment_rejects_spoofed_user_id_and_binds_the_session_user(client):
    owner = _register(client, 'enhanced_owner')
    authenticated = _register(client, 'enhanced_authenticated')
    headers = _headers(authenticated)

    spoofed = client.post(
        '/api/enhanced-assessment/start',
        headers=headers,
        json={'user_id': owner['user']['id']},
    )

    assert spoofed.status_code == 403
    assert spoofed.json == {'error': 'Forbidden', 'success': False}

    accepted = client.post(
        '/api/enhanced-assessment/start',
        headers=headers,
        json={'type': 'comprehensive'},
    )

    assert accepted.status_code == 200
    assert accepted.json['data']['user_id'] == authenticated['user']['id']


@pytest.mark.parametrize(
    ('path', 'target', 'attribute', 'payload'),
    (
        (
            '/api/enhanced-assessment/start',
            EnhancedAssessmentEngine,
            'start_enhanced_assessment',
            {},
        ),
        (
            '/api/purpose-discovery/five-whys',
            PurposeDiscoveryModule,
            'process_five_whys',
            {'responses': []},
        ),
        (
            '/api/ai-adoption/assess-readiness',
            AIAdoptionRoadmap,
            'assess_ai_readiness',
            {'business_profile': {}},
        ),
        (
            '/api/value-zone/analyze-passions',
            ValueZoneValidator,
            'analyze_passions',
            {'passion_responses': {}},
        ),
    ),
)
def test_each_legacy_family_redacts_local_exceptions(
    client,
    monkeypatch,
    caplog,
    path,
    target,
    attribute,
    payload,
):
    registration = _register(client, f'error_redaction_{attribute[:8]}')
    private_error = 'provider-token-must-never-reach-the-client'

    def fail(*_args, **_kwargs):
        raise RuntimeError(private_error)

    monkeypatch.setattr(target, attribute, fail)

    response = client.post(path, headers=_headers(registration), json=payload)

    assert response.status_code == 500
    assert response.json == {
        'error': 'Internal server error',
        'success': False,
    }
    assert private_error.encode() not in response.data
    assert private_error not in caplog.text
