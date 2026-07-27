from src.routes import ai_recommendations as recommendation_routes


def _register(client, username: str):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.json


def test_legacy_recommendations_are_local_and_truthfully_labelled(client, monkeypatch):
    registration = _register(client, 'local_recommendations')
    calls = []

    class LocalEngine:
        def generate_recommendations(self, user_id):
            calls.append(user_id)
            return {
                'user_id': user_id,
                'strengths': [],
                'gaps': [],
                'recommendations': [],
                'next_steps': [],
                'risks': [],
                'founder_profile': {},
                'success_probability': {},
                'ai_confidence': 0,
            }

    monkeypatch.setattr(recommendation_routes, 'AIRecommendationsEngine', LocalEngine)
    headers = {'Authorization': f"Bearer {registration['session_token']}"}

    response = client.get(
        f"/api/ai/recommendations/{registration['user']['id']}",
        headers=headers,
    )

    assert response.status_code == 200
    assert calls == [registration['user']['id']]
    assert response.json['data']['generation'] == {
        'mode': 'deterministic',
        'external_processing': False,
        'provider_insights_url': '/api/ai/insights-report',
    }


def test_legacy_recommendations_do_not_disclose_another_users_data(client, monkeypatch):
    owner = _register(client, 'recommendation_owner')
    other = _register(client, 'recommendation_other')

    class UnexpectedEngine:
        def generate_recommendations(self, _user_id):
            raise AssertionError('The engine must not run for a cross-user request')

    monkeypatch.setattr(recommendation_routes, 'AIRecommendationsEngine', UnexpectedEngine)
    response = client.get(
        f"/api/ai/recommendations/action-plan/{other['user']['id']}",
        headers={'Authorization': f"Bearer {owner['session_token']}"},
    )

    assert response.status_code == 403
    assert response.json == {'success': False, 'error': 'Access denied'}
