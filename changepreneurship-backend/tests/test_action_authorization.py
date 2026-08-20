import json
from datetime import datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.notification import Notification
from src.models.user_action import UserAction
from src.models.vos_records import (
    AssumptionRecord,
    ContactRecord,
    DecisionRecord,
    MetricRecord,
    OutreachRecord,
)
from src.services.vos_record_service import VentureOperatingRecordService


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


def _executed_action(username, action_data=None):
    token = f'{username}-token'
    user = _user(username, token)
    action = UserAction(
        user_id=user.id,
        action_type='VALIDATION_INTERVIEW',
        approval_status='EXECUTED',
        action_data=action_data,
        rationale='Customers will pay for the proposed workflow.',
    )
    db.session.add(action)
    db.session.commit()
    return user.id, action.id, token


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


def test_cancel_route_is_owner_scoped_and_stops_only_open_actions(app, client):
    with app.app_context():
        owner = _user('cancel-route-owner', 'cancel-route-owner-token')
        _user('cancel-route-other', 'cancel-route-other-token')
        proposed = UserAction(
            user_id=owner.id,
            action_type='SEND_OUTREACH',
            approval_status='PROPOSED',
        )
        executed = UserAction(
            user_id=owner.id,
            action_type='SEND_OUTREACH',
            approval_status='EXECUTED',
        )
        db.session.add_all([proposed, executed])
        db.session.commit()
        proposed_id, executed_id = proposed.id, executed.id

    assert client.post(
        f'/api/v1/actions/{proposed_id}/cancel',
        json={'reason': 'No longer needed'},
    ).status_code == 401
    assert client.post(
        f'/api/v1/actions/{proposed_id}/cancel',
        headers={'Authorization': 'Bearer cancel-route-other-token'},
        json={'reason': 'Not my action'},
    ).status_code == 400

    cancelled = client.post(
        f'/api/v1/actions/{proposed_id}/cancel',
        headers={'Authorization': 'Bearer cancel-route-owner-token'},
        json={'reason': 'No longer needed'},
    )
    rejected = client.post(
        f'/api/v1/actions/{executed_id}/cancel',
        headers={'Authorization': 'Bearer cancel-route-owner-token'},
        json={'reason': 'Too late'},
    )

    assert cancelled.status_code == 200
    assert cancelled.get_json()['action']['approval_status'] == 'CANCELLED'
    assert rejected.status_code == 400
    assert rejected.get_json()['error_code'] == 'ACTION_CANCELLATION_REJECTED'
    with app.app_context():
        proposed = db.session.get(UserAction, proposed_id)
        executed = db.session.get(UserAction, executed_id)
        assert proposed.approval_status == 'CANCELLED'
        assert proposed.audit_trail[-1]['event'] == 'CANCELLED'
        assert proposed.audit_trail[-1]['data']['reason'] == 'No longer needed'
        assert executed.approval_status == 'EXECUTED'


def test_outcome_rejects_non_string_evidence_type_before_mutation(app, client):
    with app.app_context():
        user_id, action_id, token = _executed_action('outcome-invalid-evidence')

    response = client.post(
        f'/api/v1/actions/{action_id}/outcome',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'outcome': {'result': 'SUCCESS'},
            'outcome_type': 'VALIDATED_ASSUMPTION',
            'evidence_type': {'invalid': 'object'},
        },
    )

    assert response.status_code == 400
    assert response.get_json()['error'] == 'evidence_type must be a string'
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == 'EXECUTED'
        assert action.outcome_recorded_at is None
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        assert AssumptionRecord.query.filter_by(user_id=user_id).count() == 0
        assert Notification.query.filter_by(user_id=user_id).count() == 0


def test_outcome_rejects_malformed_nested_follow_up_before_mutation(app, client):
    with app.app_context():
        user_id, action_id, token = _executed_action('outcome-invalid-follow-up')

    response = client.post(
        f'/api/v1/actions/{action_id}/outcome',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'outcome': {'result': 'SUCCESS'},
            'outcome_data': {'next_follow_up_at': {'invalid': 'object'}},
            'outcome_type': 'SENT',
        },
    )

    assert response.status_code == 400
    assert response.get_json()['error'] == 'next_follow_up_at must be a string'
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == 'EXECUTED'
        assert action.outcome_recorded_at is None
        assert OutreachRecord.query.filter_by(user_id=user_id).count() == 0
        assert Notification.query.filter_by(user_id=user_id).count() == 0


@pytest.mark.parametrize(
    ('action_data', 'outcome_type', 'expected_status', 'expected_contact'),
    (
        ('legacy-string', 'SENT', 'SENT', None),
        (
            {
                'recipient_name': {'legacy': 'value'},
                'recipient_email': ['legacy@example.com'],
                'target_name': '  Legacy Contact  ',
                'target_email': '  fallback@example.com  ',
            },
            'REPLIED',
            'REPLIED_POSITIVE',
            ('Legacy Contact', 'fallback@example.com'),
        ),
    ),
)
def test_outreach_outcome_tolerates_legacy_recipient_payloads(
    app,
    client,
    action_data,
    outcome_type,
    expected_status,
    expected_contact,
):
    username = f'outcome-legacy-{outcome_type.lower()}'
    with app.app_context():
        user_id, action_id, token = _executed_action(username, action_data)

    response = client.post(
        f'/api/v1/actions/{action_id}/outcome',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'outcome': {'result': 'SUCCESS'},
            'outcome_type': outcome_type,
        },
    )

    assert response.status_code == 200
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        outreach = OutreachRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action_id,
        ).one()
        contacts = ContactRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action_id,
        ).all()

        assert action.approval_status == 'OUTCOME_RECORDED'
        assert outreach.status == expected_status
        assert (
            [(contact.name, contact.email) for contact in contacts]
            == ([] if expected_contact is None else [expected_contact])
        )
        assert Notification.query.filter_by(user_id=user_id).count() == 1


def test_outcome_evidence_failure_rolls_back_action(app, client, monkeypatch):
    import src.models.ecosystem as ecosystem_models

    with app.app_context():
        user_id, action_id, token = _executed_action('outcome-evidence-failure')

    class FailingEvidenceLedgerEntry:
        def __init__(self, **_kwargs):
            raise RuntimeError('forced evidence failure')

    monkeypatch.setattr(
        ecosystem_models,
        'EvidenceLedgerEntry',
        FailingEvidenceLedgerEntry,
    )
    response = client.post(
        f'/api/v1/actions/{action_id}/outcome',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'outcome': {'result': 'SUCCESS'},
            'outcome_type': 'VALIDATED_ASSUMPTION',
        },
    )

    assert response.status_code == 500
    assert response.get_json()['error_code'] == 'ACTION_OUTCOME_PERSISTENCE_FAILED'
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == 'EXECUTED'
        assert action.outcome_recorded_at is None
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        assert AssumptionRecord.query.filter_by(user_id=user_id).count() == 0
        assert Notification.query.filter_by(user_id=user_id).count() == 0


def test_outcome_projection_failure_rolls_back_action_and_evidence(
    app,
    client,
    monkeypatch,
):
    with app.app_context():
        user_id, action_id, token = _executed_action('outcome-projection-failure')

    def fail_projection(*_args, **_kwargs):
        raise RuntimeError('forced projection failure')

    monkeypatch.setattr(
        VentureOperatingRecordService,
        'record_decision_from_outcome',
        fail_projection,
    )
    response = client.post(
        f'/api/v1/actions/{action_id}/outcome',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'outcome': {'result': 'SUCCESS'},
            'outcome_type': 'VALIDATED_ASSUMPTION',
        },
    )

    assert response.status_code == 500
    assert response.get_json()['error_code'] == 'ACTION_OUTCOME_PERSISTENCE_FAILED'
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == 'EXECUTED'
        assert action.outcome_recorded_at is None
        assert EvidenceLedgerEntry.query.filter_by(user_id=user_id).count() == 0
        assert AssumptionRecord.query.filter_by(user_id=user_id).count() == 0
        assert DecisionRecord.query.filter_by(user_id=user_id).count() == 0
        assert MetricRecord.query.filter_by(user_id=user_id).count() == 0
        assert Notification.query.filter_by(user_id=user_id).count() == 0


def test_successful_outcome_persists_evidence_and_provenance_together(app, client):
    with app.app_context():
        user_id, action_id, token = _executed_action('outcome-atomic-success')

    response = client.post(
        f'/api/v1/actions/{action_id}/outcome',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'outcome': {'result': 'SUCCESS'},
            'outcome_data': {
                'next_follow_up_at': '  2026-08-02T10:30:00Z  ',
            },
            'outcome_type': 'VALIDATED_ASSUMPTION',
            'outcome_summary': 'Three customers confirmed the problem.',
        },
    )

    assert response.status_code == 200
    evidence_id = response.get_json()['evidence_created']['id']
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        evidence = db.session.get(EvidenceLedgerEntry, evidence_id)
        assumption = AssumptionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action_id,
        ).one()
        decision = DecisionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action_id,
        ).one()
        metric = MetricRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action_id,
        ).one()

        assert action.approval_status == 'OUTCOME_RECORDED'
        assert action.outcome_data == {
            'next_follow_up_at': '2026-08-02T10:30:00Z',
        }
        assert evidence.source_action_id == action_id
        assert evidence.stale_at is not None
        assert evidence.stale_at > datetime.utcnow()
        assert assumption.provenance == 'EVIDENCE'
        assert assumption.status == 'VALIDATED'
        assert assumption.evidence_ids == [evidence_id]
        assert decision.evidence_ids == [evidence_id]
        assert metric.source_evidence_id == evidence_id
        notifications = Notification.query.filter_by(user_id=user_id).all()
        assert len(notifications) == 1
        assert notifications[0].kind == 'ACTION_OUTCOME_RECORDED'
        assert notifications[0].data['action_id'] == action_id


def test_weak_positive_signal_does_not_persist_validation_decision(app, client):
    with app.app_context():
        user_id, action_id, token = _executed_action('weak-positive-signal')

    response = client.post(
        f'/api/v1/actions/{action_id}/outcome',
        headers={'Authorization': f'Bearer {token}'},
        json={
            'outcome': {'result': 'SUCCESS'},
            'outcome_type': 'VALIDATION_SIGNAL_POSITIVE',
            'outcome_summary': 'One founder expressed interest.',
            'evidence_strength': 'BELIEF',
        },
    )

    assert response.status_code == 200
    evidence_id = response.get_json()['evidence_created']['id']
    with app.app_context():
        evidence = db.session.get(EvidenceLedgerEntry, evidence_id)
        assumption = AssumptionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action_id,
        ).one()

        assert evidence.strength == 'BELIEF'
        assert assumption.status == 'TESTED'
        assert assumption.provenance == 'EVIDENCE'
        assert assumption.evidence_ids == [evidence_id]
        assert DecisionRecord.query.filter_by(
            user_id=user_id,
            source_action_id=action_id,
        ).count() == 0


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
