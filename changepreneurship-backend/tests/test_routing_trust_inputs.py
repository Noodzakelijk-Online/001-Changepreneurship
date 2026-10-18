from datetime import datetime, timedelta
from types import SimpleNamespace

from src.models.assessment import Assessment, User, db
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.market_research import MarketValidityReport
from src.models.venture_record import VentureRecord
from src.routes import routing as routing_route
from src.services.phase1_rule_engine import LEVEL_HARD_BLOCK


def test_routing_uses_persisted_assessment_timing_not_client_metadata(
    client, monkeypatch,
):
    user = User(
        username='routing-trust-inputs',
        email='routing-trust-inputs@example.test',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.flush()

    completed_at = datetime.utcnow()
    db.session.add(Assessment(
        user_id=user.id,
        phase_id='self_discovery',
        phase_name='Self Discovery',
        started_at=completed_at - timedelta(seconds=240),
        completed_at=completed_at,
        is_completed=True,
        progress_percentage=100,
    ))
    db.session.commit()

    monkeypatch.setattr(
        routing_route,
        'verify_session_token',
        lambda: (user, None, None, 200),
    )
    captured = {}

    def evaluate_routing(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace()

    monkeypatch.setattr(
        routing_route,
        '_path_engine',
        SimpleNamespace(evaluate_routing=evaluate_routing),
    )
    monkeypatch.setattr(routing_route, '_serialise_decision', lambda _decision: {})
    monkeypatch.setattr(routing_route, '_persist_blocker_events', lambda *_args: None)

    response = client.post('/api/v1/routing/evaluate', json={
        'current_phase': 1,
        'responses': {},
        'session_data': {
            'completion_time_seconds': 1,
            'answers_look_optimised': True,
            'weekly_hours_reported': 999,
            'overperformance_components': {
                'self_report_quality': 100,
                'internal_consistency': 100,
                'behavioral_completion': 100,
                'external_evidence': 100,
                'longitudinal_reliability': 100,
            },
        },
    })

    assert response.status_code == 200
    assert captured['session_data'] == {'completion_time_seconds': 240}


def test_overperformance_timing_ignores_impossible_persisted_interval(client):
    user = User(
        username='routing-invalid-assessment-timing',
        email='routing-invalid-assessment-timing@example.test',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.flush()
    now = datetime.utcnow()
    db.session.add(Assessment(
        user_id=user.id,
        phase_id='self_discovery',
        phase_name='Self Discovery',
        started_at=now,
        completed_at=now - timedelta(seconds=1),
        is_completed=True,
        progress_percentage=100,
    ))
    db.session.commit()

    assert routing_route._trusted_overperformance_session_data(user.id, 1) == {}


def test_routing_rejects_phase_numbers_outside_the_canonical_journey(
    client, monkeypatch,
):
    user = User(
        username='routing-invalid-phase',
        email='routing-invalid-phase@example.test',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.commit()
    monkeypatch.setattr(
        routing_route,
        'verify_session_token',
        lambda: (user, None, None, 200),
    )

    response = client.post('/api/v1/routing/evaluate', json={'current_phase': 8})

    assert response.status_code == 400
    assert response.get_json()['error'] == 'current_phase must be an integer from 1 to 7'


def test_routing_rejects_fractional_phase_numbers(client, monkeypatch):
    user = User(
        username='routing-fractional-phase',
        email='routing-fractional-phase@example.test',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.commit()
    monkeypatch.setattr(
        routing_route,
        'verify_session_token',
        lambda: (user, None, None, 200),
    )

    response = client.post('/api/v1/routing/evaluate', json={'current_phase': 1.5})

    assert response.status_code == 400
    assert response.get_json()['error'] == 'current_phase must be an integer from 1 to 7'


def test_routing_uses_current_phase3_and_phase4_evidence_not_phase1_placeholders(
    client, monkeypatch,
):
    user = User(
        username='routing-persisted-market-signals',
        email='routing-persisted-market-signals@example.test',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.flush()
    venture = VentureRecord(
        user_id=user.id,
        version=1,
        is_active=True,
        status='VALIDATED',
    )
    db.session.add(venture)
    db.session.flush()
    db.session.add_all([
        MarketValidityReport(
            user_id=user.id,
            venture_id=venture.id,
            report_data={'validity_score': 10, 'final_recommendation': 'PIVOT_OR_STOP'},
        ),
        BusinessPillarsBlueprint(
            user_id=user.id,
            venture_id=venture.id,
            blueprint_data={'is_coherent': False},
            ready_for_concept_testing=False,
        ),
    ])
    db.session.commit()

    monkeypatch.setattr(
        routing_route,
        'verify_session_token',
        lambda: (user, None, None, 200),
    )
    captured = {}

    def evaluate_routing(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace()

    monkeypatch.setattr(
        routing_route,
        '_path_engine',
        SimpleNamespace(evaluate_routing=evaluate_routing),
    )
    monkeypatch.setattr(routing_route, '_serialise_decision', lambda _decision: {})
    monkeypatch.setattr(routing_route, '_persist_blocker_events', lambda *_args: None)

    response = client.post('/api/v1/routing/evaluate', json={'current_phase': 3})

    assert response.status_code == 200
    assert captured['founder_profile']['market_validity_level'] == LEVEL_HARD_BLOCK
    assert captured['founder_profile']['business_model_level'] == LEVEL_HARD_BLOCK
