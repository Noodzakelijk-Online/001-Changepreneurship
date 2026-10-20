from datetime import datetime, timezone

import pytest

from src.models.assessment import db
from src.models.user_action import BlockerEvent


def _register(client, suffix):
    response = client.post('/api/auth/register', json={
        'username': f'change-feed-{suffix}',
        'email': f'change-feed-{suffix}@example.test',
        'password': 'Password12345!',
        'password_confirmation': 'Password12345!',
    })
    assert response.status_code == 201
    return response.json


@pytest.mark.parametrize('resolved', [False, True])
@pytest.mark.parametrize('unlock_condition', [None, 'Review the available capacity before committing.'])
def test_change_feed_serializes_real_owner_blockers_without_private_trigger_context(
    app, client, resolved, unlock_condition,
):
    owner = _register(client, 'owner')
    other = _register(client, 'other')
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with app.app_context():
        own_blocker = BlockerEvent(
            user_id=owner['user']['id'], blocker_type='TIME_CAPACITY', severity_level=4,
            unlock_condition=unlock_condition, triggered_at=now,
            resolved_at=now if resolved else None,
            trigger_signal={'private_diagnostic': 'Do not expose this internal signal.'},
        )
        other_blocker = BlockerEvent(
            user_id=other['user']['id'], blocker_type='OTHER_OWNER_BLOCKER', severity_level=5,
            unlock_condition='Other owner private explanation.', triggered_at=now,
        )
        db.session.add_all([own_blocker, other_blocker])
        db.session.commit()
        blocker_id = own_blocker.id

    response = client.get(
        f"/api/v1/venture/changes?days=1&user_id={other['user']['id']}",
        headers={'Authorization': f"Bearer {owner['session_token']}"},
    )

    assert response.status_code == 200
    payload = response.json
    assert payload['count'] == 1
    item = payload['changes'][0]
    assert item['source_id'] == blocker_id
    assert item['source_type'] == 'BlockerEvent'
    assert item['change_type'] == ('BLOCKER_RESOLVED' if resolved else 'BLOCKER_ACTIVATED')
    assert item['summary'] == (unlock_condition or '')
    assert item['severity'] == ('INFO' if resolved else 'HIGH')
    assert item['created_at'] == now.isoformat()
    assert item['next_action_hint']
    assert 'private_diagnostic' not in str(payload)
    assert 'OTHER_OWNER_BLOCKER' not in str(payload)
    assert 'Other owner private explanation.' not in str(payload)


def test_change_feed_requires_authentication(client):
    assert client.get('/api/v1/venture/changes').status_code == 401
