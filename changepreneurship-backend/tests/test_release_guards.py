from src.models.assessment import User, db
from migrate_upgrade import get_head_revision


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


def test_migration_bootstrap_targets_the_current_migration_head():
    assert get_head_revision() == '20260720_06_stripe_credit_replenishment'
