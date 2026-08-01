from src.models.assessment import User, EntrepreneurProfile, db
from src.services import auth_service as auth_service_module
from src.routes import auth as auth_routes


def _register(client, username: str):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.get_json()


def test_register_rolls_back_user_on_profile_failure(app, client, monkeypatch):
    def failing_profile(*args, **kwargs):
        raise RuntimeError("Simulated failure while creating profile")

    monkeypatch.setattr(auth_service_module, "EntrepreneurProfile", failing_profile)

    payload = {
        "username": "testuser",
        "email": "test@example.com",
        "password": "Password12345!",
    }

    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 400
    assert response.get_json()["error"] == "An error occurred while creating your account. Please try again."

    with app.app_context():
        assert User.query.count() == 0
        assert EntrepreneurProfile.query.count() == 0


def test_verify_session_accepts_an_existing_cached_user(client, monkeypatch):
    registration = client.post('/api/auth/register', json={
        'username': 'cached_user',
        'email': 'cached_user@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).get_json()
    monkeypatch.setattr(auth_routes, 'get_session_user', lambda _token: registration['user']['id'])

    response = client.get(
        '/api/auth/verify',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 200
    assert response.json['user']['id'] == registration['user']['id']
    assert response.json['session'] == {'from_cache': True}


def test_verify_session_rejects_a_cache_hit_for_a_missing_user(client, monkeypatch):
    monkeypatch.setattr(auth_routes, 'get_session_user', lambda _token: 999_999)

    response = client.get('/api/auth/verify', headers={'Authorization': 'Bearer stale-cache-token'})

    assert response.status_code == 401


def test_verify_session_rejects_a_cached_deleted_user(app, client, monkeypatch):
    registration = client.post('/api/auth/register', json={
        'username': 'cached_deleted_user',
        'email': 'cached_deleted_user@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }).get_json()

    with app.app_context():
        user = db.session.get(User, registration['user']['id'])
        user.password_hash = 'DELETED'
        db.session.commit()

    monkeypatch.setattr(auth_routes, 'get_session_user', lambda _token: registration['user']['id'])

    response = client.get(
        '/api/auth/verify',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 401
    assert response.json == {
        'error': 'Account has been deleted',
        'success': False,
    }


def test_legacy_user_routes_cannot_expose_or_create_another_users_account(client):
    owner = _register(client, 'owner_user_route')
    other = _register(client, 'other_user_route')
    owner_headers = {'Authorization': f"Bearer {owner['session_token']}"}

    response = client.get(f"/api/users/{other['user']['id']}", headers=owner_headers)

    assert response.status_code == 403
    assert response.json == {
        'error': 'Forbidden',
        'success': False,
    }

    create_response = client.post('/api/users', headers=owner_headers, json={
        'username': 'bypassed_registration',
        'email': 'bypassed_registration@example.test',
        'password_hash': 'not-a-real-password-hash',
    })

    assert create_response.status_code == 410
    assert 'auth/register' in create_response.json['detail']
