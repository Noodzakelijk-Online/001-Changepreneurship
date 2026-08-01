from datetime import datetime, timedelta

from src.models.assessment import db
from src.models.external_connection import (
    STATUS_ACTIVE,
    STATUS_REVOKED,
    ExternalConnection,
)


def _register(client, username):
    response = client.post('/api/auth/register', json={
        'username': username,
        'email': f'{username}@example.test',
        'password': 'SecurePass123!',
        'password_confirmation': 'SecurePass123!',
    })
    assert response.status_code == 201
    return response.json


def _headers(registration):
    return {'Authorization': f"Bearer {registration['session_token']}"}


def _metadata(page, per_page, total, total_pages, has_next, has_previous):
    return {
        'page': page,
        'per_page': per_page,
        'total': total,
        'total_pages': total_pages,
        'has_next': has_next,
        'has_previous': has_previous,
    }


def test_connected_account_lists_are_owner_scoped_stable_and_paginated(app, client):
    owner = _register(client, 'connection_page_owner')
    other = _register(client, 'connection_page_other')
    tied_at = datetime(2026, 8, 1, 9, 0)

    with app.app_context():
        owner_connections = [
            ExternalConnection(
                user_id=owner['user']['id'],
                platform=f'OWNER-{index}',
                created_at=tied_at,
            )
            for index in range(3)
        ]
        db.session.add_all(owner_connections + [
            ExternalConnection(
                user_id=other['user']['id'],
                platform='OTHER',
                created_at=tied_at,
            ),
        ])
        db.session.commit()
        expected_ids = sorted(
            (connection.id for connection in owner_connections),
            reverse=True,
        )

    headers = _headers(owner)
    for path, provider_key in (
        ('/api/v1/connections', 'platform'),
        ('/api/v1/privacy/connected-accounts', 'provider'),
    ):
        first = client.get(f'{path}?page=1&per_page=2', headers=headers)
        second = client.get(f'{path}?page=2&per_page=2', headers=headers)

        assert first.status_code == 200
        assert second.status_code == 200
        assert [row['id'] for row in first.json['connections']] == expected_ids[:2]
        assert [row['id'] for row in second.json['connections']] == expected_ids[2:]
        assert [row[provider_key] for row in first.json['connections']] == [
            'OWNER-2',
            'OWNER-1',
        ]
        assert first.json['pagination'] == _metadata(1, 2, 3, 2, True, False)
        assert second.json['pagination'] == _metadata(2, 2, 3, 2, False, True)


def test_active_connection_filter_is_applied_before_pagination(app, client):
    owner = _register(client, 'active_connection_page_owner')
    now = datetime.utcnow()
    with app.app_context():
        active = ExternalConnection(
            user_id=owner['user']['id'],
            platform='ACTIVE',
            connection_status=STATUS_ACTIVE,
            expires_at=now + timedelta(days=1),
        )
        expired = ExternalConnection(
            user_id=owner['user']['id'],
            platform='EXPIRED',
            connection_status=STATUS_ACTIVE,
            expires_at=now - timedelta(days=1),
        )
        revoked = ExternalConnection(
            user_id=owner['user']['id'],
            platform='REVOKED',
            connection_status=STATUS_REVOKED,
        )
        db.session.add_all((active, expired, revoked))
        db.session.commit()
        active_id = active.id

    response = client.get(
        '/api/v1/connections?active_only=true&page=1&per_page=1',
        headers=_headers(owner),
    )

    assert response.status_code == 200
    assert [row['id'] for row in response.json['connections']] == [active_id]
    assert response.json['connections'][0]['is_active'] is True
    assert response.json['pagination'] == _metadata(1, 1, 1, 1, False, False)


def test_connected_account_pagination_enforces_fallbacks_and_hard_maximum(app, client):
    owner = _register(client, 'connection_page_bounds')
    tied_at = datetime(2026, 8, 1, 9, 0)
    with app.app_context():
        db.session.add_all([
            ExternalConnection(
                user_id=owner['user']['id'],
                platform=f'BOUND-{index}',
                created_at=tied_at,
            )
            for index in range(101)
        ])
        db.session.commit()

    headers = _headers(owner)
    for path in (
        '/api/v1/connections',
        '/api/v1/privacy/connected-accounts',
    ):
        fallback = client.get(
            f'{path}?page=invalid&per_page=invalid',
            headers=headers,
        )
        assert fallback.status_code == 200
        assert fallback.json['pagination'] == _metadata(1, 50, 101, 3, True, False)
        assert len(fallback.json['connections']) == 50

        clamped = client.get(f'{path}?page=-2&per_page=-2', headers=headers)
        assert clamped.status_code == 200
        assert clamped.json['pagination'] == _metadata(1, 1, 101, 101, True, False)
        assert len(clamped.json['connections']) == 1

        capped = client.get(f'{path}?per_page=1000', headers=headers)
        assert capped.status_code == 200
        assert capped.json['pagination'] == _metadata(1, 100, 101, 2, True, False)
        assert len(capped.json['connections']) == 100

        out_of_range = client.get(
            f'{path}?page=999&per_page=50',
            headers=headers,
        )
        assert out_of_range.status_code == 200
        assert out_of_range.json['pagination'] == _metadata(3, 50, 101, 3, False, True)
        assert len(out_of_range.json['connections']) == 1

        oversized = client.get(
            f'{path}?page={"9" * 200}&per_page=50',
            headers=headers,
        )
        assert oversized.status_code == 200
        assert oversized.json['pagination'] == _metadata(3, 50, 101, 3, False, True)
        assert len(oversized.json['connections']) == 1


def test_empty_connected_account_pages_normalize_to_page_one(client):
    owner = _register(client, 'empty_connection_page_bounds')

    for path in (
        '/api/v1/connections',
        '/api/v1/privacy/connected-accounts',
    ):
        response = client.get(
            f'{path}?page={"9" * 200}',
            headers=_headers(owner),
        )

        assert response.status_code == 200
        assert response.json['connections'] == []
        assert response.json['pagination'] == _metadata(1, 50, 0, 0, False, False)
