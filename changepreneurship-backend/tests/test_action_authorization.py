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
        other = _user('action-other', 'action-other-token')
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
