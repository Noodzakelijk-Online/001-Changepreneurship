"""Persisted synthetic action attribution; executor spies never contact a provider."""
from datetime import UTC, datetime, timedelta

import pytest

from src.models.assessment import User, UserSession, db
from src.models.ecosystem import EvidenceLedgerEntry
from src.models.user_action import UserAction
from src.models.mvp_logic import UserFitAssessment
from src.models.venture import Venture
from src.models.venture_record import VentureRecord
from src.models.vos_records import ApprovalRecord, MetricRecord, TaskRecord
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


def _raw_action(owner, data, *, status='EXECUTED', action_type='VALIDATE_PHASE'):
    action = UserAction(user_id=owner, action_type=action_type, action_data=data,
        approval_status=status, rationale='Investigate customer needs',
        content_hash=UserAction.compute_content_hash(action_type, data))
    db.session.add(action)
    db.session.commit()
    return action


def _state(record_id):
    return {'venture_id': record_id, 'source_version': {'inputs_hash': 'same-inputs'},
        'next_required_action': {'type': 'CONTINUE_PHASE', 'phase_id': '2', 'message': 'Continue'}}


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
    selected[0] = 22
    second = client.post('/api/v1/actions/sync-from-state', headers=headers).get_json()['action']
    assert second['id'] != first['id']
    assert second['action_data']['venture_id'] == 22
    with app.app_context():
        assert db.session.get(UserAction, first['id']).is_stale is True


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
