import json
from datetime import datetime, timedelta

from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction


def _user(username, token):
    user = User(username=username, email=f'{username}@example.com', password_hash='hashed')
    db.session.add(user)
    db.session.flush()
    db.session.add(UserSession(
        user_id=user.id,
        session_token=token,
        expires_at=datetime.utcnow() + timedelta(hours=1),
    ))
    return user


def test_action_mutation_gates_are_owner_scoped(app, client):
    with app.app_context():
        owner = _user('action-owner', 'action-owner-token')
        _user('action-other', 'action-other-token')
        proposed = UserAction(user_id=owner.id, action_type='SEND_OUTREACH', approval_status='PROPOSED')
        approved = UserAction(user_id=owner.id, action_type='SEND_OUTREACH', approval_status='APPROVED')
        executed = UserAction(user_id=owner.id, action_type='SEND_OUTREACH', approval_status='EXECUTED')
        db.session.add_all([proposed, approved, executed])
        db.session.commit()
        action_ids = proposed.id, approved.id, executed.id

    headers = {'Authorization': 'Bearer action-other-token'}
    assert client.post(f'/api/v1/actions/{action_ids[0]}/approve', headers=headers).status_code == 400
    assert client.post(f'/api/v1/actions/{action_ids[1]}/execute', headers=headers).status_code == 404
    assert client.post(
        f'/api/v1/actions/{action_ids[2]}/outcome',
        headers=headers,
        json={'outcome': {'result': 'SUCCESS'}},
    ).status_code == 404

    with app.app_context():
        assert db.session.get(UserAction, action_ids[0]).approval_status == 'PROPOSED'
        assert db.session.get(UserAction, action_ids[1]).approval_status == 'APPROVED'
        assert db.session.get(UserAction, action_ids[2]).approval_status == 'EXECUTED'


def test_approval_is_inert_and_execute_enqueues_live_action_once(
    app,
    client,
    monkeypatch,
):
    from src.models import user_action as user_action_module

    class RecordingRedis:
        def __init__(self):
            self.payloads = []

        def lpush(self, key, payload):
            self.payloads.append((key, payload))

        def lrange(self, key, start, end):
            assert start == 0 and end == -1
            return [
                payload
                for payload_key, payload in self.payloads
                if payload_key == key
            ]

        def zscore(self, _key, _payload):
            return None

        def eval(self, _script, keys, *args):
            assert keys == 3
            queue_key, processing_key, _scheduled_key, payload = args
            if (
                payload in self.lrange(queue_key, 0, -1)
                or payload in self.lrange(processing_key, 0, -1)
            ):
                return 1
            self.lpush(queue_key, payload)
            return 2

    with app.app_context():
        owner = _user('action-queue-owner', 'action-queue-owner-token')
        manual = UserAction(user_id=owner.id, action_type='CUSTOM_ACTION', approval_status='PROPOSED')
        live = UserAction(user_id=owner.id, action_type='SANDBOX_OUTREACH', approval_status='PROPOSED')
        db.session.add_all([manual, live])
        db.session.commit()
        manual_id, live_id = manual.id, live.id

    redis = RecordingRedis()
    calls = []
    monkeypatch.setattr(user_action_module, 'LIVE_EXECUTABLE_TYPES', {'SANDBOX_OUTREACH'})
    monkeypatch.setattr(
        'src.utils.redis_client.get_redis_client',
        lambda: calls.append('redis') or redis,
    )
    headers = {'Authorization': 'Bearer action-queue-owner-token'}

    assert client.post(f'/api/v1/actions/{manual_id}/approve', headers=headers).status_code == 200
    assert calls == []
    approved = client.post(
        f'/api/v1/actions/{live_id}/approve',
        headers=headers,
    )
    assert approved.status_code == 200
    assert approved.json['post_approval_state']['status'] == (
        'APPROVED_READY_TO_EXECUTE'
    )
    assert calls == []
    assert redis.payloads == []

    first = client.post(f'/api/v1/actions/{live_id}/execute', headers=headers)
    second = client.post(f'/api/v1/actions/{live_id}/execute', headers=headers)

    assert first.status_code == 202
    assert second.status_code == 202
    assert calls == ['redis', 'redis']
    assert len(redis.payloads) == 1
    assert json.loads(redis.payloads[0][1]) == {'action_id': live_id, 'attempt': 1}
    with app.app_context():
        action = db.session.get(UserAction, live_id)
        assert action.approval_status == 'APPROVED'
        assert action.queued_at is not None
