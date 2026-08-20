from types import SimpleNamespace

import pytest
from sqlalchemy.orm import Query

from src.models.assessment import User, db
from src.models.business_pillars import BusinessPillarsData
from src.models.market_research import MarketValidityReport
from src.models.venture_record import VentureRecord
from src.models.vos_records import AssumptionRecord
from src.routes import phase3, phase4, phase5
from src.services.phase_gate_evaluator import PhaseGateEvaluator
from src.services.progress_dashboard_service import PHASE_NEXT_STEP


def _seed_active_venture(app):
    with app.app_context():
        user = User(
            username='assumption-provenance-owner',
            email='assumption-provenance-owner@example.com',
            password_hash='hashed',
        )
        db.session.add(user)
        db.session.flush()
        venture = VentureRecord(
            user_id=user.id,
            is_active=True,
            venture_type='FORPROFIT',
            status='CLARIFIED',
        )
        db.session.add(venture)
        db.session.commit()
        return user.id, venture.id


def _disable_submit_side_effects(monkeypatch, route_module, user_id):
    monkeypatch.setattr(
        route_module,
        'verify_session_token',
        lambda: (SimpleNamespace(id=user_id), None, None, None),
    )
    monkeypatch.setattr(route_module, 'require_phase_unlocked', lambda *_args: None)
    monkeypatch.setattr(
        route_module,
        '_evaluate_phase_gates',
        lambda *_args, **_kwargs: {
            'required_gates': [],
            'all_required_met': True,
        },
    )
    monkeypatch.setattr(
        'src.utils.action_loop.create_phase_action',
        lambda **_kwargs: None,
    )


def _seed_prior_matching_assumption(
    app,
    user_id,
    *,
    phase,
    assumption_text,
    source_version,
):
    with app.app_context():
        prior_venture = VentureRecord(
            user_id=user_id,
            is_active=False,
            venture_type='FORPROFIT',
            status='CLARIFIED',
        )
        db.session.add(prior_venture)
        db.session.flush()
        db.session.add(AssumptionRecord(
            user_id=user_id,
            venture_id=prior_venture.id,
            phase=phase,
            assumption_text=assumption_text,
            assumption_type='HYPOTHESIS',
            status='UNTESTED',
            provenance='SYSTEM_RULE',
            source_version=source_version,
        ))
        db.session.commit()
        return prior_venture.id


def _track_assumption_locks(monkeypatch, route_module):
    lock_events = []
    original_with_for_update = Query.with_for_update
    original_owner_lock = route_module.lock_user_rows_for_update

    def track_owner_lock(user_ids, *args, **kwargs):
        lock_events.append('owner')
        return original_owner_lock(user_ids, *args, **kwargs)

    def track_lock(query, *args, **kwargs):
        if query.column_descriptions[0].get('entity') is VentureRecord:
            lock_events.append('venture')
        return original_with_for_update(query, *args, **kwargs)

    monkeypatch.setattr(route_module, 'lock_user_rows_for_update', track_owner_lock)
    monkeypatch.setattr(Query, 'with_for_update', track_lock)
    return lock_events


def test_phase3_validation_gaps_are_system_hypotheses(app, client, monkeypatch):
    user_id, venture_id = _seed_active_venture(app)
    _disable_submit_side_effects(monkeypatch, phase3, user_id)
    repeated_gap = 'Target buyers have not confirmed recurring urgency.'
    prior_venture_id = _seed_prior_matching_assumption(
        app,
        user_id,
        phase=3,
        assumption_text=repeated_gap,
        source_version='phase3_validation_gap_rule_v1',
    )
    monkeypatch.setattr(
        phase3._svc,
        'generate_market_validity_report',
        lambda **_kwargs: {
            'ready_for_business_pillars': False,
            'validity_score': 20,
            'validation_gaps': [
                repeated_gap,
                'Pricing willingness remains untested with real customers.',
            ],
        },
    )
    monkeypatch.setattr(
        'src.routes.venture_state.trigger_state_refresh',
        lambda *_args, **_kwargs: None,
    )
    lock_events = _track_assumption_locks(monkeypatch, phase3)

    response = client.post('/api/v1/phase3/submit')
    repeat_response = client.post('/api/v1/phase3/submit')

    assert response.status_code == 200
    assert repeat_response.status_code == 200
    assert lock_events == [
        'venture', 'owner', 'venture',
        'venture', 'owner', 'venture',
    ]
    with app.app_context():
        records = AssumptionRecord.query.filter_by(
            user_id=user_id,
            venture_id=venture_id,
            phase=3,
        ).all()
        assert len(records) == 2
        assert {record.assumption_type for record in records} == {'HYPOTHESIS'}
        assert {record.provenance for record in records} == {'SYSTEM_RULE'}
        assert {record.source_version for record in records} == {
            'phase3_validation_gap_rule_v1'
        }
        repeated_records = AssumptionRecord.query.filter_by(
            user_id=user_id,
            phase=3,
            assumption_text=repeated_gap,
            source_version='phase3_validation_gap_rule_v1',
        ).all()
        assert {record.venture_id for record in repeated_records} == {
            prior_venture_id,
            venture_id,
        }


def test_phase4_blueprint_gaps_are_system_hypotheses(app, client, monkeypatch):
    user_id, venture_id = _seed_active_venture(app)
    repeated_gap = 'Pricing willingness remains untested with real customers.'
    prior_venture_id = _seed_prior_matching_assumption(
        app,
        user_id,
        phase=4,
        assumption_text=repeated_gap,
        source_version='phase4_blueprint_gap_rule_v1',
    )
    with app.app_context():
        db.session.add_all([
            MarketValidityReport(
                user_id=user_id,
                venture_id=venture_id,
                report_data={'validity_score': 20},
            ),
            BusinessPillarsData(
                user_id=user_id,
                venture_id=venture_id,
                pillars={
                    'value_proposition': 'Faster founder decisions',
                    'customer_structure': 'Independent founders',
                    'revenue_model': 'Monthly subscription',
                    'cost_structure': 'Software and support costs',
                    'strategic_risks': (
                        'Founders may not return often enough to retain.'
                    ),
                },
            ),
        ])
        db.session.commit()
    _disable_submit_side_effects(monkeypatch, phase4, user_id)
    monkeypatch.setattr(
        phase4._svc,
        'assess_coherence',
        lambda _pillars: {
            'coherence_score': 20,
            'is_coherent': False,
            'gaps': [],
        },
    )
    monkeypatch.setattr(
        phase4._svc,
        'generate_blueprint',
        lambda **_kwargs: {
            'ready_for_concept_testing': False,
            'pricing_funding_assumptions': repeated_gap,
            'major_risks': '',
        },
    )
    lock_events = _track_assumption_locks(monkeypatch, phase4)

    response = client.post('/api/v1/phase4/submit')
    repeat_response = client.post('/api/v1/phase4/submit')

    assert response.status_code == 200
    assert repeat_response.status_code == 200
    assert lock_events == [
        'owner', 'venture', 'owner', 'venture',
        'owner', 'venture', 'owner', 'venture',
    ]
    with app.app_context():
        records = AssumptionRecord.query.filter_by(
            user_id=user_id,
            venture_id=venture_id,
            phase=4,
        ).all()
        assert len(records) == 1
        assert {record.assumption_type for record in records} == {'HYPOTHESIS'}
        assert {record.provenance for record in records} == {'SYSTEM_RULE'}
        assert {record.source_version for record in records} == {
            'phase4_blueprint_gap_rule_v1'
        }
        repeated_records = AssumptionRecord.query.filter_by(
            user_id=user_id,
            phase=4,
            assumption_text=repeated_gap,
            source_version='phase4_blueprint_gap_rule_v1',
        ).all()
        assert {record.venture_id for record in repeated_records} == {
            prior_venture_id,
            venture_id,
        }


@pytest.mark.parametrize(
    ('route_module', 'phase_number'),
    ((phase3, 3), (phase4, 4), (phase5, 5)),
)
def test_phase_gate_response_fails_closed_when_evaluation_is_unavailable(
    monkeypatch,
    route_module,
    phase_number,
):
    def fail_evaluation(*_args, **_kwargs):
        raise RuntimeError('simulated gate evaluator failure')

    monkeypatch.setattr(PhaseGateEvaluator, 'evaluate_all', fail_evaluation)

    assert route_module._evaluate_phase_gates(17, 23, phase_number) == {
        'required_gates': [],
        'all_required_met': False,
        'evaluation_status': 'UNAVAILABLE',
    }


def test_phase4_dashboard_copy_names_its_real_input():
    next_step = PHASE_NEXT_STEP['business_pillars']

    assert 'generated from your Phase 4 responses' in next_step
    assert 'AI-generated' not in next_step
