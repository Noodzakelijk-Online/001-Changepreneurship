from datetime import datetime, timedelta

import pytest
from src.models.assessment import User, UserSession, db
from src.models.user_action import UserAction
from src.models.vos_records import AutomationJobRecord


def _user(app, username):
    with app.app_context():
        user = User(
            username=username,
            email=f'{username}@example.test',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        token = f'{username}-session-token'
        db.session.add(UserSession(
            user_id=user.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        db.session.commit()
        return user.id, {'Authorization': f'Bearer {token}'}


def test_automation_job_history_is_generated_from_append_only_action_audit(app, client):
    owner_id, owner_headers = _user(app, 'automation-job-owner')
    _, other_headers = _user(app, 'automation-job-other')
    with app.app_context():
        action = UserAction(
            user_id=owner_id,
            action_type='DRAFT_ONLY_WORK',
            approval_status='PROPOSED',
            action_data={'private_payload': 'must not be copied'},
            audit_trail=[],
            proposed_at=datetime.utcnow(),
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id
        initial = AutomationJobRecord.query.filter_by(action_id=action_id).one()
        assert initial.event_type == 'CREATED'
        assert initial.event_status == 'PROPOSED'

        action.audit_trail = [{
            'event': 'APPROVED',
            'at': datetime.utcnow().isoformat(),
            'by': f'user:{owner_id}',
            'data': {'reason': 'private free text must not be copied'},
        }]
        action.approval_status = 'APPROVED'
        db.session.commit()

    response = client.get('/api/v1/vos/automation-jobs', headers=owner_headers)
    assert response.status_code == 200
    assert response.json['count'] == 2
    assert [row['event_type'] for row in response.json['automation_jobs']] == [
        'APPROVED', 'CREATED',
    ]
    assert all(row['user_id'] == owner_id for row in response.json['automation_jobs'])
    assert response.json['automation_jobs'][0]['actor_label'] == 'user'
    assert str(owner_id) not in response.json['automation_jobs'][0]['actor_label']
    assert all('private_payload' not in row for row in response.json['automation_jobs'])
    assert all('reason' not in row for row in response.json['automation_jobs'])
    assert client.get(
        f'/api/v1/vos/automation-jobs?action_id={action_id}',
        headers=owner_headers,
    ).json['count'] == 2
    assert client.get(
        f'/api/v1/vos/automation-jobs?action_id={action_id}',
        headers=other_headers,
    ).status_code == 404
    assert client.get(
        '/api/v1/vos/automation-jobs?action_id=0',
        headers=owner_headers,
    ).status_code == 400

    summary = client.get('/api/v1/vos/summary', headers=owner_headers)
    assert 'automation_jobs' in summary.json['vos']['implemented_record_types']
    assert summary.json['vos']['automation_jobs']['total'] == 2
    assert summary.json['vos']['automation_jobs']['by_status'] == {
        'APPROVED': 1,
        'PROPOSED': 1,
    }
    operational = next(
        row for row in summary.json['vos']['record_operational_status']
        if row['record_type'] == 'automation_jobs'
    )
    assert operational['model_exists'] is True
    assert operational['read_endpoint_exists'] is True
    assert operational['write_path_exists'] is True

    with app.app_context():
        record = AutomationJobRecord.query.filter_by(action_id=action_id).first()
        record.event_type = 'TAMPERED'
        with pytest.raises(RuntimeError, match='append-only'):
            db.session.commit()
        db.session.rollback()

        action = db.session.get(UserAction, action_id)
        action.audit_trail = []
        db.session.commit()
        assert AutomationJobRecord.query.filter_by(action_id=action_id).count() == 2
        action.audit_trail = [*action.audit_trail, {
            'event': 'EXECUTING',
            'at': datetime.utcnow().isoformat(),
            'by': 'worker',
        }]
        action.approval_status = 'EXECUTING'
        db.session.commit()
        history = AutomationJobRecord.query.filter_by(action_id=action_id).order_by(
            AutomationJobRecord.event_sequence
        ).all()
        assert [row.event_sequence for row in history] == [1, 2, 3]
        assert history[-1].event_type == 'EXECUTING'


def test_automation_job_history_requires_authentication(client):
    response = client.get('/api/v1/vos/automation-jobs')
    assert response.status_code == 401


def test_automation_job_history_is_removed_with_its_source_action(app):
    owner_id, _headers = _user(app, 'automation-job-source-cascade')
    with app.app_context():
        action = UserAction(
            user_id=owner_id,
            action_type='DRAFT_ONLY_WORK',
            approval_status='PROPOSED',
            action_data={},
            audit_trail=[],
            proposed_at=datetime.utcnow(),
        )
        db.session.add(action)
        db.session.commit()
        action_id = action.id
        assert AutomationJobRecord.query.filter_by(action_id=action_id).count() == 1

        db.session.delete(action)
        db.session.commit()

        assert AutomationJobRecord.query.filter_by(action_id=action_id).count() == 0
