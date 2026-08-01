def _register(client, username):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'SecurePass123!',
        'password_confirmation': 'SecurePass123!',
    })
    assert response.status_code == 201
    return {'Authorization': f"Bearer {response.json['session_token']}"}


def test_platform_diagnostics_require_a_real_admin_authorization_model(client):
    assert client.get('/api/v1/metrics/platform-kpis').status_code == 401

    response = client.get(
        '/api/v1/metrics/platform-kpis',
        headers=_register(client, 'operator_diagnostics_founder'),
    )

    assert response.status_code == 403
    assert response.json == {
        'error': 'Platform diagnostics require an administrator role.',
        'success': False,
    }
