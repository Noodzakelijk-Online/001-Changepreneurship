"""Resource access uses real sessions and never trusts founder-supplied roles."""
from datetime import datetime, timedelta
import json

import pytest

from src.models.assessment import User, UserSession, db


@pytest.fixture
def resource_setup(app, monkeypatch, tmp_path):
    user = User(username='resource-reader', email='reader@example.test', password_hash='test-only')
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(user_id=user.id, session_token='resource-test-token',
                              expires_at=datetime.utcnow() + timedelta(hours=1)))
    db.session.commit()
    entry = {'id': 'example', 'title': 'Example resource', 'description': 'Test-only entry',
             'category': 'Strategy', 'kind': 'Document', 'status': 'current',
             'url': 'https://docs.google.com/document/d/test-only-resource/edit'}
    path = tmp_path / 'private-catalogue.json'
    path.write_text(json.dumps([entry]), encoding='utf-8')
    monkeypatch.setitem(app.config, 'CHANGEPRENEURSHIP_RESOURCE_USER_IDS', str(user.id))
    monkeypatch.setitem(app.config, 'CHANGEPRENEURSHIP_RESOURCE_CATALOGUE', str(path))
    return user, path, entry


def _get(client, token='resource-test-token'):
    return client.get('/api/v1/project-resources', headers={
        'Authorization': f'Bearer {token}',
    } if token else {})


@pytest.mark.parametrize('token', [None, 'invalid'])
def test_missing_or_invalid_session_is_private(client, resource_setup, token):
    response = _get(client, token)
    assert response.status_code == 401
    assert response.headers['Cache-Control'] == 'private, no-store'
    assert response.headers['Referrer-Policy'] == 'no-referrer'
    assert 'test-only-resource' not in response.get_data(as_text=True)


def test_authorized_catalogue_and_no_cache(client, resource_setup):
    response = _get(client)
    assert response.status_code == 200
    assert response.json == {'resources': [resource_setup[2]], 'total': 1}
    assert response.headers['Cache-Control'] == 'private, no-store'
    assert response.headers['Referrer-Policy'] == 'no-referrer'


@pytest.mark.parametrize('configured', ['', '0', '-1', '1,', '1,two', '01', True, [1], '9' * 30])
def test_invalid_allowlist_denies(app, client, resource_setup, monkeypatch, configured):
    monkeypatch.setitem(app.config, 'CHANGEPRENEURSHIP_RESOURCE_USER_IDS', configured)
    response = _get(client)
    assert response.status_code == 403
    assert response.json == {'error': 'Resource access is restricted', 'success': False}
    assert response.headers['Referrer-Policy'] == 'no-referrer'
    assert response.headers['Cache-Control'] == 'private, no-store'


def test_other_user_cannot_claim_access_with_headers(client, resource_setup):
    other = User(username='other-reader', email='other@example.test', password_hash='test-only')
    db.session.add(other)
    db.session.flush()
    db.session.add(UserSession(user_id=other.id, session_token='other-token',
                              expires_at=datetime.utcnow() + timedelta(hours=1)))
    db.session.commit()
    response = client.get('/api/v1/project-resources', headers={
        'Authorization': 'Bearer other-token', 'X-User-Id': str(resource_setup[0].id),
        'X-Role': 'admin',
    })
    assert response.status_code == 403


@pytest.mark.parametrize('state', ['expired', 'inactive', 'deleted'])
def test_invalidated_user_session_denied(client, resource_setup, state):
    session = UserSession.query.filter_by(session_token='resource-test-token').one()
    if state == 'expired':
        session.expires_at = datetime.utcnow() - timedelta(seconds=1)
    elif state == 'inactive':
        session.is_active = False
    else:
        resource_setup[0].password_hash = 'DELETED'
    db.session.commit()
    assert _get(client).status_code == 401


@pytest.mark.parametrize('url', [
    'http://docs.google.com/test', 'javascript:alert(1)',
    'https://docs.google.com.evil.test/test', 'https://user:pass@docs.google.com/test',
    'https://docs.google.com:444/test', 'https://trello.com/invite/token',
    'https://github.com/invitations/test', 'https://docs.google.com/test%0aheader',
    'https://docs.google.com/test%250dheader', 'https://docs.google.com/test\\evil',
])
def test_unsafe_urls_fail_entire_catalogue(client, resource_setup, url):
    _, path, entry = resource_setup
    path.write_text(json.dumps([{**entry, 'url': url}]), encoding='utf-8')
    response = _get(client)
    assert response.status_code == 503
    assert response.json == {'error': 'Resource catalogue is unavailable', 'success': False}
    assert response.headers['Referrer-Policy'] == 'no-referrer'
    assert response.headers['Cache-Control'] == 'private, no-store'
    assert str(path) not in response.get_data(as_text=True)


def test_deeply_encoded_url_is_rejected_before_it_can_hide_an_invitation(client, resource_setup):
    from urllib.parse import quote

    _, path, entry = resource_setup
    encoded_path = '/invite/token'
    for _ in range(9):
        encoded_path = quote(encoded_path, safe='')
    path.write_text(json.dumps([{**entry, 'url': f'https://docs.google.com{encoded_path}'}]),
                    encoding='utf-8')

    response = _get(client)

    assert response.status_code == 503
    assert response.json == {'error': 'Resource catalogue is unavailable', 'success': False}


@pytest.mark.parametrize('case', ['missing', 'json', 'oversize', 'too-many', 'duplicate',
                                 'wrong-root', 'missing-field', 'status', 'control', 'long-title'])
def test_invalid_catalogue_fail_closed(client, resource_setup, case):
    _, path, entry = resource_setup
    if case == 'missing':
        path.unlink()
    elif case == 'json':
        path.write_text('{broken', encoding='utf-8')
    elif case == 'oversize':
        path.write_text(' ' * 512001, encoding='utf-8')
    else:
        payload = {
            'too-many': [{**entry, 'id': f'item-{i}'} for i in range(101)],
            'duplicate': [entry, entry], 'wrong-root': {'resources': [entry]},
            'missing-field': [{key: value for key, value in entry.items() if key != 'title'}],
            'status': [{**entry, 'status': 'published'}],
            'control': [{**entry, 'title': 'Bad\nTitle'}],
            'long-title': [{**entry, 'title': 'x' * 181}],
        }[case]
        path.write_text(json.dumps(payload), encoding='utf-8')
    assert _get(client).status_code == 503


def test_empty_catalogue_is_valid(client, resource_setup):
    resource_setup[1].write_text('[]', encoding='utf-8')
    assert _get(client).json == {'resources': [], 'total': 0}


def test_environment_configuration_fallback(app, client, resource_setup, monkeypatch):
    user, path, _ = resource_setup
    for key, value in [('CHANGEPRENEURSHIP_RESOURCE_USER_IDS', str(user.id)),
                       ('CHANGEPRENEURSHIP_RESOURCE_CATALOGUE', str(path))]:
        monkeypatch.delitem(app.config, key)
        monkeypatch.setenv(key, value)
    assert _get(client).status_code == 200
