import src.main as main
import pytest


def _register(client, username: str):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'SecurePass123!',
        'password_confirmation': 'SecurePass123!',
    })
    assert response.status_code == 201
    return response.json


def test_api_responses_have_restrictive_security_headers(client):
    response = client.get('/api/health')

    assert response.headers['X-Frame-Options'] == 'DENY'
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['Content-Security-Policy'] == (
        "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
    assert response.headers['Permissions-Policy'] == 'camera=(), geolocation=(), microphone=()'


def test_allowed_origin_root_url_is_canonicalized_for_browser_origin_header():
    assert main._canonicalize_allowed_origin(
        'https://changepreneurship.duckdns.org/'
    ) == 'https://changepreneurship.duckdns.org'


def test_production_csrf_check_rejects_origin_prefix_bypass(client, monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setitem(main.app.config, 'API_ALLOWED_ORIGINS', ('https://app.example.test',))

    response = client.post(
        '/api/auth/login',
        json={},
        headers={'Origin': 'https://app.example.test.attacker.invalid'},
    )

    assert response.status_code == 403


def test_production_csrf_check_rejects_referer_prefix_bypass(client, monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setitem(main.app.config, 'API_ALLOWED_ORIGINS', ('https://app.example.test',))

    response = client.post(
        '/api/auth/login',
        json={},
        headers={'Referer': 'https://app.example.test.attacker.invalid/login'},
    )

    assert response.status_code == 403


@pytest.mark.parametrize('authorization', ['', 'Bearer ', 'Bearer \t '])
def test_production_csrf_check_rejects_cookie_auth_without_origin_or_referer(client, monkeypatch, authorization):
    _register(client, 'cookie_csrf_missing_origin')
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setitem(main.app.config, 'API_ALLOWED_ORIGINS', ('https://app.example.test',))

    response = client.post('/api/auth/logout', headers={'Authorization': authorization})

    assert response.status_code == 403
    assert response.json == {
        'error': 'Forbidden',
        'success': False,
    }
