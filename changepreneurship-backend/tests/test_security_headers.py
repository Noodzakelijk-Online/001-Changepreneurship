import src.main as main


def test_api_responses_have_restrictive_security_headers(client):
    response = client.get('/api/health')

    assert response.headers['X-Frame-Options'] == 'DENY'
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['Content-Security-Policy'] == (
        "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
    )
    assert response.headers['Permissions-Policy'] == 'camera=(), geolocation=(), microphone=()'


def test_production_csrf_check_rejects_origin_prefix_bypass(client, monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setattr(main, 'origins', ['https://app.example.test'])

    response = client.post(
        '/api/auth/login',
        json={},
        headers={'Origin': 'https://app.example.test.attacker.invalid'},
    )

    assert response.status_code == 403


def test_production_csrf_check_rejects_referer_prefix_bypass(client, monkeypatch):
    monkeypatch.setenv('FLASK_ENV', 'production')
    monkeypatch.setattr(main, 'origins', ['https://app.example.test'])

    response = client.post(
        '/api/auth/login',
        json={},
        headers={'Referer': 'https://app.example.test.attacker.invalid/login'},
    )

    assert response.status_code == 403
