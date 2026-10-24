from pathlib import Path

from migrate_upgrade import get_head_revision
from src.models.assessment import User, db


def _register(client, username: str):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'SecurePass123!',
        'password_confirmation': 'SecurePass123!',
    })
    assert response.status_code == 201
    return response.json


def test_api_health_endpoint_matches_container_probe(client):
    response = client.get('/api/health')

    assert response.status_code == 200
    assert response.json == {'status': 'ok'}


def test_legacy_user_delete_is_retired_without_deleting_account(app, client):
    registration = _register(client, 'retired_delete_route')
    user_id = registration['user']['id']
    headers = {'Authorization': f"Bearer {registration['session_token']}"}

    response = client.delete(f'/api/users/{user_id}', headers=headers)

    assert response.status_code == 410
    assert 'privacy/delete-account' in response.json['detail']
    with app.app_context():
        assert db.session.get(User, user_id) is not None


def test_legacy_user_update_is_retired_without_mutating_account(app, client):
    registration = _register(client, 'retired_update_route')
    user_id = registration['user']['id']
    headers = {'Authorization': f"Bearer {registration['session_token']}"}

    response = client.put(
        f'/api/users/{user_id}',
        headers=headers,
        json={
            'username': 'legacy_mutated_username',
            'email': 'legacy-mutated-email@example.test',
        },
    )

    assert response.status_code == 410
    assert response.json == {
        'detail': 'Use PATCH /api/v1/users/me for account updates.',
        'error': 'This endpoint is retired',
        'success': False,
    }
    with app.app_context():
        user = db.session.get(User, user_id)
        assert user.username == 'retired_update_route'
        assert user.email == 'retired_update_route@example.test'


def test_migration_bootstrap_targets_the_current_migration_head():
    assert get_head_revision() == 'automation_job_update_sequence'


def test_legacy_dashboard_test_data_routes_are_hidden_without_explicit_test_helpers(client, monkeypatch):
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'false')

    for method, path in (
        ('post', '/api/dashboard/test-data/create'),
        ('delete', '/api/dashboard/test-data/cleanup'),
        ('post', '/api/dashboard/complete-user/create'),
        ('get', '/api/dashboard/complete-user/export/1'),
    ):
        response = getattr(client, method)(path)
        assert response.status_code == 404
        assert response.json == {
            'error': 'Endpoint not found',
            'success': False,
        }


def test_legacy_main_v2_entrypoint_is_retired():
    assert not (Path(__file__).resolve().parents[1] / 'src' / 'main_v2.py').exists()
