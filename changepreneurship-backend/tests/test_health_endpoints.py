import src.main as main
from src.utils.limiter import limiter


def test_health_is_liveness_and_readiness_checks_the_database(client):
    assert client.get('/api/health').json == {'status': 'ok'}
    assert client.get('/api/readiness').json == {'status': 'ready'}


def test_readiness_fails_closed_when_the_database_is_unavailable(app, client, monkeypatch):
    def unavailable(*_args, **_kwargs):
        raise RuntimeError('database unavailable')

    with app.app_context():
        monkeypatch.setattr(main.db.session, 'execute', unavailable)

        response = client.get('/api/readiness')

    assert response.status_code == 503
    assert response.json == {
        'status': 'not_ready',
        'success': False,
        'error': 'Service Unavailable',
    }


def test_production_readiness_checks_redis_and_upload_scanner(app, client, monkeypatch):
    class Redis:
        def ping(self):
            return True

    class Scanner:
        def ping(self):
            return None

    monkeypatch.setattr(main, '_flask_env', 'production')
    monkeypatch.setattr(main, '_test_helpers_enabled', False)
    monkeypatch.setattr(main, 'get_redis_client', lambda: Redis())
    monkeypatch.setattr(main.UploadMalwareScanner, 'from_config', lambda _config: Scanner())

    assert client.get('/api/readiness').json == {'status': 'ready'}

    monkeypatch.setattr(main, 'get_redis_client', lambda: None)
    response = client.get('/api/readiness')

    assert response.status_code == 503
    assert response.json == {
        'status': 'not_ready',
        'success': False,
        'error': 'Service Unavailable',
    }


def test_production_doctor_reports_runtime_dependencies_without_values(app, monkeypatch):
    class Redis:
        def ping(self):
            return True

    class Scanner:
        def ping(self):
            return None

    monkeypatch.setattr(main, '_flask_env', 'production')
    monkeypatch.setattr(main, '_test_helpers_enabled', False)
    monkeypatch.setattr(main, 'get_redis_client', lambda: Redis())
    monkeypatch.setattr(main.UploadMalwareScanner, 'from_config', lambda _config: Scanner())

    result = app.test_cli_runner().invoke(args=['doctor'])

    assert result.exit_code == 0
    assert 'redis: ok' in result.output
    assert 'upload_scanner: ok' in result.output
    assert 'action_worker_dependencies: ok' in result.output
    assert 'redis://' not in result.output


def test_readiness_has_a_bounded_public_rate_limit(app, client):
    previous_enabled = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    try:
        responses = [client.get('/api/readiness') for _ in range(61)]
    finally:
        limiter.reset()
        limiter.enabled = previous_enabled

    assert [response.status_code for response in responses[:60]] == [200] * 60
    assert responses[60].status_code == 429
