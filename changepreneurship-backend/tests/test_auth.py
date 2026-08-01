from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, EntrepreneurProfile, db
from src.models.owner_audit_event import OwnerAuditEvent
from src.services import auth_service as auth_service_module
from src.routes import auth as auth_routes
from src.utils import redis_client


class _MemoryRedis:
    def __init__(self):
        self.values = {}

    def set(self, key, value, ex=None):
        self.values[key] = str(value)
        return True

    def get(self, key):
        return self.values.get(key)

    def delete(self, key):
        return int(self.values.pop(key, None) is not None)


def _register(client, username: str):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.get_json()


@pytest.mark.parametrize('flow', ('register', 'login'))
def test_production_auth_session_cookie_is_strict(client, monkeypatch, flow):
    monkeypatch.setattr(auth_routes, '_IS_PROD', True)
    username = f'cookie_attributes_{flow}'
    credentials = {
        'username': username,
        'email': f'{username}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    }

    if flow == 'login':
        registered = client.post('/api/auth/register', json=credentials)
        assert registered.status_code == 201
        response = client.post('/api/auth/login', json={
            'username': username,
            'password': credentials['password'],
        })
    else:
        response = client.post('/api/auth/register', json=credentials)

    assert response.status_code in (200, 201)
    session_cookie = next(
        header
        for header in response.headers.getlist('Set-Cookie')
        if header.startswith('session_token=')
    ).lower()
    assert '; httponly' in session_cookie
    assert '; secure' in session_cookie
    assert '; samesite=strict' in session_cookie
    assert '; path=/' in session_cookie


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


def test_register_rolls_back_everything_when_initial_session_audit_fails(
    app,
    client,
    monkeypatch,
):
    original_record_owner_event = auth_service_module.record_owner_event
    failed_once = False

    def fail_first_session_audit(**kwargs):
        nonlocal failed_once
        if kwargs['event_type'] == 'account.session_created' and not failed_once:
            failed_once = True
            raise RuntimeError('Simulated initial-session audit failure')
        return original_record_owner_event(**kwargs)

    monkeypatch.setattr(
        auth_service_module,
        'record_owner_event',
        fail_first_session_audit,
    )
    payload = {
        'username': 'atomic_registration',
        'email': 'atomic_registration@example.test',
        'password': 'Password12345!',
    }

    failed = client.post('/api/auth/register', json=payload)

    assert failed.status_code == 400
    assert failed.json == {
        'error': 'An error occurred while creating your account. Please try again.',
        'success': False,
    }
    with app.app_context():
        assert User.query.count() == 0
        assert EntrepreneurProfile.query.count() == 0
        assert UserSession.query.count() == 0
        assert OwnerAuditEvent.query.count() == 0

    retried = client.post('/api/auth/register', json=payload)

    assert retried.status_code == 201
    with app.app_context():
        assert User.query.count() == 1
        assert EntrepreneurProfile.query.count() == 1
        assert UserSession.query.count() == 1
        assert [
            event.event_type
            for event in OwnerAuditEvent.query.order_by(OwnerAuditEvent.id).all()
        ] == ['account.created', 'account.session_created']


@pytest.mark.parametrize('flow', ('authenticate', 'create_session'))
def test_direct_session_creation_rolls_back_audit_failure_before_retry(
    app,
    client,
    monkeypatch,
    flow,
):
    registration = _register(client, f'direct_session_retry_{flow}')
    user_id = registration['user']['id']
    original_record_owner_event = auth_service_module.record_owner_event
    failed_once = False

    def fail_first_session_audit(**kwargs):
        nonlocal failed_once
        if kwargs['event_type'] == 'account.session_created' and not failed_once:
            failed_once = True
            raise RuntimeError('Simulated direct-session audit failure')
        return original_record_owner_event(**kwargs)

    monkeypatch.setattr(
        auth_service_module,
        'record_owner_event',
        fail_first_session_audit,
    )

    with app.app_context():
        def create_session():
            if flow == 'authenticate':
                return auth_service_module.AuthService.authenticate(
                    registration['user']['username'],
                    'Password12345!',
                )[1]
            return auth_service_module.AuthService.create_session(user_id)

        with pytest.raises(RuntimeError, match='direct-session audit failure'):
            create_session()

        assert UserSession.query.filter_by(user_id=user_id).count() == 1
        assert OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            event_type='account.session_created',
        ).count() == 1

        created_session = create_session()

        assert created_session.user_id == user_id
        assert UserSession.query.filter_by(user_id=user_id).count() == 2
        assert OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            event_type='account.session_created',
        ).count() == 2


def test_session_invalidation_rolls_back_and_inactive_retry_is_audit_free(
    app,
    client,
    monkeypatch,
):
    redis = _MemoryRedis()
    monkeypatch.setattr(redis_client, 'get_redis', lambda: redis)
    registration = _register(client, 'direct_session_revoke_retry')
    user_id = registration['user']['id']
    cache_key = f"session:{registration['session_token']}"
    original_record_owner_event = auth_service_module.record_owner_event
    failed_once = False

    def fail_first_revoke_audit(**kwargs):
        nonlocal failed_once
        if kwargs['event_type'] == 'account.session_revoked' and not failed_once:
            failed_once = True
            raise RuntimeError('Simulated session-revoke audit failure')
        return original_record_owner_event(**kwargs)

    monkeypatch.setattr(
        auth_service_module,
        'record_owner_event',
        fail_first_revoke_audit,
    )

    with app.app_context():
        session = UserSession.query.filter_by(
            session_token=registration['session_token'],
        ).one()
        with pytest.raises(RuntimeError, match='session-revoke audit failure'):
            auth_service_module.AuthService.invalidate_session(session)

        assert session.is_active is True
        assert cache_key in redis.values
        assert OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            event_type='account.session_revoked',
        ).count() == 0

        auth_service_module.AuthService.invalidate_session(session)
        redis.values[cache_key] = str(user_id)
        auth_service_module.AuthService.invalidate_session(session)

        assert session.is_active is False
        assert cache_key not in redis.values
        assert OwnerAuditEvent.query.filter_by(
            user_id=user_id,
            event_type='account.session_revoked',
        ).count() == 1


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
    assert response.json['session']['from_cache'] is True
    assert response.json['session']['expires_at'] == registration['expires_at']
    assert 'session_token' not in response.json['session']


def test_verify_session_rejects_a_cache_hit_for_a_missing_user(client, monkeypatch):
    monkeypatch.setattr(auth_routes, 'get_session_user', lambda _token: 999_999)

    response = client.get('/api/auth/verify', headers={'Authorization': 'Bearer stale-cache-token'})

    assert response.status_code == 401


def test_verify_session_ignores_a_wrong_user_cache_hint(client, monkeypatch):
    owner = _register(client, 'cache_hint_owner')
    other = _register(client, 'cache_hint_other')
    monkeypatch.setattr(
        auth_routes,
        'get_session_user',
        lambda _token: other['user']['id'],
    )

    response = client.get(
        '/api/auth/verify',
        headers={'Authorization': f"Bearer {owner['session_token']}"},
    )

    assert response.status_code == 200
    assert response.json['user']['id'] == owner['user']['id']
    assert response.json['session']['from_cache'] is False
    assert 'session_token' not in response.json['session']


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


@pytest.mark.parametrize('invalid_state', ('inactive', 'expired'))
def test_verify_session_rejects_a_cached_invalid_session(
    app,
    client,
    monkeypatch,
    invalid_state,
):
    registration = _register(client, f'cached_{invalid_state}_session')
    with app.app_context():
        session = UserSession.query.filter_by(
            session_token=registration['session_token']
        ).one()
        if invalid_state == 'inactive':
            session.is_active = False
        else:
            session.expires_at = datetime.utcnow() - timedelta(seconds=1)
        db.session.commit()

    monkeypatch.setattr(
        auth_routes,
        'get_session_user',
        lambda _token: registration['user']['id'],
    )
    response = client.get(
        '/api/auth/verify',
        headers={'Authorization': f"Bearer {registration['session_token']}"},
    )

    assert response.status_code == 401
    assert response.json == {
        'error': 'Invalid or expired session',
        'success': False,
    }


def test_logout_evicts_the_cached_session(app, client, monkeypatch):
    redis = _MemoryRedis()
    monkeypatch.setattr(redis_client, 'get_redis', lambda: redis)
    registration = _register(client, 'cached_logout_session')
    token = registration['session_token']
    cache_key = f'session:{token}'
    assert redis.values[cache_key] == str(registration['user']['id'])

    logout = client.post(
        '/api/auth/logout',
        headers={'Authorization': f'Bearer {token}'},
    )

    assert logout.status_code == 200
    assert cache_key not in redis.values
    with app.app_context():
        session = UserSession.query.filter_by(session_token=token).one()
        assert session.is_active is False
    assert client.get(
        '/api/auth/verify',
        headers={'Authorization': f'Bearer {token}'},
    ).status_code == 401


def test_change_password_revokes_every_session_and_cache(app, client, monkeypatch):
    redis = _MemoryRedis()
    monkeypatch.setattr(redis_client, 'get_redis', lambda: redis)
    registration = _register(client, 'password_session_revoke')
    login = client.post('/api/auth/login', json={
        'username': 'password_session_revoke',
        'password': 'Password12345!',
    })
    assert login.status_code == 200
    tokens = [registration['session_token'], login.json['session_token']]
    assert all(f'session:{token}' in redis.values for token in tokens)
    with app.app_context():
        stale_session = UserSession.query.filter_by(
            session_token=tokens[0]
        ).one()
        stale_session.is_active = False
        db.session.commit()

    changed = client.post(
        '/api/v1/auth/change-password',
        headers={'Authorization': f'Bearer {tokens[1]}'},
        json={
            'current_password': 'Password12345!',
            'new_password': 'NewPassword67890!',
        },
    )

    assert changed.status_code == 200
    assert changed.json['reauthentication_required'] is True
    assert all(f'session:{token}' not in redis.values for token in tokens)
    with app.app_context():
        sessions = UserSession.query.filter_by(
            user_id=registration['user']['id']
        ).all()
        assert len(sessions) == 2
        assert all(session.is_active is False for session in sessions)
        password_event = OwnerAuditEvent.query.filter_by(
            user_id=registration['user']['id'],
            event_type='account.password_changed',
        ).one()
        assert password_event.event_metadata['revoked_session_count'] == 1
    for token in tokens:
        assert client.get(
            '/api/auth/verify',
            headers={'Authorization': f'Bearer {token}'},
        ).status_code == 401
    assert client.post('/api/auth/login', json={
        'username': 'password_session_revoke',
        'password': 'Password12345!',
    }).status_code == 401
    assert client.post('/api/auth/login', json={
        'username': 'password_session_revoke',
        'password': 'NewPassword67890!',
    }).status_code == 200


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
