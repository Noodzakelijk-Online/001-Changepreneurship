from src.models.assessment import User, db
from src.models.legacy_action_migration import LegacyActionMigrationMap
from src.models.mvp_infrastructure import UserAction as LegacyUserAction
from src.models.user_action import UserAction as CanonicalUserAction
from src.services.legacy_action_migration import backfill_legacy_actions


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
