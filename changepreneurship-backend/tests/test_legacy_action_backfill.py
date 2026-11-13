from datetime import datetime, timedelta

from src.models.assessment import User, db
from src.models.assessment import UserSession
from src.models.legacy_action_migration import LegacyActionMigrationMap
from src.models.mvp_logic import ActionOutcome, ActionPermissionPolicy
from src.models.mvp_infrastructure import UserAction as LegacyUserAction
from src.models.user_action import UserAction as CanonicalUserAction
from src.services.legacy_action_migration import (
    _legacy_fingerprint,
    assess_legacy_action_migration_gates,
    backfill_legacy_actions,
    reconcile_migrated_legacy_actions,
)


def _legacy_action(user_id, *, status='proposed', proposed_content=None):
    action = LegacyUserAction(
        user_id=user_id,
        action_type='mentor_outreach',
        title='Historical mentor draft',
        description='A reviewed draft only; no sending.',
        status=status,
    )
    action.set_proposed_content(proposed_content or {'message': 'draft'})
    action.append_audit('proposed', actor_user_id=user_id)
    return action


def test_backfill_dry_run_and_apply_are_idempotent_and_owner_scoped(app):
    with app.app_context():
        owner = User(
            username='legacy-action-owner',
            email='legacy-action-owner@example.test',
            password_hash='hashed',
        )
        other = User(
            username='legacy-action-other',
            email='legacy-action-other@example.test',
            password_hash='hashed',
        )
        db.session.add_all([owner, other])
        db.session.flush()
        owner_action = _legacy_action(owner.id, status='approved')
        other_action = _legacy_action(other.id, status='completed')
        db.session.add_all([owner_action, other_action])
        db.session.commit()

        dry_run = backfill_legacy_actions(limit=10)
        assert dry_run == {
            'scanned': 2,
            'eligible': 2,
            'migrated': 0,
            'errors': [],
        }
        assert CanonicalUserAction.query.count() == 0
        assert LegacyActionMigrationMap.query.count() == 0

        applied = backfill_legacy_actions(apply=True, limit=10)
        assert applied == {
            'scanned': 2,
            'eligible': 2,
            'migrated': 2,
            'errors': [],
        }
        assert CanonicalUserAction.query.filter_by(user_id=owner.id).count() == 1
        assert CanonicalUserAction.query.filter_by(user_id=other.id).count() == 1
        assert LegacyActionMigrationMap.query.count() == 2

        historical = CanonicalUserAction.query.filter_by(user_id=owner.id).one()
        assert historical.action_data['legacy_mvp_action']['legacy_id'] == owner_action.id
        assert historical.action_data['legacy_mvp_action']['proposed_content'] == {
            'message': 'draft'
        }
        assert historical.approval_status == 'APPROVED'
        assert historical.action_type == 'LEGACY_MVP_MENTOR_OUTREACH'

        rerun = backfill_legacy_actions(apply=True, limit=10)
        assert rerun == {
            'scanned': 0,
            'eligible': 0,
            'migrated': 0,
            'errors': [],
        }
        assert CanonicalUserAction.query.count() == 2


def test_one_malformed_row_prevents_any_writes_in_its_batch(app):
    with app.app_context():
        owner = User(
            username='legacy-action-invalid',
            email='legacy-action-invalid@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.flush()
        valid = _legacy_action(owner.id)
        invalid = _legacy_action(owner.id)
        invalid.proposed_content = '{malformed-json'
        db.session.add_all([valid, invalid])
        db.session.commit()

        result = backfill_legacy_actions(apply=True, limit=10)

        assert result['scanned'] == 2
        assert result['eligible'] == 0
        assert result['migrated'] == 0
        assert result['errors'] == [{
            'legacy_action_id': invalid.id,
            'error_code': 'proposed_content contains malformed JSON',
        }]
        assert CanonicalUserAction.query.count() == 0
        assert LegacyActionMigrationMap.query.count() == 0


def test_backfill_preserves_legacy_outcomes_in_owner_visible_canonical_history(app, client):
    with app.app_context():
        owner = User(
            username='legacy-outcome-owner',
            email='legacy-outcome-owner@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.flush()
        token = 'legacy-outcome-owner-token'
        db.session.add(UserSession(
            user_id=owner.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        action = _legacy_action(owner.id, status='completed')
        db.session.add(action)
        db.session.flush()
        legacy_outcome = ActionOutcome(
            action_id=action.id,
            user_id=owner.id,
            venture_id=None,
            outcome_status='customer_contacted',
            outcome_summary='The customer requested a follow-up.',
            next_recommended_action_type='FOLLOW_UP',
        )
        db.session.add(legacy_outcome)
        db.session.commit()

        result = backfill_legacy_actions(apply=True, limit=10)
        canonical = CanonicalUserAction.query.filter_by(user_id=owner.id).one()
        outcomes = canonical.to_dict()['outcome_data']['legacy_mvp_outcomes']

        assert result['migrated'] == 1
        assert len(outcomes) == 1
        assert outcomes[0]['legacy_outcome_id'] == legacy_outcome.id
        assert outcomes[0]['outcome_status'] == 'customer_contacted'
        assert outcomes[0]['outcome_summary'] == 'The customer requested a follow-up.'
        assert canonical.outcome_summary == 'The customer requested a follow-up.'
        assert canonical.action_data['legacy_mvp_action']['outcomes'] == outcomes
        assert LegacyActionMigrationMap.query.one().legacy_fingerprint

    response = client.get(
        '/api/v1/actions/history',
        headers={'Authorization': f'Bearer {token}'},
    )
    assert response.status_code == 200
    owner_history = response.get_json()['history']
    assert len(owner_history) == 1
    assert owner_history[0]['outcome_data']['legacy_mvp_outcomes'][0]['outcome_summary'] == (
        'The customer requested a follow-up.'
    )


def test_backfill_preserves_policy_snapshot_and_fingerprints_its_source(app):
    with app.app_context():
        owner = User(
            username='legacy-policy-owner',
            email='legacy-policy-owner@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.flush()
        action = _legacy_action(owner.id, status='approved')
        db.session.add(action)
        db.session.flush()
        policy = ActionPermissionPolicy(
            action_id=action.id,
            user_id=owner.id,
            permission_scope='send',
            execution_mode='manual',
            requires_external_effect=True,
            requires_explicit_approval=True,
            allowed_operations_json='["review", "send"]',
        )
        db.session.add(policy)
        db.session.commit()

        result = backfill_legacy_actions(apply=True, limit=10)
        canonical = CanonicalUserAction.query.filter_by(user_id=owner.id).one()
        snapshots = canonical.action_data['legacy_mvp_action']['permission_policies']

        assert result['migrated'] == 1
        assert len(snapshots) == 1
        assert snapshots[0]['legacy_permission_policy_id'] == policy.id
        assert snapshots[0]['allowed_operations'] == ['review', 'send']
        assert snapshots[0]['record_type'] == (
            'historical_source_snapshot_not_active_authorization'
        )
        legacy_fingerprint = LegacyActionMigrationMap.query.one().legacy_fingerprint
        policy_source = [{
            key: getattr(policy, key)
            for key in (
                'id', 'action_id', 'user_id', 'permission_scope',
                'execution_mode', 'requires_external_effect',
                'requires_explicit_approval', 'allowed_operations_json',
                'created_at', 'updated_at',
            )
        }]
        assert legacy_fingerprint == _legacy_fingerprint(
            action, outcomes=[], permission_policies=policy_source,
        )
        assert legacy_fingerprint != _legacy_fingerprint(
            action, outcomes=[], permission_policies=[],
        )


def test_policy_owned_by_different_user_blocks_entire_backfill_batch(app):
    with app.app_context():
        owner = User(
            username='legacy-policy-action-owner',
            email='legacy-policy-action-owner@example.test',
            password_hash='hashed',
        )
        other = User(
            username='legacy-policy-record-owner',
            email='legacy-policy-record-owner@example.test',
            password_hash='hashed',
        )
        db.session.add_all([owner, other])
        db.session.flush()
        action = _legacy_action(owner.id)
        db.session.add(action)
        db.session.flush()
        db.session.add(ActionPermissionPolicy(
            action_id=action.id,
            user_id=other.id,
            permission_scope='prepare',
            execution_mode='manual',
            requires_external_effect=False,
            requires_explicit_approval=True,
            allowed_operations_json='[]',
        ))
        db.session.commit()

        result = backfill_legacy_actions(apply=True, limit=10)

        assert result['eligible'] == 0
        assert result['migrated'] == 0
        assert result['errors'] == [{
            'legacy_action_id': action.id,
            'error_code': 'legacy permission policy owner or action does not match',
        }]
        assert CanonicalUserAction.query.count() == 0
        assert LegacyActionMigrationMap.query.count() == 0


def test_outcome_owned_by_different_user_blocks_entire_backfill_batch(app):
    with app.app_context():
        owner = User(
            username='legacy-outcome-real-owner',
            email='legacy-outcome-real-owner@example.test',
            password_hash='hashed',
        )
        other = User(
            username='legacy-outcome-wrong-owner',
            email='legacy-outcome-wrong-owner@example.test',
            password_hash='hashed',
        )
        db.session.add_all([owner, other])
        db.session.flush()
        action = _legacy_action(owner.id)
        db.session.add(action)
        db.session.flush()
        db.session.add(ActionOutcome(
            action_id=action.id,
            user_id=other.id,
            outcome_status='completed',
        ))
        db.session.commit()

        result = backfill_legacy_actions(apply=True, limit=10)

        assert result['eligible'] == 0
        assert result['migrated'] == 0
        assert result['errors'] == [{
            'legacy_action_id': action.id,
            'error_code': 'legacy outcome owner or action does not match',
        }]
        assert CanonicalUserAction.query.count() == 0
        assert LegacyActionMigrationMap.query.count() == 0


def test_cli_requires_explicit_confirmation_before_writing(app):
    with app.app_context():
        owner = User(
            username='legacy-action-cli',
            email='legacy-action-cli@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.flush()
        db.session.add(_legacy_action(owner.id))
        db.session.commit()

    runner = app.test_cli_runner()
    dry_run = runner.invoke(args=['migrate-legacy-mvp-actions'])
    assert dry_run.exit_code == 0
    assert 'mode: dry-run' in dry_run.output

    unconfirmed_apply = runner.invoke(
        args=['migrate-legacy-mvp-actions', '--apply']
    )
    assert unconfirmed_apply.exit_code != 0
    assert 'requires --confirm MIGRATE_LEGACY_MVP_ACTIONS' in unconfirmed_apply.output

    with app.app_context():
        assert CanonicalUserAction.query.count() == 0
        assert LegacyActionMigrationMap.query.count() == 0

    confirmed_apply = runner.invoke(args=[
        'migrate-legacy-mvp-actions',
        '--apply',
        '--confirm', 'MIGRATE_LEGACY_MVP_ACTIONS',
    ])
    assert confirmed_apply.exit_code == 0
    assert 'mode: apply' in confirmed_apply.output
    with app.app_context():
        assert CanonicalUserAction.query.count() == 1
        assert LegacyActionMigrationMap.query.count() == 1


def test_reconcile_post_backfill_outcome_and_policy_gates_idempotently(app, client):
    with app.app_context():
        owner = User(
            username='legacy-reconcile-owner',
            email='legacy-reconcile-owner@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.flush()
        token = 'legacy-reconcile-owner-token'
        db.session.add(UserSession(
            user_id=owner.id,
            session_token=token,
            expires_at=datetime.utcnow() + timedelta(hours=1),
        ))
        open_action = _legacy_action(owner.id, status='approved')
        db.session.add(open_action)
        db.session.commit()

        before_backfill = assess_legacy_action_migration_gates()
        assert before_backfill['unmigrated_actions'] == 1
        assert before_backfill['open_legacy_actions'] == 1
        assert before_backfill['open_actions_without_equivalent_policy'] == 1
        assert before_backfill['gates_satisfied'] is False

        assert backfill_legacy_actions(apply=True, limit=10)['migrated'] == 1
        assert assess_legacy_action_migration_gates()['gates_satisfied'] is True

        # Simulate post-backfill legacy writes via compatibility routes
        db.session.add(ActionOutcome(
            action_id=open_action.id,
            user_id=owner.id,
            venture_id=None,
            outcome_status='completed',
            outcome_summary='Late legacy outcome synced to canonical history.',
            next_recommended_action_type='FOLLOW_UP',
        ))
        db.session.add(ActionPermissionPolicy(
            action_id=open_action.id,
            user_id=owner.id,
            permission_scope='send',
            execution_mode='manual',
            requires_external_effect=True,
            requires_explicit_approval=True,
            allowed_operations_json='["review", "send"]',
        ))
        db.session.commit()

        stale_gates = assess_legacy_action_migration_gates()
        assert stale_gates['stale_migrated_actions'] == 1
        assert stale_gates['open_actions_without_equivalent_policy'] == 1
        assert stale_gates['gates_satisfied'] is False

        dry_run = reconcile_migrated_legacy_actions(apply=False, limit=10)
        assert dry_run == {'scanned': 1, 'stale': 1, 'reconciled': 0, 'errors': []}

        applied = reconcile_migrated_legacy_actions(apply=True, limit=10)
        assert applied == {'scanned': 1, 'stale': 1, 'reconciled': 1, 'errors': []}

        rerun = reconcile_migrated_legacy_actions(apply=True, limit=10)
        assert rerun == {'scanned': 1, 'stale': 0, 'reconciled': 0, 'errors': []}

        final_gates = assess_legacy_action_migration_gates()
        assert final_gates['gates_satisfied'] is True
        assert final_gates['stale_migrated_actions'] == 0
        assert final_gates['open_actions_without_equivalent_policy'] == 0

    history_resp = client.get(
        '/api/v1/actions/history',
        headers={'Authorization': f'Bearer {token}'},
    )
    assert history_resp.status_code == 200
    items = history_resp.get_json()['history']
    assert len(items) == 1
    assert items[0]['outcome_data']['legacy_mvp_outcomes'][0]['outcome_summary'] == (
        'Late legacy outcome synced to canonical history.'
    )


def test_reconcile_rejects_cross_owner_outcome_without_mutating_canonical(app):
    with app.app_context():
        owner = User(
            username='legacy-reconcile-a',
            email='legacy-reconcile-a@example.test',
            password_hash='hashed',
        )
        other = User(
            username='legacy-reconcile-b',
            email='legacy-reconcile-b@example.test',
            password_hash='hashed',
        )
        db.session.add_all([owner, other])
        db.session.flush()
        action = _legacy_action(owner.id, status='approved')
        db.session.add(action)
        db.session.commit()

        assert backfill_legacy_actions(apply=True, limit=10)['migrated'] == 1
        canonical = CanonicalUserAction.query.filter_by(user_id=owner.id).one()
        original_audit_len = len(canonical.audit_trail or [])

        db.session.add(ActionOutcome(
            action_id=action.id,
            user_id=other.id,
            venture_id=None,
            outcome_status='completed',
            outcome_summary='Unauthorized cross-owner outcome',
        ))
        db.session.commit()

        result = reconcile_migrated_legacy_actions(apply=True, limit=10)
        assert result['reconciled'] == 0
        assert result['errors'] == [{
            'legacy_action_id': action.id,
            'error_code': 'legacy outcome owner or action does not match',
        }]
        refreshed = CanonicalUserAction.query.filter_by(user_id=owner.id).one()
        assert refreshed.outcome_data is None
        assert len(refreshed.audit_trail or []) == original_audit_len
