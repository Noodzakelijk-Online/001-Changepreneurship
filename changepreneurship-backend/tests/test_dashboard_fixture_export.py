import pytest
from src.models.assessment import User, db
from src.routes import dashboard as dashboard_routes


def _register(client, username):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'SecurePass123!',
        'password_confirmation': 'SecurePass123!',
    })
    assert response.status_code == 201
    return (
        response.json['user']['id'],
        {'Authorization': f"Bearer {response.json['session_token']}"},
    )


def test_fixture_export_requires_authentication(client):
    response = client.get('/api/dashboard/complete-user/export/1')

    assert response.status_code == 401
    assert response.json['error'] == 'No session token provided'


def test_fixture_export_allows_the_authenticated_owner(client):
    user_id, headers = _register(client, 'fixture-export-owner')

    response = client.get(
        f'/api/dashboard/complete-user/export/{user_id}',
        headers=headers,
    )

    assert response.status_code == 200
    assert response.json['user'] == {
        'id': user_id,
        'username': 'fixture-export-owner',
        'email': 'fixture-export-owner@example.test',
    }
    assert response.headers['Content-Disposition'].endswith(
        f'filename=user_{user_id}_complete_data.json'
    )


def test_fixture_export_rejects_exact_synthetic_identity_cross_user(
    app,
    client,
    monkeypatch,
):
    _requester_id, headers = _register(client, 'fixture-export-operator')
    with app.app_context():
        fixture = User(
            username='sarah_chen_founder',
            email='sarah.chen@techvision.io',
            password_hash='fixture-only',
        )
        db.session.add(fixture)
        db.session.commit()
        fixture_id = fixture.id
    export_calls = []
    monkeypatch.setattr(
        dashboard_routes.complete_user_generator,
        'export_to_json',
        lambda *args, **kwargs: export_calls.append((args, kwargs)),
    )

    response = client.get(
        f'/api/dashboard/complete-user/export/{fixture_id}',
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json == {
        'success': False,
        'error': 'Failed to export user data',
    }
    assert export_calls == []


@pytest.mark.parametrize(
    ('target_username', 'target_email'),
    (
        ('fixture-export-target', 'fixture-export-target@example.test'),
        ('sarah_chen_founder', 'not-the-fixture@example.test'),
        ('not-the-fixture', 'sarah.chen@techvision.io'),
    ),
)
def test_fixture_export_rejects_non_fixture_cross_user_records(
    app,
    client,
    monkeypatch,
    target_username,
    target_email,
):
    _requester_id, headers = _register(client, 'fixture-export-requester')
    with app.app_context():
        target = User(
            username=target_username,
            email=target_email,
            password_hash='not-a-fixture',
        )
        db.session.add(target)
        db.session.commit()
        target_id = target.id
    export_calls = []
    monkeypatch.setattr(
        dashboard_routes.complete_user_generator,
        'export_to_json',
        lambda *args, **kwargs: export_calls.append((args, kwargs)),
    )

    response = client.get(
        f'/api/dashboard/complete-user/export/{target_id}',
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json == {
        'success': False,
        'error': 'Failed to export user data',
    }
    assert export_calls == []


@pytest.mark.parametrize('environment', ['', 'staging', 'qa', 'production'])
def test_fixture_export_is_hidden_outside_explicit_test_environments(
    client,
    monkeypatch,
    environment,
):
    user_id, headers = _register(client, f'fixture-export-{environment or "blank"}')
    monkeypatch.setenv('FLASK_ENV', environment)
    monkeypatch.setenv('ENABLE_TEST_HELPERS', 'true')

    response = client.get(
        f'/api/dashboard/complete-user/export/{user_id}',
        headers=headers,
    )

    assert response.status_code == 404
    assert response.json == {
        'success': False,
        'error': 'Endpoint not found',
    }
