"""Persisted synthetic action attribution; executor spies never contact a provider."""
from datetime import UTC, datetime, timedelta, timezone

import pytest

from src.models.assessment import User, UserSession, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.user_action import UserAction
from src.models.mvp_logic import UserFitAssessment
from src.models.venture import Venture
from src.models.venture_record import VentureRecord
from src.models.vos_records import (
    ApprovalRecord, AssumptionRecord, ContactRecord, DecisionRecord,
    DocumentRecord, IntegrationRecord, MetricRecord, OpportunityRecord,
    OutreachRecord, RelationshipRecord, TaskRecord, VersionRecord,
)
from src.services.action_execution_policy import ActionExecutionPolicyService
from src.services.sandbox_webhook_executor import SandboxWebhookExecutor
from src.services.user_action_service import UserActionService
from src.services.venture_state_service import VentureStateService
from src.services.action_venture_binding import ActionVentureBinding, ActionVentureBindingError
from src.utils.action_loop import create_phase_action


def _scope():
    owner = User(username='binding-owner', email='owner@example.test', password_hash='hashed')
    other = User(username='binding-other', email='other@example.test', password_hash='hashed')
    db.session.add_all([owner, other])
    db.session.flush()
    db.session.add(UserSession(user_id=owner.id, session_token='binding-test-token',
        expires_at=datetime.now(UTC) + timedelta(hours=1)))
    db.session.add_all([
        VentureRecord(id=11, user_id=owner.id, is_active=False, idea_raw='Earlier idea'),
        VentureRecord(id=22, user_id=owner.id, idea_raw='New active idea'),
        VentureRecord(id=33, user_id=other.id, idea_raw='Foreign idea'),
    ])
    db.session.flush()
    db.session.add(Venture(id=101, user_id=owner.id, venture_record_id=11))
    db.session.commit()
    return owner.id, {'Authorization': 'Bearer binding-test-token'}


@pytest.mark.parametrize('deadline,expected', [
    (None, None),
    (datetime(2026, 10, 23, 12, 30), '2026-10-23T12:30:00+00:00'),
    (datetime(2026, 10, 23, 14, 30, tzinfo=timezone(timedelta(hours=2))), '2026-10-23T12:30:00+00:00'),
])
def test_action_review_deadline_is_public_utc_without_rewriting_history(app, deadline, expected):
    with app.app_context():
        action = UserAction(user_id=1, action_type='DRAFT_DOCUMENT',
            approval_status='PROPOSED', action_data={}, audit_trail=[], expires_at=deadline)
        before = (action.expires_at, action.approval_status, list(action.audit_trail))
        assert action.to_dict()['expires_at'] == expected
        assert (action.expires_at, action.approval_status, action.audit_trail) == before


def _raw_action(owner, data, *, status='EXECUTED', action_type='VALIDATE_PHASE'):
    action = UserAction(user_id=owner, action_type=action_type, action_data=data,
        approval_status=status, rationale='Investigate customer needs',
        content_hash=UserAction.compute_content_hash(action_type, data))
    db.session.add(action)
    db.session.commit()
    return action


@pytest.mark.parametrize('deadline', [None, datetime(2026, 10, 23, 12, 30)])
def test_action_review_deadline_reaches_authenticated_collections_without_mutation(app, client, deadline):
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        action.expires_at = deadline
        db.session.commit()
        action_id, before = action.id, action.to_dict()
    expected = '2026-10-23T12:30:00+00:00' if deadline else None
    for route, key in [('/api/v1/actions/pending', 'pending'), ('/api/v1/actions/history', 'history')]:
        response = client.get(route, headers=headers)
        assert response.status_code == 200
        row = next(row for row in response.get_json()[key] if row['id'] == action_id)
        assert row['expires_at'] == expected
        assert row['approval_status'] == 'PROPOSED'
    with app.app_context():
        assert db.session.get(UserAction, action_id).to_dict() == before


def _state(record_id):
    return {'venture_id': record_id, 'source_version': {'inputs_hash': 'same-inputs'},
        'next_required_action': {'type': 'CONTINUE_PHASE', 'phase_id': '2', 'message': 'Continue'}}


def _historical_task(owner, action, venture_id, *, status='PROPOSED'):
    row = TaskRecord(user_id=owner, source_action_id=action.id, venture_id=venture_id,
        title='Retained historical task', status=status)
    db.session.add(row)
    db.session.commit()
    return row.id


@pytest.mark.parametrize('action_status,task_status', [
    ('PROPOSED', 'PROPOSED'), ('APPROVED', 'APPROVED'),
    ('MANUAL_SEND_REQUIRED', 'IN_PROGRESS'), ('EXECUTED', 'COMPLETED'),
    ('OUTCOME_RECORDED', 'COMPLETED'), ('FAILED', 'BLOCKED'),
])
def test_exact_proposal_retry_does_not_duplicate_or_reset_task(app, client, action_status, task_status):
    with app.app_context():
        _owner, headers = _scope()
    payload = {'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}}
    first = client.post('/api/v1/actions/propose', headers=headers, json=payload)
    assert first.status_code == 201
    action_id = first.get_json()['action']['id']
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        action.approval_status = action_status
        if action_status == 'FAILED':
            action.result_data = {'delivery_status': 'AMBIGUOUS', 'requires_manual_resolution': True}
        task = TaskRecord.query.filter_by(source_action_id=action_id).one()
        task.status = task_status
        db.session.commit()
        task_id, before = task.id, task.to_dict()
    for _ in range(2):
        retry = client.post('/api/v1/actions/propose', headers=headers, json=payload)
        assert retry.status_code == 200
        assert retry.get_json()['action']['id'] == action_id
    with app.app_context():
        assert UserAction.query.count() == 1
        assert TaskRecord.query.filter_by(source_action_id=action_id).count() == 1
        assert db.session.get(TaskRecord, task_id).to_dict() == before
        assert db.session.get(UserAction, action_id).approval_status == action_status


@pytest.mark.parametrize('status', ['PROPOSED', 'REVIEWED'])
@pytest.mark.parametrize('obsolete', ['expired', 'stale_flag'])
def test_obsolete_proposal_cannot_gain_owner_approval_before_background_sweep(app, client, status, obsolete):
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status=status)
        if obsolete == 'expired':
            action.expires_at = datetime(2000, 1, 1)
        else:
            action.is_stale = True
        db.session.commit()
        action_id, before = action.id, action.to_dict()
    response = client.post(f'/api/v1/actions/{action_id}/approve', headers=headers)
    assert response.status_code == 400
    assert response.get_json()['error_code'] == 'ACTION_APPROVAL_REJECTED'
    with app.app_context():
        assert db.session.get(UserAction, action_id).to_dict() == before
        assert ApprovalRecord.query.filter_by(source_action_id=action_id).count() == 0


@pytest.mark.parametrize('status', ['PROPOSED', 'REVIEWED'])
@pytest.mark.parametrize('obsolete', ['expired', 'stale_flag'])
def test_obsolete_proposal_cannot_gain_workspace_approval_but_can_be_rejected(app, status, obsolete):
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status=status)
        if obsolete == 'expired':
            action.expires_at = datetime(2000, 1, 1)
        else:
            action.is_stale = True
        db.session.commit()
        before = action.to_dict()
        kwargs = dict(reason='Synthetic review', workspace_id=1,
            reviewer_role='REVIEWER', actor='synthetic-reviewer')
        assert UserActionService.apply_workspace_review_decision(action, decision='approve', **kwargs) is False
        assert action.to_dict() == before
        assert UserActionService.apply_workspace_review_decision(action, decision='reject', **kwargs) is True
        assert action.approval_status == 'CANCELLED'


@pytest.mark.parametrize('status', ['PROPOSED', 'REVIEWED'])
@pytest.mark.parametrize('obsolete', ['expired', 'stale_flag'])
def test_missing_obsolete_proposal_task_is_blocked_without_rewriting_source(app, status, obsolete):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status=status)
        if obsolete == 'expired':
            action.expires_at = datetime(2000, 1, 1)
        else:
            action.is_stale = True
        db.session.commit()
        action_id, before = action.id, action.to_dict()
        VentureOperatingRecordService().record_action_proposed(owner, 11, action)
        assert TaskRecord.query.filter_by(source_action_id=action_id).one().status == 'BLOCKED'
        assert db.session.get(UserAction, action_id).to_dict() == before


@pytest.mark.parametrize('status', ['PROPOSED', 'REVIEWED'])
@pytest.mark.parametrize('deadline', [None, 'future'])
def test_current_or_undated_legacy_proposal_remains_approvable(app, client, status, deadline):
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status=status)
        action.expires_at = datetime.now(UTC) + timedelta(days=1) if deadline else None
        db.session.commit()
        action_id = action.id
    assert client.post(f'/api/v1/actions/{action_id}/approve', headers=headers).status_code == 200
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'APPROVED'


@pytest.mark.parametrize('offset', [None, UTC, timezone(timedelta(hours=2))])
@pytest.mark.parametrize('remaining_us,expected', [(-1, True), (0, True), (1, False)])
def test_proposal_review_deadline_exact_boundary_and_timezone(offset, remaining_us, expected):
    from types import SimpleNamespace
    observed = datetime(2020, 1, 2, tzinfo=UTC)
    deadline = observed + timedelta(microseconds=remaining_us)
    deadline = deadline.astimezone(offset) if offset is not None else deadline.replace(tzinfo=None)
    action = SimpleNamespace(approval_status='PROPOSED', is_stale=False, expires_at=deadline)
    assert UserActionService.pending_proposal_needs_refresh(action, now=observed) is expected
    assert UserActionService.pending_proposal_needs_refresh(action, now=observed.replace(tzinfo=None)) is expected


@pytest.mark.parametrize('review_path', ['owner', 'workspace'])
@pytest.mark.parametrize('action_type', ['VALIDATE_PHASE', 'SEND_OUTREACH'])
def test_proposal_expiring_during_payload_validation_cannot_be_approved(app, monkeypatch, review_path, action_type):
    import src.services.user_action_service as service_module
    deadline = datetime(2020, 1, 2, tzinfo=UTC)
    clock = [deadline - timedelta(microseconds=1)]

    class ApprovalClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock[0].astimezone(tz) if tz else clock[0].replace(tzinfo=None)

        @classmethod
        def utcnow(cls):
            return clock[0].replace(tzinfo=None)

    with app.app_context():
        owner, _headers = _scope()
        payload = {'venture_id': 11}
        if action_type == 'SEND_OUTREACH':
            payload.update(recipient_email='review@example.test', subject='Synthetic review request',
                message_body='Please review this synthetic request.')
        action = _raw_action(owner, payload, status='PROPOSED', action_type=action_type)
        action.expires_at = deadline.replace(tzinfo=None)
        db.session.commit()
        before = action.to_dict()
        original = UserActionService.acknowledge_email_payload

        def delayed_payload_validation(*args, **kwargs):
            result = original(*args, **kwargs)
            clock[0] = deadline + timedelta(microseconds=1)
            return result

        monkeypatch.setattr(service_module, 'datetime', ApprovalClock)
        monkeypatch.setattr(UserActionService, 'acknowledge_email_payload', staticmethod(delayed_payload_validation))
        if review_path == 'owner':
            with pytest.raises(ValueError):
                UserActionService().approve_action(action.id, owner,
                    acknowledged_content_hash=action.content_hash)
        else:
            assert UserActionService.apply_workspace_review_decision(action, decision='approve',
                reason='Synthetic review', workspace_id=1, reviewer_role='REVIEWER',
                actor='synthetic-reviewer', acknowledged_content_hash=action.content_hash) is False
        assert clock[0] > deadline  # real acknowledgement validation completed
        assert action.to_dict() == before


def test_original_proposal_deadline_does_not_expire_approved_manual_execution(app, client):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        UserActionService().approve_action(action.id, owner)
        action.expires_at = datetime(2000, 1, 1)
        db.session.commit()
        action_id = action.id
        VentureOperatingRecordService().record_action_proposed(owner, 11, action)
        assert TaskRecord.query.filter_by(source_action_id=action_id).one().status == 'APPROVED'
    assert client.post(f'/api/v1/actions/{action_id}/execute', headers=headers).status_code == 200
    assert client.post(f'/api/v1/actions/{action_id}/confirm-manual-execution', headers=headers,
        json={'confirmation': True}).status_code == 200
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.approval_status == 'EXECUTED'
        assert TaskRecord.query.filter_by(source_action_id=action_id).one().status == 'COMPLETED'
        assert action.expires_at == datetime(2000, 1, 1)


@pytest.mark.parametrize('status', ['PROPOSED', 'REVIEWED'])
def test_expired_pending_proposal_can_be_renewed_without_rewriting_history(app, client, status):
    with app.app_context():
        owner, headers = _scope()
        old = _raw_action(owner, {'venture_id': 11}, status=status)
        old.expires_at = datetime(2000, 1, 1)
        db.session.commit()
        old_id, before = old.id, old.to_dict()
    payload = {'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}}
    renewed = client.post('/api/v1/actions/propose', headers=headers, json=payload)
    assert renewed.status_code == 201
    new_id = renewed.get_json()['action']['id']
    assert new_id != old_id
    assert client.post('/api/v1/actions/propose', headers=headers, json=payload).get_json()['action']['id'] == new_id
    assert client.post(f'/api/v1/actions/{old_id}/approve', headers=headers).status_code == 400
    assert client.post(f'/api/v1/actions/{new_id}/approve', headers=headers).status_code == 200
    with app.app_context():
        assert UserAction.query.count() == 2
        assert db.session.get(UserAction, old_id).to_dict() == before
        assert db.session.get(UserAction, new_id).expires_at > datetime.now(UTC).replace(tzinfo=None)


@pytest.mark.parametrize('status', ['APPROVED', 'EXECUTING', 'MANUAL_SEND_REQUIRED'])
def test_old_review_deadline_does_not_create_another_active_execution(app, client, status):
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status=status)
        action.expires_at = datetime(2000, 1, 1)
        db.session.commit()
        action_id = action.id
    response = client.post('/api/v1/actions/propose', headers=headers,
        json={'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}})
    assert response.status_code == 200
    assert response.get_json()['action']['id'] == action_id
    with app.app_context():
        assert UserAction.query.count() == 1


def test_expired_pending_proposal_cannot_hide_unresolved_ambiguous_delivery(app, client):
    with app.app_context():
        owner, headers = _scope()
        failed = _raw_action(owner, {'venture_id': 11}, status='FAILED')
        failed.result_data = {'delivery_status': 'AMBIGUOUS', 'requires_manual_resolution': True}
        db.session.commit()
        failed_id = failed.id
        pending = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        pending.expires_at = datetime(2000, 1, 1)
        db.session.commit()
    response = client.post('/api/v1/actions/propose', headers=headers,
        json={'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}})
    assert response.status_code == 200
    assert response.get_json()['action']['id'] == failed_id
    with app.app_context():
        assert UserAction.query.count() == 2


@pytest.mark.parametrize('writer', ['state_sync', 'phase_loop'])
def test_new_canonical_writers_record_existing_pending_review_deadline(app, client, monkeypatch, writer):
    with app.app_context():
        owner, headers = _scope()
    instant = datetime(2026, 10, 23, 12, 0, tzinfo=UTC)

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return instant.astimezone(tz) if tz is not None else instant.replace(tzinfo=None)

        @classmethod
        def utcnow(cls):
            return instant.replace(tzinfo=None)

    monkeypatch.setattr('src.services.user_action_service.datetime', FixedClock)
    monkeypatch.setattr('src.utils.action_loop.datetime', FixedClock)
    if writer == 'state_sync':
        monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
        response = client.post('/api/v1/actions/sync-from-state', headers=headers)
        assert response.status_code == 201
        action_id = response.get_json()['action']['id']
    else:
        with app.app_context():
            action = create_phase_action(owner, 3, True, extra_data={'venture_id': 11}, db=db)
            action_id = action.id
            db.session.commit()
    with app.app_context():
        action = db.session.get(UserAction, action_id)
        assert action.expires_at is not None
        assert action.expires_at == instant.replace(tzinfo=None) + timedelta(hours=72)


@pytest.mark.parametrize('old_state', ['expired_pending', 'explicit_stale'])
def test_state_sync_renews_same_version_obsolete_proposal_once(app, client, monkeypatch, old_state):
    with app.app_context():
        _owner, headers = _scope()
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    with app.app_context():
        old = db.session.get(UserAction, first['id'])
        old.expires_at = datetime(2000, 1, 1) if old_state == 'expired_pending' else None
        old.approval_status = 'PROPOSED' if old_state == 'expired_pending' else 'STALE'
        old.is_stale = False
        db.session.commit()
        old_data, old_version = dict(old.action_data), old.source_version
    renewed = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert renewed.status_code == 201
    new_id = renewed.get_json()['action']['id']
    assert new_id != first['id']
    assert client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']['id'] == new_id
    with app.app_context():
        old = db.session.get(UserAction, first['id'])
        assert old.approval_status == 'STALE'
        assert old.action_data == old_data
        assert old.source_version == old_version
        assert old.is_stale is False  # review expiry is not changed source input
        fresh = db.session.get(UserAction, new_id)
        assert fresh.expires_at > datetime.now(UTC).replace(tzinfo=None)
        assert UserAction.query.count() == 2


@pytest.mark.parametrize('obsolete', ['expired', 'stale_flag'])
def test_journey_renewal_does_not_return_obsolete_pending_action(app, obsolete):
    from types import SimpleNamespace
    from src.services.mvp_journey_orchestrator import MVPJourneyOrchestrator
    with app.app_context():
        owner, _headers = _scope()
        data = {'venture_id': 11, 'mvp_venture_id': 101, 'recommended_action_payload': {}}
        old = _raw_action(owner, data, status='PROPOSED')
        if obsolete == 'expired':
            old.expires_at = datetime(2000, 1, 1)
        else:
            old.is_stale = True
        db.session.commit()
        before = old.to_dict()
        decision = SimpleNamespace(next_action_type='VALIDATE_PHASE', recommended_action_payload={},
            explanation='Synthetic next step', recommended_action_title='Review next step', phase=2)
        fresh = MVPJourneyOrchestrator()._get_or_create_current_action(
            user_id=owner, venture_id=101, decision=decision, existing_action=old)
        assert fresh.id != old.id
        assert fresh.approval_status == 'PROPOSED'
        assert fresh.expires_at > datetime.now(UTC).replace(tzinfo=None)
        assert old.to_dict() == before


@pytest.mark.parametrize('entry', ['proposal', 'state_sync'])
@pytest.mark.parametrize('pending_status', ['PROPOSED', 'REVIEWED'])
def test_renewal_cannot_drop_an_expired_workspace_review_gate(app, client, monkeypatch, entry, pending_status):
    with app.app_context():
        owner, headers = _scope()
    response = client.post('/api/v1/workspaces', headers=headers, json={'name': 'Preserved review gate'})
    assert response.status_code == 201
    workspace_id = response.get_json()['workspace']['id']
    if entry == 'state_sync':
        monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
        first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
        old_id = first['id']
    else:
        with app.app_context():
            old_id = _raw_action(owner, {'venture_id': 11}, status='PROPOSED').id
    with app.app_context():
        old = db.session.get(UserAction, old_id)
        old.approval_status = pending_status
        old.workspace_id = workspace_id
        old.expires_at = datetime(2000, 1, 1)
        db.session.commit()
        before = old.to_dict()
    if entry == 'state_sync':
        renewed = client.post('/api/v1/actions/sync-from-state', headers=headers)
    else:
        renewed = client.post('/api/v1/actions/propose', headers=headers,
            json={'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}})
    assert renewed.status_code == 200
    assert renewed.get_json()['action']['id'] == old_id
    assert renewed.get_json()['renewal_blocked'] == 'WORKSPACE_REVIEW_REQUIRED'
    assert client.post(f'/api/v1/actions/{old_id}/approve', headers=headers).status_code == 400
    with app.app_context():
        assert UserAction.query.count() == 1
        assert db.session.get(UserAction, old_id).to_dict() == before


@pytest.mark.parametrize('entry', ['proposal', 'state_sync', 'journey'])
def test_mixed_pending_history_cannot_hide_an_older_workspace_hold(app, client, monkeypatch, entry):
    from types import SimpleNamespace
    from src.services.mvp_journey_orchestrator import MVPJourneyOrchestrator
    with app.app_context():
        owner, headers = _scope()
    workspace_id = client.post('/api/v1/workspaces', headers=headers,
        json={'name': 'Older review requirement'}).get_json()['workspace']['id']
    if entry == 'state_sync':
        monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
        old_id = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']['id']
    else:
        with app.app_context():
            data = {'venture_id': 11}
            if entry == 'journey':
                data.update(mvp_venture_id=101, recommended_action_payload={})
            old_id = _raw_action(owner, data, status='PROPOSED').id
    with app.app_context():
        old = db.session.get(UserAction, old_id)
        old.workspace_id = workspace_id
        old.approval_status = 'REVIEWED'
        old.expires_at = datetime(2000, 1, 1)
        db.session.commit()
        personal = _raw_action(owner, dict(old.action_data), status='PROPOSED', action_type=old.action_type)
        personal.phase_id, personal.source_version = old.phase_id, old.source_version
        db.session.commit()
        personal_id = personal.id
        before = {row.id: row.to_dict() for row in (old, personal)}
    if entry == 'journey':
        with app.app_context():
            decision = SimpleNamespace(next_action_type='VALIDATE_PHASE', recommended_action_payload={},
                explanation='Synthetic next step', recommended_action_title='Review next step', phase=2)
            result = MVPJourneyOrchestrator()._get_or_create_current_action(user_id=owner,
                venture_id=101, decision=decision, existing_action=db.session.get(UserAction, personal_id))
            assert result.id == old_id
    else:
        if entry == 'state_sync':
            result = client.post('/api/v1/actions/sync-from-state', headers=headers)
        else:
            result = client.post('/api/v1/actions/propose', headers=headers,
                json={'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}})
        assert result.status_code == 200
        assert result.get_json()['action']['id'] == old_id
        assert result.get_json()['renewal_blocked'] == 'WORKSPACE_REVIEW_REQUIRED'
    with app.app_context():
        assert UserAction.query.count() == 2
        assert {row_id: db.session.get(UserAction, row_id).to_dict() for row_id in before} == before


@pytest.mark.parametrize('workspace_status', ['PROPOSED', 'REVIEWED'])
def test_owner_cannot_approve_personal_duplicate_of_pending_workspace_work(app, client, workspace_status):
    with app.app_context():
        owner, headers = _scope()
    workspace_id = client.post('/api/v1/workspaces', headers=headers,
        json={'name': 'Preserved older approval scope'}).get_json()['workspace']['id']
    with app.app_context():
        old = _raw_action(owner, {'venture_id': 11}, status=workspace_status)
        old.workspace_id = workspace_id
        old.expires_at = datetime(2000, 1, 1)
        db.session.commit()
        personal = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        personal_id = personal.id
        before = {row.id: row.to_dict() for row in (old, personal)}
    response = client.post(f'/api/v1/actions/{personal_id}/approve', headers=headers)
    assert response.status_code == 400
    with app.app_context():
        assert {row_id: db.session.get(UserAction, row_id).to_dict() for row_id in before} == before


@pytest.mark.parametrize('workspace_scope', ['invalid', 'different_owned_venture'])
@pytest.mark.parametrize('status', ['REVIEWED', 'APPROVED'])
@pytest.mark.parametrize('workspace_scoped', [False, True])
def test_state_sync_resolves_workspace_scope_before_creating_personal_work(app, client, monkeypatch, workspace_scope, status, workspace_scoped):
    with app.app_context():
        _owner, headers = _scope()
    workspace_id = client.post('/api/v1/workspaces', headers=headers,
        json={'name': 'Retained scope review'}).get_json()['workspace']['id']
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    with app.app_context():
        old = db.session.get(UserAction, first['id'])
        old.workspace_id = workspace_id if workspace_scoped else None
        old.approval_status = status
        old.action_data = {**old.action_data, 'venture_id': True if workspace_scope == 'invalid' else 22}
        old.content_hash = UserAction.compute_content_hash(old.action_type, old.action_data)
        db.session.commit()
        before = old.to_dict()
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == (409 if workspace_scope == 'invalid' else 201)
    with app.app_context():
        assert db.session.get(UserAction, first['id']).to_dict() == before
        assert UserAction.query.count() == (1 if workspace_scope == 'invalid' else 2)
        if workspace_scope != 'invalid':
            fresh = db.session.get(UserAction, response.get_json()['action']['id'])
            assert fresh.workspace_id is None
            assert fresh.action_data['venture_id'] == 11


@pytest.mark.parametrize('status', ['PROPOSED', 'APPROVED', 'MANUAL_SEND_REQUIRED', 'EXECUTING', 'QUEUED'])
@pytest.mark.parametrize('workspace_scoped', [False, True])
def test_state_sync_preserves_other_venture_action_in_every_scope(app, client, monkeypatch, status, workspace_scoped):
    with app.app_context():
        _owner, headers = _scope()
    workspace_id = client.post('/api/v1/workspaces', headers=headers,
        json={'name': 'Other venture retained work'}).get_json()['workspace']['id'] if workspace_scoped else None
    selected = [22]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(selected[0]))
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    with app.app_context():
        old = db.session.get(UserAction, first['id'])
        old.workspace_id, old.approval_status = workspace_id, status
        db.session.commit()
        before = old.to_dict()
    selected[0] = 11
    second = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert second.status_code == 201
    assert second.get_json()['stale_replaced'] is False
    new_id = second.get_json()['action']['id']
    assert new_id != first['id']
    assert client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']['id'] == new_id
    with app.app_context():
        assert db.session.get(UserAction, first['id']).to_dict() == before
        assert UserAction.query.count() == 2
    # Returning to the first venture must reuse its own action, not retire the
    # newer other-venture row or manufacture a third action.
    selected[0] = 22
    again = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert again.status_code == 200
    assert again.get_json()['action']['id'] == first['id']
    with app.app_context():
        assert db.session.get(UserAction, first['id']).to_dict() == before
        assert UserAction.query.count() == 2


@pytest.mark.parametrize('status', ['EXECUTING', 'MANUAL_SEND_REQUIRED', 'APPROVED', 'QUEUED'])
@pytest.mark.parametrize('newer_pending', [False, True])
def test_state_sync_does_not_replace_started_work_when_inputs_change(app, client, monkeypatch, status, newer_pending):
    with app.app_context():
        _owner, headers = _scope()
    state = [_state(11)]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: state[0])
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    with app.app_context():
        old = db.session.get(UserAction, first['id'])
        old.approval_status = status
        old.approved_at = datetime.now(UTC).replace(tzinfo=None)
        old.queued_at = datetime.now(UTC).replace(tzinfo=None) if status in {'APPROVED', 'QUEUED'} else None
        old.execution_started_at = datetime.now(UTC).replace(tzinfo=None)
        old.result_data = {'artifact_type': 'MANUAL_EXECUTION_REQUIRED' if status == 'MANUAL_SEND_REQUIRED'
            else 'ACTION_EXECUTION_IN_PROGRESS'}
        db.session.commit()
        before = old.to_dict()
        if newer_pending:
            duplicate = _raw_action(old.user_id, dict(old.action_data), status='PROPOSED', action_type=old.action_type)
            duplicate.phase_id, duplicate.source_version = old.phase_id, old.source_version
            db.session.commit()
            duplicate_id, duplicate_before = duplicate.id, duplicate.to_dict()
    state[0] = {**_state(11), 'source_version': {'inputs_hash': 'changed-after-work-started'}}
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 200
    assert response.get_json()['action']['id'] == first['id']
    assert response.get_json()['created'] is False
    assert response.get_json()['stale_replaced'] is False
    assert response.get_json()['renewal_blocked'] == 'ACTION_RESOLUTION_REQUIRED'
    assert response.get_json()['source_refresh_required'] is True
    with app.app_context():
        assert UserAction.query.count() == (2 if newer_pending else 1)
        assert db.session.get(UserAction, first['id']).to_dict() == before
        if newer_pending:
            assert db.session.get(UserAction, duplicate_id).to_dict() == duplicate_before


@pytest.mark.parametrize('inputs_changed', [False, True])
def test_state_sync_preserves_real_manual_confirmation_after_input_change(app, client, monkeypatch, inputs_changed):
    with app.app_context():
        _owner, headers = _scope()
    state = [_state(11)]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: state[0])
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    action_id = first['id']
    assert client.post(f'/api/v1/actions/{action_id}/approve', headers=headers).status_code == 200
    manual = client.post(f'/api/v1/actions/{action_id}/execute', headers=headers)
    assert manual.status_code == 200
    assert manual.get_json()['action']['approval_status'] == 'MANUAL_SEND_REQUIRED'
    if inputs_changed:
        state[0] = {**_state(11), 'source_version': {'inputs_hash': 'changed-during-manual-work'}}
    client.post('/api/v1/actions/sync-from-state', headers=headers)
    confirmed = client.post(f'/api/v1/actions/{action_id}/confirm-manual-execution', headers=headers,
        json={'confirmation': True, 'notes': 'Synthetic manual work completed'})
    assert confirmed.status_code == 200
    assert confirmed.get_json()['action']['approval_status'] == 'EXECUTED'
    assert confirmed.get_json()['action']['action_data'] == first['action_data']
    assert confirmed.get_json()['action']['source_version'] == first['source_version']
    with app.app_context():
        assert UserAction.query.count() == 1


def test_state_sync_still_refreshes_approval_without_execution_request(app, client, monkeypatch):
    with app.app_context():
        _owner, headers = _scope()
    state = [_state(11)]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: state[0])
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    assert client.post(f"/api/v1/actions/{first['id']}/approve", headers=headers).status_code == 200
    state[0] = {**_state(11), 'source_version': {'inputs_hash': 'changed-before-execution-request'}}
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 201
    assert response.get_json()['action']['id'] != first['id']
    with app.app_context():
        old = db.session.get(UserAction, first['id'])
        assert old.queued_at is None
        assert old.approval_status == 'STALE'
        assert old.is_stale is True
        assert UserAction.query.count() == 2
    denied = client.post(f"/api/v1/actions/{first['id']}/execute", headers=headers)
    assert denied.status_code == 409
    assert denied.get_json()['error_code'] == 'ACTION_STALE'


@pytest.mark.parametrize('changed_payload', [False, True])
@pytest.mark.parametrize('newer_pending', [False, True])
def test_state_sync_respects_exact_ambiguous_delivery_identity(app, client, monkeypatch, changed_payload, newer_pending):
    with app.app_context():
        _owner, headers = _scope()
    state = [_state(11)]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: state[0])
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    with app.app_context():
        old = db.session.get(UserAction, first['id'])
        old.approval_status = 'FAILED'
        old.result_data = {'delivery_status': 'AMBIGUOUS', 'requires_manual_resolution': True}
        db.session.commit()
        before = old.to_dict()
        if newer_pending:
            duplicate = _raw_action(old.user_id, dict(old.action_data), status='PROPOSED', action_type=old.action_type)
            duplicate.phase_id, duplicate.source_version = old.phase_id, old.source_version
            db.session.commit()
            duplicate_id, duplicate_before = duplicate.id, duplicate.to_dict()
    state[0] = {**_state(11), 'source_version': {'inputs_hash': 'changed-after-uncertain-result'}}
    if changed_payload:
        state[0]['next_required_action'] = {**state[0]['next_required_action'], 'message': 'Different scoped work'}
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == (201 if changed_payload else 200)
    if changed_payload:
        assert response.get_json()['action']['id'] != first['id']
    else:
        assert response.get_json()['action']['id'] == first['id']
        assert response.get_json()['renewal_blocked'] == 'AMBIGUOUS_DELIVERY_REQUIRES_RESOLUTION'
    with app.app_context():
        assert db.session.get(UserAction, first['id']).to_dict() == before
        assert UserAction.query.count() == (2 if changed_payload else 1) + int(newer_pending)
        if newer_pending and not changed_payload:
            assert db.session.get(UserAction, duplicate_id).to_dict() == duplicate_before


@pytest.mark.parametrize('different_scope', ['owner', 'phase', 'action_type'])
def test_state_sync_execution_hold_does_not_cross_scope(app, client, monkeypatch, different_scope):
    with app.app_context():
        owner, headers = _scope()
        other = User.query.filter_by(username='binding-other').one()
        action = _raw_action(other.id if different_scope == 'owner' else owner,
            {'venture_id': 33 if different_scope == 'owner' else 11}, status='EXECUTING',
            action_type='RESOLVE_BLOCKER' if different_scope == 'action_type' else 'CONTINUE_PHASE')
        action.phase_id = '3' if different_scope == 'phase' else '2'
        db.session.commit()
        old_id, before = action.id, action.to_dict()
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 201
    assert response.get_json()['action']['id'] != old_id
    with app.app_context():
        assert db.session.get(UserAction, old_id).to_dict() == before
        assert UserAction.query.count() == 2


def test_state_sync_renews_after_explicit_manual_cancellation(app, client, monkeypatch):
    with app.app_context():
        _owner, headers = _scope()
    state = [_state(11)]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: state[0])
    old = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    old_id = old['id']
    assert client.post(f'/api/v1/actions/{old_id}/approve', headers=headers).status_code == 200
    assert client.post(f'/api/v1/actions/{old_id}/execute', headers=headers).status_code == 200
    state[0] = {**_state(11), 'source_version': {'inputs_hash': 'changed-before-explicit-cancel'}}
    held = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert held.status_code == 200
    assert held.get_json()['renewal_blocked'] == 'ACTION_RESOLUTION_REQUIRED'
    assert client.post(f'/api/v1/actions/{old_id}/cancel', headers=headers,
        json={'reason': 'Explicit synthetic decision'}).status_code == 200
    with app.app_context():
        cancelled = db.session.get(UserAction, old_id).to_dict()
        assert cancelled['approval_status'] == 'CANCELLED'
    fresh = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert fresh.status_code == 201
    assert fresh.get_json()['action']['id'] != old_id
    with app.app_context():
        assert db.session.get(UserAction, old_id).to_dict() == cancelled
        assert UserAction.query.count() == 2


@pytest.mark.parametrize('status', ['EXECUTING', 'MANUAL_SEND_REQUIRED', 'APPROVED', 'QUEUED'])
@pytest.mark.parametrize('scope_case', ['original_venture', 'rewritten_venture', 'malformed_approval'])
def test_state_sync_execution_hold_validates_approval_time_scope(app, client, monkeypatch, status, scope_case):
    with app.app_context():
        _owner, headers = _scope()
    requested = [11]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(requested[0]))
    old_id = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']['id']
    assert client.post(f'/api/v1/actions/{old_id}/approve', headers=headers).status_code == 200
    with app.app_context():
        old = db.session.get(UserAction, old_id)
        old.approval_status = status
        old.queued_at = datetime.now(UTC).replace(tzinfo=None) if status in {'APPROVED', 'QUEUED'} else None
        if scope_case == 'malformed_approval':
            old.audit_trail = [dict(event, data={**event['data'], 'venture_binding': None})
                if event.get('event') == 'APPROVED' else event for event in old.audit_trail]
        else:
            old.action_data = {**old.action_data, 'venture_id': 22}
            old.content_hash = UserAction.compute_content_hash(old.action_type, old.action_data)
        db.session.commit()
        before = old.to_dict()
    requested[0] = 22 if scope_case == 'rewritten_venture' else 11
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 409
    assert response.get_json()['error_code'] == 'ACTION_VENTURE_BINDING_INVALID'
    with app.app_context():
        assert UserAction.query.count() == 1
        assert db.session.get(UserAction, old_id).to_dict() == before


@pytest.mark.parametrize('approval_case', ['contradicting', 'malformed'])
def test_state_sync_ambiguous_retry_validates_approval_time_scope(app, client, monkeypatch, approval_case):
    with app.app_context():
        _owner, headers = _scope()
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
    old_id = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']['id']
    assert client.post(f'/api/v1/actions/{old_id}/approve', headers=headers).status_code == 200
    with app.app_context():
        old = db.session.get(UserAction, old_id)
        old.approval_status = 'FAILED'
        old.result_data = {'delivery_status': 'AMBIGUOUS', 'requires_manual_resolution': True}
        binding = {'version': 1, 'venture_id': 22, 'mvp_venture_id': None} if approval_case == 'contradicting' else None
        old.audit_trail = [dict(event, data={**event['data'], 'venture_binding': binding})
            if event.get('event') == 'APPROVED' else event for event in old.audit_trail]
        db.session.commit()
        before = old.to_dict()
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 409
    assert response.get_json()['error_code'] == 'ACTION_VENTURE_BINDING_INVALID'
    with app.app_context():
        assert UserAction.query.count() == 1
        assert db.session.get(UserAction, old_id).to_dict() == before


def test_state_sync_replacement_failure_preserves_previous_action_transactionally(app, client, monkeypatch):
    from sqlalchemy import event
    with app.app_context():
        _owner, headers = _scope()
    state = [_state(11)]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: state[0])
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    with app.app_context():
        before = db.session.get(UserAction, first['id']).to_dict()
    state[0] = {**_state(11), 'source_version': {'inputs_hash': 'changed-inputs'}}

    def break_new_action(_mapper, _connection, action):
        action.action_type = None  # genuine NOT NULL failure after old row retirement

    event.listen(UserAction, 'before_insert', break_new_action)
    try:
        response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    finally:
        event.remove(UserAction, 'before_insert', break_new_action)
    assert response.status_code == 500
    with app.app_context():
        assert UserAction.query.count() == 1
        assert db.session.get(UserAction, first['id']).to_dict() == before


def test_proposal_retry_recovers_missing_projection_once(app, client, monkeypatch):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        _owner, headers = _scope()
    original = VentureOperatingRecordService.record_action_proposed
    def fail_once(*_args, **_kwargs):
        raise RuntimeError('Synthetic projection failure')
    monkeypatch.setattr(VentureOperatingRecordService, 'record_action_proposed', fail_once)
    payload = {'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}}
    first = client.post('/api/v1/actions/propose', headers=headers, json=payload)
    assert first.status_code == 201
    action_id = first.get_json()['action']['id']
    with app.app_context():
        assert TaskRecord.query.filter_by(source_action_id=action_id).count() == 0
    monkeypatch.setattr(VentureOperatingRecordService, 'record_action_proposed', original)
    for _ in range(2):
        retry = client.post('/api/v1/actions/propose', headers=headers, json=payload)
        assert retry.status_code == 200
    with app.app_context():
        assert TaskRecord.query.filter_by(source_action_id=action_id).count() == 1


def test_direct_proposed_projection_replay_is_idempotent(app):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        service = VentureOperatingRecordService()
        for _ in range(2):
            service.record_action_proposed(owner, 11, action)
        assert TaskRecord.query.filter_by(source_action_id=action.id).count() == 1


@pytest.mark.parametrize('status,expected', [
    ('PROPOSED', 'PROPOSED'), ('REVIEWED', 'PROPOSED'),
    ('APPROVED', 'APPROVED'), ('QUEUED', 'APPROVED'),
    ('EXECUTING', 'IN_PROGRESS'), ('MANUAL_SEND_REQUIRED', 'IN_PROGRESS'),
    ('EXECUTED', 'COMPLETED'), ('OUTCOME_RECORDED', 'COMPLETED'),
    ('CONNECTION_REQUIRED', 'BLOCKED'), ('DRAFT_ONLY', 'BLOCKED'),
    ('FAILED', 'BLOCKED'), ('STALE', 'BLOCKED'),
    ('CANCELLED', 'CANCELLED'), ('EXPIRED', 'CANCELLED'), ('REJECTED', 'CANCELLED'),
])
def test_missing_proposed_projection_uses_recorded_lifecycle_not_new_proposal(app, status, expected):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status=status)
        observed_completion = datetime(2020, 1, 2)
        if expected == 'COMPLETED':
            action.executed_at = observed_completion
            db.session.commit()
        VentureOperatingRecordService().record_action_proposed(owner, 11, action)
        task = TaskRecord.query.filter_by(source_action_id=action.id, task_type='ACTION').one()
        assert task.status == expected
        assert task.completed_at == (observed_completion if expected == 'COMPLETED' else None)
        assert db.session.get(UserAction, action.id).approval_status == status


def test_real_projection_insert_failure_rolls_back_without_poisoning_saved_action(app, client):
    from sqlalchemy import event
    with app.app_context():
        _owner, headers = _scope()
    def break_title(_mapper, _connection, row):
        row.title = None  # real NOT NULL failure in the projection transaction
    event.listen(TaskRecord, 'before_insert', break_title)
    try:
        response = client.post('/api/v1/actions/propose', headers=headers,
            json={'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}})
    finally:
        event.remove(TaskRecord, 'before_insert', break_title)
    assert response.status_code == 201
    action_id = response.get_json()['action']['id']
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'PROPOSED'
        assert TaskRecord.query.filter_by(source_action_id=action_id).count() == 0
    for _ in range(2):
        retry = client.post('/api/v1/actions/propose', headers=headers,
            json={'action_type': 'VALIDATE_PHASE', 'action_data': {'venture_id': 11}})
        assert retry.status_code == 200
    with app.app_context():
        assert TaskRecord.query.filter_by(source_action_id=action_id).count() == 1


def test_action_projection_and_lifecycle_do_not_reuse_roadmap_tasks(app, client):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, headers = _scope()
        service = UserActionService()
        action = service.propose_action(owner, 'APPROVE_OPERATING_MODE', {'venture_id': 11})
        service.approve_action(action.id, owner)
        action_id = action.id
        vos = VentureOperatingRecordService()
        plan = vos.record_operating_plan_approved(owner, 11, action,
            [{'id': 'separate-work', 'title': 'Separate roadmap work'}])
        roadmap = db.session.get(TaskRecord, plan['task_ids'][0])
        roadmap_id, before = roadmap.id, roadmap.to_dict()
        vos.record_action_proposed(owner, 11, action)
        vos.record_action_approved(owner, 11, action)
        projected_id = TaskRecord.query.filter_by(source_action_id=action_id, task_type='ACTION').one().id
    assert client.post(f'/api/v1/actions/{action_id}/execute', headers=headers).status_code == 200
    assert client.post(f'/api/v1/actions/{action_id}/confirm-manual-execution', headers=headers,
        json={'confirmation': True}).status_code == 200
    with app.app_context():
        assert db.session.get(TaskRecord, projected_id).status == 'COMPLETED'
        assert db.session.get(TaskRecord, roadmap_id).to_dict() == before


@pytest.mark.parametrize('pending', ['new', 'dirty', 'deleted'])
def test_postcommit_projection_rejects_pending_caller_work_without_discarding_it(app, pending):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        action.id
        row = db.session.get(User, owner)
        if pending == 'new':
            row = User(username='Uncommitted owner', email='uncommitted@example.test', password_hash='hashed')
            db.session.add(row)
        elif pending == 'dirty':
            row.username = 'Uncommitted change'
        else:
            db.session.delete(row)
        with pytest.raises(ValueError):
            VentureOperatingRecordService().record_action_proposed(owner, 11, action)
        collection = {'new': db.session.new, 'dirty': db.session.dirty, 'deleted': db.session.deleted}[pending]
        assert row in collection
        db.session.rollback()


def test_late_projection_refreshes_a_stale_identity_map_snapshot(app):
    from sqlalchemy import update
    from sqlalchemy.orm import Session
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        action_id = action.id
        assert action.approval_status == 'PROPOSED'
        with Session(db.engine) as separate:
            separate.execute(update(UserAction).where(UserAction.id == action_id)
                .values(approval_status='APPROVED'))
            separate.commit()
        assert action.approval_status == 'PROPOSED'  # stale source before locked reload
        VentureOperatingRecordService().record_action_proposed(owner, 11, action)
        assert TaskRecord.query.filter_by(source_action_id=action_id).one().status == 'APPROVED'


def test_missing_execution_time_is_not_invented_during_late_projection(app):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11})
        VentureOperatingRecordService().record_action_proposed(owner, 11, action)
        task = TaskRecord.query.filter_by(source_action_id=action.id).one()
        assert task.status == 'COMPLETED'
        assert task.completed_at is None


def test_late_legacy_projection_does_not_guess_execution_venture_from_current_link(app):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'mvp_venture_id': 101})
        action_id = action.id
        assert VentureOperatingRecordService().record_action_proposed(owner, 11, action) is None
        assert TaskRecord.query.filter_by(source_action_id=action_id).count() == 0
        assert db.session.get(UserAction, action_id).approval_status == 'EXECUTED'


def test_multiple_legacy_manual_rows_are_not_guessed_or_merged(app, client):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        action_id = action.id
        legacy = [TaskRecord(user_id=owner, venture_id=11, source_action_id=action_id,
            task_type='MANUAL_EXECUTION', title=f'Historical work {index}', status='IN_PROGRESS')
            for index in (1, 2)]
        db.session.add_all(legacy)
        db.session.commit()
        before = {row.id: row.to_dict() for row in legacy}
        for _ in range(2):
            VentureOperatingRecordService().record_action_proposed(owner, 11, action)
        assert TaskRecord.query.filter_by(source_action_id=action_id, task_type='ACTION').count() == 1
    assert client.post(f'/api/v1/actions/{action_id}/approve', headers=headers).status_code == 200
    assert client.post(f'/api/v1/actions/{action_id}/execute', headers=headers).status_code == 200
    assert client.post(f'/api/v1/actions/{action_id}/confirm-manual-execution', headers=headers,
        json={'confirmation': True}).status_code == 200
    with app.app_context():
        assert TaskRecord.query.filter_by(source_action_id=action_id, task_type='ACTION').one().status == 'COMPLETED'
        assert {row_id: db.session.get(TaskRecord, row_id).to_dict() for row_id in before} == before


@pytest.mark.parametrize('prior_venture', [22, None])
def test_historical_task_mismatch_blocks_approval_without_mutation(app, client, prior_venture):
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        action_id = action.id
        task_id = _historical_task(owner, action, prior_venture)
        before = db.session.get(TaskRecord, task_id).to_dict()
    response = client.post(f'/api/v1/actions/{action_id}/approve', headers=headers)
    assert response.status_code == 409
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'PROPOSED'
        assert db.session.get(TaskRecord, task_id).to_dict() == before
        assert ApprovalRecord.query.filter_by(source_action_id=action_id).count() == 0


@pytest.mark.parametrize('stage', ['start', 'confirm', 'retry'])
@pytest.mark.parametrize('prior_venture', [22, None])
def test_historical_task_mismatch_blocks_manual_lifecycle(app, client, stage, prior_venture):
    with app.app_context():
        owner, headers = _scope()
        service = UserActionService()
        action = service.propose_action(owner, 'VALIDATE_PHASE', {'venture_id': 11})
        service.approve_action(action.id, owner)
        action_id = action.id
        if stage != 'start':
            service.prepare_execution(action_id, owner)
        if stage == 'retry':
            service.confirm_manual_execution(action_id, owner, True, 'Synthetic completed work')
        task_id = _historical_task(owner, action, prior_venture, status='IN_PROGRESS')
        status_before = db.session.get(UserAction, action_id).approval_status
        before = db.session.get(TaskRecord, task_id).to_dict()
        metrics_before = MetricRecord.query.filter_by(source_action_id=action_id).count()
    endpoint = 'execute' if stage == 'start' else 'confirm-manual-execution'
    response = client.post(f'/api/v1/actions/{action_id}/{endpoint}', headers=headers,
        json={'confirmation': True})
    assert response.status_code == 409
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == status_before
        assert db.session.get(TaskRecord, task_id).to_dict() == before
        assert MetricRecord.query.filter_by(source_action_id=action_id).count() == metrics_before


@pytest.mark.parametrize('kind', ['assumption', 'outreach', 'contact', 'relationship'])
@pytest.mark.parametrize('prior_venture', [22, None])
def test_historical_record_mismatch_rolls_back_whole_outcome(app, client, kind, prior_venture):
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11, 'recipient_name': 'Synthetic contact'})
        action_id = action.id
        common = dict(user_id=owner, venture_id=prior_venture, source_action_id=action_id)
        if kind == 'assumption':
            row = AssumptionRecord(**common, assumption_text='Historical hypothesis', status='UNTESTED')
        elif kind == 'outreach':
            row = OutreachRecord(**common, status='DRAFTED')
        elif kind == 'contact':
            row = ContactRecord(**common, name='Historical contact')
        else:
            row = RelationshipRecord(**common, relationship_type='CUSTOMER', strength=1, status='ACTIVE')
        db.session.add(row)
        db.session.commit()
        row_id, model, before = row.id, type(row), row.to_dict()
    outcome_type = 'VALIDATED_ASSUMPTION' if kind == 'assumption' else 'REPLIED_POSITIVE'
    response = client.post(f'/api/v1/actions/{action_id}/outcome', headers=headers,
        json={'outcome': 'Synthetic observation', 'outcome_type': outcome_type})
    assert response.status_code == 409
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'EXECUTED'
        assert db.session.get(model, row_id).to_dict() == before
        assert EvidenceLedgerEntry.query.filter_by(source_action_id=action_id).count() == 0
        assert MetricRecord.query.filter_by(source_action_id=action_id).count() == 0


def test_historical_duplicate_task_cannot_hide_conflicting_second_row(app, client):
    with app.app_context():
        owner, headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        action_id = action.id
        _historical_task(owner, action, 11)
        _historical_task(owner, action, 22)
    assert client.post(f'/api/v1/actions/{action_id}/approve', headers=headers).status_code == 409
    with app.app_context():
        assert {r.status for r in TaskRecord.query.filter_by(source_action_id=action_id)} == {'PROPOSED'}


def test_historical_task_conflict_prevents_fresh_provider_dispatch(app, monkeypatch):
    calls = _spy_executor(monkeypatch)
    with app.app_context():
        owner, _headers = _scope()
        service = UserActionService()
        action = service.propose_action(owner, 'SANDBOX_OUTREACH', {'venture_id': 11})
        service.approve_action(action.id, owner)
        _historical_task(owner, action, 22)
        with pytest.raises(ActionVentureBindingError):
            service._run_live_executor(action, owner)
        assert calls == []


@pytest.mark.parametrize('prior_venture', [22, None])
def test_operating_plan_does_not_overwrite_prior_document_or_reuse_its_task(app, prior_venture):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='APPROVED',
            action_type='APPROVE_OPERATING_MODE')
        doc = DocumentRecord(user_id=owner, venture_id=prior_venture,
            document_type='OPERATING_PLAN', title='Retained earlier plan', status='DRAFT')
        task = TaskRecord(user_id=owner, venture_id=prior_venture,
            title='Shared task title', status='PROPOSED')
        db.session.add_all([doc, task])
        db.session.commit()
        doc_id, task_id = doc.id, task.id
        before_doc, before_task = doc.to_dict(), task.to_dict()
        result = VentureOperatingRecordService().record_operating_plan_approved(
            owner, 11, action, [{'id': 'synthetic', 'title': 'Shared task title'}], 'operations')
        assert db.session.get(DocumentRecord, doc_id).to_dict() == before_doc
        assert db.session.get(TaskRecord, task_id).to_dict() == before_task
        created_doc = db.session.get(DocumentRecord, result['document_id'])
        assert created_doc.id != doc_id
        assert created_doc.venture_id == 11
        assert created_doc.source_action_id == action.id
        assert len(result['task_ids']) == 1
        assert result['task_ids'][0] != task_id
        assert db.session.get(TaskRecord, result['task_ids'][0]).venture_id == 11


def test_operating_plan_same_scope_preserves_and_deduplicates_action_provenance(app):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        earlier = _raw_action(owner, {'venture_id': 11}, status='APPROVED')
        action = _raw_action(owner, {'venture_id': 11}, status='APPROVED',
            action_type='APPROVE_OPERATING_MODE')
        doc = DocumentRecord(user_id=owner, venture_id=11, document_type='OPERATING_PLAN',
            title='Existing same-venture plan', source_ids=[earlier.id],
            source_action_id=earlier.id)
        db.session.add(doc)
        db.session.commit()
        doc_id, earlier_id, action_id = doc.id, earlier.id, action.id
        service = VentureOperatingRecordService()
        for _ in range(2):
            result = service.record_operating_plan_approved(owner, 11, action, [], 'operations')
            assert result['document_id'] == doc_id
        assert db.session.get(DocumentRecord, doc_id).source_ids == [earlier_id, action_id]
        assert db.session.get(DocumentRecord, doc_id).source_action_id == earlier_id


def test_operating_plan_uses_latest_same_scope_document_deterministically(app):
    from src.services.vos_record_service import VentureOperatingRecordService
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='APPROVED')
        docs = [DocumentRecord(user_id=owner, venture_id=11, document_type='OPERATING_PLAN',
            title=f'Synthetic plan {number}', status='DRAFT',
            updated_at=datetime(2020 + number, 1, 1)) for number in (0, 1)]
        db.session.add_all(docs)
        db.session.commit()
        older_id, newer_id = [doc.id for doc in docs]
        before = docs[0].to_dict()
        result = VentureOperatingRecordService().record_operating_plan_approved(owner, 11, action, [])
        assert result['document_id'] == newer_id
        assert db.session.get(DocumentRecord, older_id).to_dict() == before


@pytest.mark.parametrize('model,fields', [
    (ApprovalRecord, {}),
    (AssumptionRecord, {'assumption_text': 'Synthetic hypothesis'}),
    (ContactRecord, {'name': 'Synthetic contact'}),
    (DecisionRecord, {'decision_text': 'Synthetic decision'}),
    (DocumentRecord, {'title': 'Synthetic document'}),
    (EvidenceLedgerEntry, {'evidence_type': 'CUSTOMER_INTERVIEW', 'description': 'Synthetic observation'}),
    (IntegrationRecord, {'platform': 'SYNTHETIC'}),
    (MetricRecord, {'metric_type': 'SYNTHETIC'}),
    (OpportunityRecord, {'opportunity_type': 'OTHER', 'title': 'Synthetic opportunity'}),
    (OutreachRecord, {}),
    (RelationshipRecord, {}),
    (TaskRecord, {'title': 'Synthetic task'}),
    (VersionRecord, {'source_version': 'synthetic-version'}),
])
def test_projection_scope_checks_every_linked_model_in_one_read(app, model, fields):
    from sqlalchemy import event
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11})
        row = model(user_id=owner, venture_id=22, source_action_id=action.id, **fields)
        db.session.add(row)
        db.session.commit()
        # Load the action before observing the preflight's statement count.
        action_id = action.id
        statements = []
        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            statements.append(statement)
        event.listen(db.engine, 'before_cursor_execute', observe)
        try:
            with pytest.raises(ActionVentureBindingError):
                ActionVentureBinding(venture_id=11).check_projection_scope(action, owner)
        finally:
            event.remove(db.engine, 'before_cursor_execute', observe)
        assert len(statements) == 1
        assert 'UNION ALL' in statements[0]
        assert db.session.get(UserAction, action_id).approval_status == 'EXECUTED'
        row.venture_id = 11
        db.session.commit()
        assert ActionVentureBinding(venture_id=11).check_projection_scope(action, owner).venture_id == 11


@pytest.mark.parametrize('pending', ['new', 'dirty'])
def test_projection_scope_rejects_unflushed_conflicts_without_writes(app, pending):
    from sqlalchemy import event
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11})
        if pending == 'dirty':
            task_id = _historical_task(owner, action, 11)
            row = db.session.get(TaskRecord, task_id)
            action.id  # load before making the projection dirty
            row.venture_id = 22
        else:
            row = TaskRecord(user_id=owner, venture_id=22, source_action_id=action.id, title='Unflushed')
            db.session.add(row)
        statements = []
        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            statements.append(statement)
        event.listen(db.engine, 'before_cursor_execute', observe)
        try:
            with pytest.raises(ActionVentureBindingError):
                ActionVentureBinding(venture_id=11).check_projection_scope(action, owner)
        finally:
            event.remove(db.engine, 'before_cursor_execute', observe)
        assert statements == []
        db.session.rollback()


def test_projection_preflight_does_not_autoflush_on_expired_action_refresh(app):
    from sqlalchemy import event
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11})
        owner_row = db.session.get(User, owner)
        owner_row.username = 'Unflushed owner change'
        db.session.expire(action)
        statements = []
        def observe(_connection, _cursor, statement, _parameters, _context, _many):
            statements.append(statement)
        event.listen(db.engine, 'before_cursor_execute', observe)
        try:
            ActionVentureBinding(venture_id=11).check_projection_scope(action, owner)
        finally:
            event.remove(db.engine, 'before_cursor_execute', observe)
        assert statements
        assert all(statement.lstrip().upper().startswith('SELECT') for statement in statements)
        assert owner_row in db.session.dirty
        db.session.rollback()


@pytest.mark.parametrize('decision', ['approve', 'reject'])
def test_workspace_projection_conflict_blocks_approval_but_not_rejection(app, decision):
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 11}, status='PROPOSED')
        _historical_task(owner, action, 22)
        kwargs = dict(decision=decision, reason='Synthetic review', workspace_id=1,
            reviewer_role='REVIEWER', actor='synthetic-reviewer')
        if decision == 'approve':
            with pytest.raises(ActionVentureBindingError):
                UserActionService.apply_workspace_review_decision(action, **kwargs)
            assert action.approval_status == 'PROPOSED'
        else:
            assert UserActionService.apply_workspace_review_decision(action, **kwargs) is True
            assert action.approval_status == 'CANCELLED'


def test_state_sync_preserves_canonical_owner_checked_venture(app, client, monkeypatch):
    with app.app_context():
        _owner, headers = _scope()
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(11))
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 201
    assert response.get_json()['action']['action_data']['venture_id'] == 11
    assert len(response.get_json()['action']['source_version']) <= 64


def test_state_sync_does_not_reuse_another_venture_with_equal_input_hash(app, client, monkeypatch):
    with app.app_context():
        _owner, headers = _scope()
    selected = [11]
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(selected[0]))
    first = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    repeated = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    assert repeated['id'] == first['id']
    with app.app_context():
        before = db.session.get(UserAction, first['id']).to_dict()
    selected[0] = 22
    second = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    assert second['id'] != first['id']
    assert second['action_data']['venture_id'] == 22
    with app.app_context():
        assert db.session.get(UserAction, first['id']).to_dict() == before


def test_proposal_and_approval_projections_keep_explicit_venture(app, client):
    with app.app_context():
        _owner, headers = _scope()
    response = client.post('/api/v1/actions/propose', headers=headers,
        json={'action_type': 'COLLECT_CUSTOMER_FEEDBACK', 'action_data': {'venture_id': 11}})
    assert response.status_code == 201
    action_id = response.get_json()['action']['id']
    assert client.post(f'/api/v1/actions/{action_id}/approve', headers=headers).status_code == 200
    with app.app_context():
        assert TaskRecord.query.filter_by(source_action_id=action_id).one().venture_id == 11
        assert ApprovalRecord.query.filter_by(source_action_id=action_id).one().venture_id == 11
        audit = db.session.get(UserAction, action_id).audit_trail
        assert next(row for row in audit if row.get('event') == 'APPROVED')['data']['venture_binding']['venture_id'] == 11


def _spy_executor(monkeypatch):
    calls = []
    monkeypatch.setattr(ActionExecutionPolicyService, 'evaluate',
        lambda *_args: {'can_execute_live': True, 'connection_id': None})
    def execute(_self, **kwargs):
        calls.append(kwargs)
        return {'fixture_executor': True}
    monkeypatch.setattr(SandboxWebhookExecutor, 'execute', execute)
    return calls


@pytest.mark.parametrize('data', [{'venture_id': 11}, {'mvp_venture_id': 101}])
def test_real_dispatcher_passes_approved_venture_not_latest(app, monkeypatch, data):
    calls = _spy_executor(monkeypatch)
    with app.app_context():
        owner, _headers = _scope()
        service = UserActionService()
        action = service.propose_action(owner, 'SANDBOX_OUTREACH', data)
        service.approve_action(action.id, owner, actor=f'user:{owner}')
        service._run_live_executor(action, owner)
        assert len(calls) == 1
        assert calls[0]['venture_id'] == 11


def test_legacy_relink_after_approval_cannot_retarget_fresh_dispatch(app, monkeypatch):
    calls = _spy_executor(monkeypatch)
    with app.app_context():
        owner, _headers = _scope()
        service = UserActionService()
        action = service.propose_action(owner, 'SANDBOX_OUTREACH', {'mvp_venture_id': 101})
        service.approve_action(action.id, owner, actor=f'user:{owner}')
        db.session.get(Venture, 101).venture_record_id = 22
        db.session.commit()
        with pytest.raises(ValueError):
            service._run_live_executor(action, owner)
        assert calls == []


def test_manual_start_completion_and_retry_keep_original_binding(app, client):
    with app.app_context():
        _owner, headers = _scope()
    proposed = client.post('/api/v1/actions/propose', headers=headers,
        json={'action_type': 'VALIDATE_PHASE', 'action_data': {'mvp_venture_id': 101}})
    assert proposed.status_code == 201
    action_id = proposed.get_json()['action']['id']
    assert client.post(f'/api/v1/actions/{action_id}/approve', headers=headers).status_code == 200
    assert client.post(f'/api/v1/actions/{action_id}/execute', headers=headers).status_code == 200
    for _ in range(2):
        response = client.post(f'/api/v1/actions/{action_id}/confirm-manual-execution',
            headers=headers, json={'confirmation': True})
        assert response.status_code == 200
    with app.app_context():
        assert TaskRecord.query.filter_by(source_action_id=action_id).one().venture_id == 11
        metric = MetricRecord.query.filter_by(source_action_id=action_id,
            metric_type='MANUAL_EXECUTION_COMPLETED').one()
        assert metric.venture_id == 11


@pytest.mark.parametrize('data,expected', [({'venture_id': 11}, 11),
    ({'mvp_venture_id': 101}, 11), ({}, None)])
def test_outcome_evidence_uses_explicit_scope_or_stays_unscoped(app, client, data, expected):
    with app.app_context():
        owner, headers = _scope()
        if 'mvp_venture_id' in data:
            action = UserActionService().propose_action(owner, 'VALIDATE_PHASE', data)
            UserActionService().approve_action(action.id, owner, actor=f'user:{owner}')
            action.approval_status = 'EXECUTED'
            db.session.commit()
        else:
            action = _raw_action(owner, data)
        action_id = action.id
    response = client.post(f'/api/v1/actions/{action_id}/outcome', headers=headers,
        json={'outcome': 'Observed', 'outcome_type': 'VALIDATED_ASSUMPTION'})
    assert response.status_code == 200
    with app.app_context():
        assert EvidenceLedgerEntry.query.filter_by(source_action_id=action_id).one().venture_id == expected


@pytest.mark.parametrize('data', [{'venture_id': 33}, {'venture_id': True},
    {'mvp_venture_id': 101, 'venture_id': 22}])
def test_invalid_explicit_outcome_binding_is_rejected_atomically(app, client, data):
    with app.app_context():
        owner, headers = _scope()
        action_id = _raw_action(owner, data).id
    response = client.post(f'/api/v1/actions/{action_id}/outcome', headers=headers,
        json={'outcome': 'Observed', 'outcome_type': 'VALIDATED_ASSUMPTION'})
    assert response.status_code == 409
    assert response.get_json()['error_code'] == 'ACTION_VENTURE_BINDING_INVALID'
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'EXECUTED'
        assert EvidenceLedgerEntry.query.filter_by(source_action_id=action_id).count() == 0


def test_historical_legacy_outcome_does_not_follow_mutable_bridge(app, client):
    with app.app_context():
        owner, headers = _scope()
        action_id = _raw_action(owner, {'mvp_venture_id': 101}).id
        db.session.get(Venture, 101).venture_record_id = 22
        db.session.commit()
    response = client.post(f'/api/v1/actions/{action_id}/outcome', headers=headers,
        json={'outcome': 'Observed', 'outcome_type': 'VALIDATED_ASSUMPTION'})
    assert response.status_code == 409
    with app.app_context():
        assert db.session.get(UserAction, action_id).approval_status == 'EXECUTED'
        assert EvidenceLedgerEntry.query.filter_by(source_action_id=action_id).count() == 0


def test_historical_manual_retry_cannot_create_metric_for_remapped_venture(app):
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'mvp_venture_id': 101})
        action.result_data = {'artifact_type': 'MANUAL_CONFIRMATION'}
        db.session.get(Venture, 101).venture_record_id = 22
        db.session.commit()
        with pytest.raises(ActionVentureBindingError):
            UserActionService().confirm_manual_execution(action.id, owner, confirmation=True, result_summary='Old result')
        assert MetricRecord.query.filter_by(source_action_id=action.id).count() == 0
        assert action.approval_status == 'EXECUTED'


@pytest.mark.parametrize('receipt,replayed', [
    ({'delivery_status': 'DELIVERED'}, True),
    ({'delivery_status': 'AMBIGUOUS', 'requires_manual_resolution': True}, True),
    ({'delivery_status': 'FAILED_PRE_CONTACT', 'retryable_pre_contact': True}, False),
])
def test_reconciliation_classification_precedes_only_fresh_dispatch(app, monkeypatch, receipt, replayed):
    """Stub receipt classification, not a claim of a real provider receipt."""
    calls = _spy_executor(monkeypatch)
    monkeypatch.setattr(UserActionService, '_reconcile_live_execution', staticmethod(lambda *_: receipt))
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'venture_id': 33}, status='APPROVED', action_type='SANDBOX_OUTREACH')
        if replayed:
            assert UserActionService()._run_live_executor(action, owner) == receipt
        else:
            with pytest.raises(ActionVentureBindingError):
                UserActionService()._run_live_executor(action, owner)
        assert calls == []


def test_legacy_only_historic_approval_cannot_authorize_fresh_dispatch(app, monkeypatch):
    calls = _spy_executor(monkeypatch)
    with app.app_context():
        owner, _headers = _scope()
        action = _raw_action(owner, {'mvp_venture_id': 101}, status='APPROVED', action_type='SANDBOX_OUTREACH')
        with pytest.raises(ActionVentureBindingError):
            UserActionService()._run_live_executor(action, owner)
        assert calls == []


def test_new_binding_hash_does_not_bypass_old_ambiguous_send_dedup(app):
    with app.app_context():
        owner, _headers = _scope()
        old = _raw_action(owner, {'mvp_venture_id': 101, 'subject': 'Same send'},
            status='FAILED', action_type='SEND_OUTREACH')
        old.result_data = {'delivery_status': 'AMBIGUOUS', 'requires_manual_resolution': True}
        db.session.commit()
        found = UserActionService.find_retry_action(owner, 'SEND_OUTREACH',
            {'mvp_venture_id': 101, 'venture_id': 11, 'subject': 'Same send'})
        assert found.id == old.id


def test_email_binding_is_frozen_before_hash_acknowledgement(app):
    with app.app_context():
        owner, _headers = _scope()
        payload = {'mvp_venture_id': 101, 'recipient_email': 'recipient@example.test',
            'subject': 'A question', 'message_body': 'May we ask about your workflow?'}
        service = UserActionService()
        action = service.propose_action(owner, 'SEND_OUTREACH', payload)
        assert 'venture_id' not in payload  # caller object is not changed
        assert action.action_data['venture_id'] == 11
        acknowledged = action.content_hash
        before = dict(action.action_data)
        service.approve_action(action.id, owner, actor=f'user:{owner}', acknowledged_content_hash=acknowledged)
        assert action.action_data == before
        assert service.require_approved_email_payload(action) == acknowledged


@pytest.mark.parametrize('mode', ['boolean_version', 'changed_canonical', 'bound_after_unbound'])
def test_approval_binding_evidence_is_typed_and_cannot_be_retargeted(app, mode):
    with app.app_context():
        owner, _headers = _scope()
        service = UserActionService()
        action = service.propose_action(owner, 'COLLECT_CUSTOMER_FEEDBACK',
            {} if mode == 'bound_after_unbound' else {'venture_id': 11})
        service.approve_action(action.id, owner)
        if mode == 'boolean_version':
            trail = [dict(event) for event in action.audit_trail]
            approval = next(row for row in trail if row.get('event') == 'APPROVED')
            approval['fixture_case'] = mode  # force JSON dirty tracking despite True == 1
            approval['data'] = {**approval['data'], 'venture_binding': {
                **approval['data']['venture_binding'], 'version': True}}
            action.audit_trail = trail
        else:
            action.action_data = {'venture_id': 11 if mode == 'bound_after_unbound' else 22}
        db.session.commit()
        with pytest.raises(ActionVentureBindingError):
            ActionVentureBinding.for_action(action, owner, require_approval=True)


def test_canonical_fit_uses_linked_legacy_assessments_not_numeric_collision(app):
    with app.app_context():
        owner, _headers = _scope()
        db.session.add(Venture(id=11, user_id=owner, venture_record_id=22))
        restricted = UserFitAssessment(user_id=owner, venture_id=101,
            fit_category='hard_exclusion', allowed_mode='refuse_direction')
        restricted.set_blocked_actions(['all_build_actions'])
        permissive = UserFitAssessment(user_id=owner, venture_id=11,
            fit_category='temporary_non_fit', allowed_mode='stabilization')
        permissive.set_blocked_actions([])
        db.session.add_all([restricted, permissive])
        db.session.commit()
        assert UserActionService._current_user_fit(owner, {'venture_id': 11}).id == restricted.id
        with pytest.raises(ValueError):
            UserActionService().propose_action(owner, 'COLLECT_CUSTOMER_FEEDBACK', {'venture_id': 11})


def test_phase_loop_binding_is_in_hash_dedup_and_system_approval(app):
    with app.app_context():
        owner, _headers = _scope()
        first = create_phase_action(owner, 2, False, extra_data={'venture_id': 11}, db=db)
        repeated = create_phase_action(owner, 2, False, extra_data={'venture_id': 11}, db=db)
        second = create_phase_action(owner, 2, False, extra_data={'venture_id': 22}, db=db)
        assert repeated.id == first.id
        assert second.id != first.id
        for action, record in ((first, 11), (second, 22)):
            assert ActionVentureBinding.for_action(action, owner, require_approval=True).venture_id == record


@pytest.mark.parametrize('data', [{'venture_id': None}, {'venture_id': 11, 'mvp_venture_id': None}])
def test_explicit_null_is_not_an_absent_venture_reference(app, client, data):
    with app.app_context():
        _owner, headers = _scope()
    response = client.post('/api/v1/actions/propose', headers=headers,
        json={'action_type': 'COLLECT_CUSTOMER_FEEDBACK', 'action_data': data})
    assert response.status_code == 409
    with app.app_context():
        assert UserAction.query.count() == 0


def test_sync_rejects_foreign_state_without_creating_action(app, client, monkeypatch):
    with app.app_context():
        _owner, headers = _scope()
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: _state(33))
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 409
    with app.app_context():
        assert UserAction.query.count() == 0


def test_postjourney_large_record_identity_fits_persisted_source_version(app, client, monkeypatch):
    from src.services.post_journey_decision_service import PostJourneyDecisionService
    with app.app_context():
        owner, headers = _scope()
        db.session.add(VentureRecord(id=77777777, user_id=owner, is_active=False, idea_raw='Historical scope'))
        db.session.commit()
    state = {**_state(77777777), 'journey_stage': 'POST_JOURNEY'}
    monkeypatch.setattr(VentureStateService, 'get_or_compute', lambda *_args: state)
    monkeypatch.setattr(PostJourneyDecisionService, 'compute', lambda *_args, **_kwargs: {
        'journey_stage': 'POST_JOURNEY', 'next_responsible_action': state['next_required_action']})
    response = client.post('/api/v1/actions/sync-from-state', headers=headers)
    assert response.status_code == 201
    action = response.get_json()['action']
    assert action['action_data']['venture_id'] == 77777777
    assert len(action['source_version']) == 64
