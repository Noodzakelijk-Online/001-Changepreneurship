from src.models.assessment import UserSession
from src.utils.limiter import authenticated_user_or_ip, limiter


def _register(client):
    response = client.post('/api/auth/register', json={
        'username': 'rate_limited_founder',
        'email': 'rate_limited_founder@example.com',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.json


def test_insights_report_is_limited_per_authenticated_user(app, client):
    registration = _register(client)
    headers = {'Authorization': f"Bearer {registration['session_token']}"}
    previous_enabled = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    try:
        responses = [
            client.post('/api/ai/insights-report', headers=headers, json={})
            for _ in range(11)
        ]
    finally:
        limiter.reset()
        limiter.enabled = previous_enabled

    assert [response.status_code for response in responses[:10]] == [403] * 10
    limited = responses[10]
    assert limited.status_code == 429
    assert limited.json['success'] is False
    assert limited.json['code'] == 'RATE_LIMITED'
    retry_after_seconds = limited.json['retry_after_seconds']
    assert 1 <= retry_after_seconds <= 3_600
    assert limited.headers['Retry-After'] == str(retry_after_seconds)


def test_authenticated_user_rate_key_does_not_expose_the_session_token(app, client):
    registration = _register(client)
    token = registration['session_token']

    with app.test_request_context('/api/ai/insights-report', headers={'Authorization': f'Bearer {token}'}):
        key = authenticated_user_or_ip()
        session = UserSession.query.filter_by(session_token=token).first()

    assert key == f'user:{session.user_id}'
    assert token not in key


def test_insights_report_get_cannot_start_generation(client, monkeypatch):
    registration = _register(client)
    monkeypatch.setattr(
        'src.routes.ai_routes.InsightsReportService',
        lambda: (_ for _ in ()).throw(AssertionError('provider path was called')),
    )
    response = client.get('/api/ai/insights-report', headers={
        'Authorization': f"Bearer {registration['session_token']}",
    })

    assert response.status_code == 405
    assert response.headers['Allow'] == 'POST'
