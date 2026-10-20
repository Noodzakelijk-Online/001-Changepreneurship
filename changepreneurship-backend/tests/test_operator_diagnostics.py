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


def test_platform_benchmarks_are_authenticated_and_privacy_safe(client):
    assert client.get('/api/v1/metrics/benchmark').status_code == 401

    response = client.get(
        '/api/v1/metrics/benchmark',
        headers=_register(client, 'platform_benchmark_founder'),
    )

    assert response.status_code == 200
    benchmark = response.json['benchmark']
    assert benchmark['available'] is False
    assert benchmark['min_sample'] >= 1
    assert benchmark['computed_at']
    assert 'user_id' not in benchmark
    assert 'user_ids' not in benchmark


def test_platform_mao_report_fails_closed_without_allowlisted_owner(client, app, monkeypatch):
    assert client.get('/api/v1/metrics/platform-mao').status_code == 401

    headers = _register(client, 'platform_mao_report_reader')
    with app.app_context():
        from src.models.assessment import User

        owner_id = User.query.filter_by(username='platform_mao_report_reader').one().id

    monkeypatch.setitem(app.config, 'MAO_REPORT_USER_IDS', '')
    denied = client.get('/api/v1/metrics/platform-mao', headers=headers)
    assert denied.status_code == 403
    assert denied.json == {
        'error': 'Platform MAO reporting is not enabled for this account.',
        'success': False,
    }

    monkeypatch.setitem(app.config, 'MAO_REPORT_USER_IDS', str(owner_id))
    allowed = client.get('/api/v1/metrics/platform-mao', headers=headers)
    assert allowed.status_code == 200
    report = allowed.json['meaningful_action_outcome']
    assert report['available'] is False
    assert report['suppressed'] is False
    assert 'user_id' not in allowed.json
    assert 'user_ids' not in allowed.json


def test_longitudinal_outcome_report_is_allowlisted_and_suppresses_small_cells(
    client, app, monkeypatch,
):
    assert client.get('/api/v1/metrics/platform-longitudinal-outcomes').status_code == 401

    headers = _register(client, 'platform_longitudinal_report_reader')
    with app.app_context():
        from src.models.assessment import User

        owner_id = User.query.filter_by(
            username='platform_longitudinal_report_reader',
        ).one().id

    monkeypatch.setitem(app.config, 'LONGITUDINAL_OUTCOME_REPORT_USER_IDS', '')
    denied = client.get(
        '/api/v1/metrics/platform-longitudinal-outcomes', headers=headers,
    )
    assert denied.status_code == 403

    monkeypatch.setitem(
        app.config, 'LONGITUDINAL_OUTCOME_REPORT_USER_IDS', str(owner_id),
    )
    allowed = client.get(
        '/api/v1/metrics/platform-longitudinal-outcomes', headers=headers,
    )
    assert allowed.status_code == 200
    report = allowed.json['longitudinal_outcomes']
    assert report['activation_rate']['available'] is False
    assert report['activation_rate']['suppressed'] is True
    assert report['prevented_harm_rate']['available'] is False
    assert report['prevented_harm_rate']['suppressed'] is True
    assert 'user_id' not in allowed.json
    assert 'user_ids' not in allowed.json
