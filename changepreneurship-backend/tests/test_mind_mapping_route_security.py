import pytest

from src.routes.mind_mapping import MindMappingTool


MIND_MAPPING_ROUTES = (
    ('POST', '/api/mind-mapping/create'),
    ('POST', '/api/mind-mapping/generate'),
    ('POST', '/api/mind-mapping/update-node'),
    ('POST', '/api/mind-mapping/create-connection'),
    ('POST', '/api/mind-mapping/create-scenario'),
    ('POST', '/api/mind-mapping/export-business-plan'),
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


def _create_map(client, registration, marker='private-owner-marker'):
    response = client.post(
        '/api/mind-mapping/create',
        headers=_headers(registration),
        json={'business_idea': marker},
    )
    assert response.status_code == 200
    return response.json['data']


@pytest.mark.parametrize(('method', 'path'), MIND_MAPPING_ROUTES)
def test_every_mind_mapping_route_rejects_anonymous_requests(client, method, path):
    response = client.open(path, method=method, json={})

    assert response.status_code == 401
    assert response.json == {
        'error': 'No session token provided',
        'success': False,
    }


@pytest.mark.parametrize('_method,path', MIND_MAPPING_ROUTES)
def test_mind_mapping_authentication_preserves_cors_preflight(client, _method, path):
    response = client.options(
        path,
        headers={
            'Origin': 'http://localhost:5173',
            'Access-Control-Request-Method': 'POST',
        },
    )

    assert response.status_code == 200
    assert response.headers['Access-Control-Allow-Origin'] == 'http://localhost:5173'


def test_create_rejects_spoofed_user_id_and_binds_the_authenticated_user(client):
    claimed = _register(client, 'mind_map_claimed')
    authenticated = _register(client, 'mind_map_authenticated')

    spoofed = client.post(
        '/api/mind-mapping/create',
        headers=_headers(authenticated),
        json={
            'user_id': claimed['user']['id'],
            'business_idea': 'must not be attributed to another account',
        },
    )

    assert spoofed.status_code == 403
    assert spoofed.json == {'error': 'Forbidden', 'success': False}

    accepted = client.post(
        '/api/mind-mapping/generate',
        headers=_headers(authenticated),
        json={'topic': 'authenticated founder map'},
    )

    assert accepted.status_code == 200
    assert accepted.json['data']['user_id'] == authenticated['user']['id']


def test_cookie_session_map_is_cleared_when_the_authenticated_owner_changes(client):
    owner = _register(client, 'mind_map_session_owner')
    other = _register(client, 'mind_map_session_other')
    owner_map = _create_map(client, owner)

    with client.session_transaction() as browser_session:
        assert browser_session['_mind_mapping_owner_id'] == owner['user']['id']
        assert browser_session['current_mind_map']['id'] == owner_map['id']

    response = client.post(
        '/api/mind-mapping/export-business-plan',
        headers=_headers(other),
        json={'mind_map_id': owner_map['id']},
    )

    assert response.status_code == 404
    assert response.json == {'error': 'Mind map not found', 'success': False}
    assert b'private-owner-marker' not in response.data

    with client.session_transaction() as browser_session:
        assert browser_session['_mind_mapping_owner_id'] == other['user']['id']
        assert 'current_mind_map' not in browser_session


def test_follow_up_handlers_reject_a_map_id_not_owned_by_the_session_user(client):
    registration = _register(client, 'mind_map_id_owner')
    _create_map(client, registration)

    response = client.post(
        '/api/mind-mapping/update-node',
        headers=_headers(registration),
        json={
            'mind_map_id': 'not-the-owned-map-id',
            'node_id': 'element_2',
            'node_data': {'answer': 'private answer'},
        },
    )

    assert response.status_code == 404
    assert response.json == {'error': 'Mind map not found', 'success': False}


@pytest.mark.parametrize(
    ('path', 'attribute', 'payload'),
    (
        ('/api/mind-mapping/create', 'create_mind_map', {'business_idea': 'idea'}),
        ('/api/mind-mapping/update-node', 'update_node', {'node_id': 'element_2'}),
        (
            '/api/mind-mapping/create-connection',
            'create_connection',
            {'source_node': 'a', 'target_node': 'b'},
        ),
        ('/api/mind-mapping/create-scenario', 'create_scenario', {'scenario_name': 'base'}),
        ('/api/mind-mapping/export-business-plan', 'export_business_plan', {}),
    ),
)
def test_every_mind_mapping_handler_redacts_local_exceptions(
    client,
    monkeypatch,
    caplog,
    path,
    attribute,
    payload,
):
    registration = _register(client, f'mind_map_error_{attribute[:8]}')
    request_payload = dict(payload)
    if attribute != 'create_mind_map':
        request_payload['mind_map_id'] = _create_map(client, registration)['id']
    private_error = 'provider-token-must-never-reach-the-client'

    def fail(*_args, **_kwargs):
        raise RuntimeError(private_error)

    monkeypatch.setattr(MindMappingTool, attribute, fail)

    response = client.post(
        path,
        headers=_headers(registration),
        json=request_payload,
    )

    assert response.status_code == 500
    assert response.json == {
        'error': 'Internal server error',
        'success': False,
    }
    assert private_error.encode() not in response.data
    assert private_error not in caplog.text
