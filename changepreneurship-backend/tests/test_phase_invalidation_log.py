from datetime import datetime

from src.models.assessment import User, db
from src.models.ecosystem import PhaseInvalidationLog, VentureStateSnapshot
from src.services.venture_state_service import VentureStateService


def _phase_state(source_status, target_effective_status):
    gates = {
        'self_discovery': {'status': 'VALIDATED_COMPLETE'},
        'idea_discovery': {'status': 'VALIDATED_COMPLETE'},
        'market_research': {'status': source_status},
        'business_pillars': {'status': 'BLOCKED' if source_status != 'VALIDATED_COMPLETE' else 'VALIDATED_COMPLETE'},
    }
    return {
        'venture_id': None,
        'phase_gates': gates,
        'deliverables': {
            'phase_4': {
                'exists': True,
                'status': 'APPROVED' if target_effective_status == 'APPROVED' else 'STALE',
                'effective_status': target_effective_status,
                'stale_reasons': [] if target_effective_status == 'APPROVED' else [
                    'Phase gate regressed — deliverable is not supported by current validated state.'
                ],
                'model': 'BusinessPillarsBlueprint',
            },
        },
        'blockers': [],
        'stale_evidence': [],
        'next_required_action': None,
        'computed_at': datetime.utcnow().isoformat(),
    }


def test_snapshot_refresh_appends_cross_phase_invalidation_once_and_exposes_history(app):
    with app.app_context():
        owner = User(
            username='phase_invalidation_owner',
            email='phase-invalidation@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.flush()
        snapshot = VentureStateSnapshot(
            user_id=owner.id,
            venture_id=None,
            snapshot_data=_phase_state('VALIDATED_COMPLETE', 'APPROVED'),
            invalidated_items=[],
        )
        db.session.add(snapshot)
        db.session.commit()

        regressed_state = _phase_state('DRAFT_COMPLETE', 'OUTDATED')
        VentureStateService()._persist_snapshot(owner.id, regressed_state)

        entries = PhaseInvalidationLog.query.filter_by(user_id=owner.id).all()
        assert len(entries) == 1
        assert entries[0].source_phase == 3
        assert entries[0].target_phase == 4
        assert entries[0].target_table == 'BusinessPillarsBlueprint'
        assert 'Phase 3 gate regressed' in entries[0].reason

        persisted = VentureStateSnapshot.query.filter_by(user_id=owner.id).one()
        assert persisted.invalidated_items == [entries[0].to_dict()]
        assert regressed_state['invalidated_items'] == persisted.invalidated_items

        # Recomputing unchanged state refreshes the cached history but does not
        # duplicate the transition event.
        VentureStateService()._persist_snapshot(owner.id, _phase_state('DRAFT_COMPLETE', 'OUTDATED'))
        assert PhaseInvalidationLog.query.filter_by(user_id=owner.id).count() == 1


def test_no_baseline_or_non_cross_phase_staleness_does_not_invent_an_invalidation(app):
    with app.app_context():
        owner = User(
            username='phase_invalidation_first_state',
            email='phase-invalidation-first@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.commit()

        first_state = _phase_state('DRAFT_COMPLETE', 'OUTDATED')
        VentureStateService()._persist_snapshot(owner.id, first_state)
        assert PhaseInvalidationLog.query.filter_by(user_id=owner.id).count() == 0

        approved_state = _phase_state('VALIDATED_COMPLETE', 'APPROVED')
        VentureStateService()._persist_snapshot(owner.id, approved_state)
        own_gate_changed_only = _phase_state('VALIDATED_COMPLETE', 'OUTDATED')
        own_gate_changed_only['phase_gates']['business_pillars']['status'] = 'BLOCKED'
        VentureStateService()._persist_snapshot(owner.id, own_gate_changed_only)
        assert PhaseInvalidationLog.query.filter_by(user_id=owner.id).count() == 0


def test_failed_snapshot_transaction_does_not_return_uncommitted_invalidation(app, monkeypatch):
    with app.app_context():
        owner = User(
            username='phase_invalidation_commit_failure',
            email='phase-invalidation-failure@example.test',
            password_hash='hashed',
        )
        db.session.add(owner)
        db.session.flush()
        db.session.add(VentureStateSnapshot(
            user_id=owner.id,
            venture_id=None,
            snapshot_data=_phase_state('VALIDATED_COMPLETE', 'APPROVED'),
            invalidated_items=[],
        ))
        db.session.commit()

        def fail_commit():
            raise RuntimeError('simulated database commit failure')

        monkeypatch.setattr(db.session, 'commit', fail_commit)
        candidate = _phase_state('DRAFT_COMPLETE', 'OUTDATED')
        VentureStateService()._persist_snapshot(owner.id, candidate)
        assert candidate['invalidated_items'] == []

        monkeypatch.undo()
        assert PhaseInvalidationLog.query.filter_by(user_id=owner.id).count() == 0
        persisted = VentureStateSnapshot.query.filter_by(user_id=owner.id).one()
        assert persisted.snapshot_data['phase_gates']['market_research']['status'] == 'VALIDATED_COMPLETE'
