from src.services.path_decision_engine import (
    PathDecisionEngine,
    PRIORITY_BUSINESS_MODEL,
    PRIORITY_COMMUNICATION,
    PRIORITY_MARKET_EVIDENCE,
    PRIORITY_SUPPORT_CAPABILITY,
)
from src.services.venture_priority_order import get_routing_priority_order
from src.services.venture_state_service import VentureStateService
from src.services.venture_readiness_signals import (
    _business_model_level,
    _market_validity_level,
    resolve_persisted_venture_readiness,
)
from src.services.phase1_rule_engine import (
    LEVEL_HARD_BLOCK,
    LEVEL_OK,
    LEVEL_SOFT_BLOCK,
    LEVEL_WARNING,
)
from src.models.assessment import User, db
from src.models.mvp_infrastructure import FounderReadinessProfile, Venture
from src.models.business_pillars import BusinessPillarsBlueprint
from src.models.market_research import MarketValidityReport
from src.models.venture_record import VentureRecord
from src.routes.routing import _trusted_readiness_dimensions


def _healthy_profile(**overrides):
    profile = {
        'overall_readiness_level': 0,
        'legal_employment_level': 0,
        'financial_level': 0,
        'personal_stability_level': 0,
        'idea_clarity_level': 0,
        'market_validity_level': 0,
        'business_model_level': 0,
        'time_capacity_level': 0,
        'active_blockers': [],
        'dimensions': {},
    }
    profile.update(overrides)
    return profile


def test_canonical_order_has_one_contiguous_eleven_tier_sequence():
    priorities = get_routing_priority_order()

    assert [priority for priority, _label in priorities] == list(range(1, 12))
    assert len({label for _priority, label in priorities}) == 11


def test_path_decision_routes_to_business_model_gap_before_capacity_or_default():
    decision = PathDecisionEngine().evaluate_routing(
        _healthy_profile(business_model_level=4), {}, current_phase=2,
    )

    assert decision.priority_level == PRIORITY_BUSINESS_MODEL
    assert decision.next_action.type == 'BUSINESS_MODEL_REVIEW'


def test_path_decision_routes_to_assessed_support_gap():
    decision = PathDecisionEngine().evaluate_routing(
        _healthy_profile(dimensions={
            'support_network': {'status': 'weak', 'confidence': 'medium'},
        }), {}, current_phase=2,
    )

    assert decision.priority_level == PRIORITY_SUPPORT_CAPABILITY
    assert decision.next_action.type == 'FIND_MENTOR_OR_CAPABILITY'


def test_path_decision_uses_communication_tier_only_for_confident_assessment():
    engine = PathDecisionEngine()
    weak_but_uncertain = engine.evaluate_routing(
        _healthy_profile(dimensions={
            'communication_ability': {'status': 'weak', 'confidence': 'low'},
        }), {}, current_phase=2,
    )
    assessed_gap = engine.evaluate_routing(
        _healthy_profile(dimensions={
            'support_network': {'status': 'adequate', 'confidence': 'medium'},
            'communication_ability': {'status': 'weak', 'confidence': 'medium'},
        }), {}, current_phase=2,
    )

    # High self-reported readiness without verified corroborating signals is
    # routed to verification, not allowed to fall through to normal progression.
    assert weak_but_uncertain.priority_level == 10
    assert weak_but_uncertain.overperformance_signal == 'POLISHED_UNREALITY'
    assert assessed_gap.priority_level == PRIORITY_COMMUNICATION
    assert assessed_gap.next_action.type == 'PRACTICE_VENTURE_COMMUNICATION'


def test_venture_state_uses_shared_order_to_break_equal_severity_blocker_ties():
    phase_gates = {}
    blockers = [
        {'id': 'business', 'type': 'BUSINESS_MODEL', 'dimension': 'business_model', 'level': 4},
        {'id': 'legal', 'type': 'LEGAL', 'dimension': 'legal_employment', 'level': 4},
    ]

    action = VentureStateService()._compute_next_action(
        user_id=1,
        phase_gates=phase_gates,
        blockers=blockers,
        evidence_summary={},
        current_phase_num=1,
    )

    assert action['blocker_id'] == 'legal'


def test_venture_state_applies_canonical_priority_before_blocker_severity():
    blockers = [
        {'id': 'business', 'type': 'BUSINESS_MODEL', 'dimension': 'business_model', 'level': 5},
        {'id': 'legal', 'type': 'LEGAL', 'dimension': 'legal_employment', 'level': 4},
    ]

    action = VentureStateService()._compute_next_action(
        user_id=1,
        phase_gates={},
        blockers=blockers,
        evidence_summary={},
        current_phase_num=1,
    )

    assert action['blocker_id'] == 'legal'


def test_routing_dimensions_are_limited_to_the_users_active_venture(client):
    user = User(
        username='priority-dimensions-owner',
        email='priority-dimensions-owner@example.test',
        password_hash='test-only-hash',
    )
    other_user = User(
        username='priority-dimensions-other',
        email='priority-dimensions-other@example.test',
        password_hash='test-only-hash',
    )
    db.session.add_all([user, other_user])
    db.session.flush()
    active_venture = Venture(user_id=user.id, venture_name='Active', status='ACTIVE')
    archived_venture = Venture(user_id=user.id, venture_name='Archived', status='ARCHIVED')
    other_users_venture = Venture(user_id=other_user.id, venture_name='Other', status='ACTIVE')
    db.session.add_all([active_venture, archived_venture, other_users_venture])
    db.session.flush()

    active_profile = FounderReadinessProfile(user_id=user.id, venture_id=active_venture.id)
    active_profile.set_dimension('communication_ability', {
        'status': 'weak', 'confidence': 'medium',
    })
    archived_profile = FounderReadinessProfile(user_id=user.id, venture_id=archived_venture.id)
    archived_profile.set_dimension('communication_ability', {
        'status': 'critical', 'confidence': 'high',
    })
    other_profile = FounderReadinessProfile(user_id=other_user.id, venture_id=other_users_venture.id)
    other_profile.set_dimension('communication_ability', {
        'status': 'critical', 'confidence': 'high',
    })
    db.session.add_all([active_profile, archived_profile, other_profile])
    db.session.commit()

    dimensions = _trusted_readiness_dimensions(user.id)

    assert dimensions['communication_ability'] == {
        'status': 'weak', 'confidence': 'medium',
    }


def test_routing_dimensions_are_unknown_without_an_active_venture(client):
    user = User(
        username='priority-dimensions-no-active',
        email='priority-dimensions-no-active@example.test',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.flush()
    archived_venture = Venture(user_id=user.id, venture_name='Archived', status='ARCHIVED')
    db.session.add(archived_venture)
    db.session.flush()
    profile = FounderReadinessProfile(user_id=user.id, venture_id=archived_venture.id)
    profile.set_dimension('communication_ability', {
        'status': 'critical', 'confidence': 'high',
    })
    db.session.add(profile)
    db.session.commit()

    assert _trusted_readiness_dimensions(user.id) == {}


def test_market_report_score_uses_existing_phase3_recommendation_bands():
    assert [_market_validity_level({'validity_score': score}) for score in (70, 69, 45, 44, 25, 24)] == [
        LEVEL_OK, LEVEL_WARNING, LEVEL_WARNING, LEVEL_SOFT_BLOCK,
        LEVEL_SOFT_BLOCK, LEVEL_HARD_BLOCK,
    ]
    assert _market_validity_level({'validity_score': True}) is None
    assert _market_validity_level({'validity_score': 101}) is None


def test_business_model_uses_saved_coherence_not_missing_data_as_a_score():
    assert _business_model_level({'is_coherent': True}, False) == LEVEL_OK
    assert _business_model_level({'is_coherent': False}, True) == LEVEL_HARD_BLOCK
    assert _business_model_level({}, False) is None
    assert _business_model_level({}, True) == LEVEL_OK
    assert _business_model_level({}, None) is None


def test_phase3_and_phase4_signals_follow_only_current_active_venture(client):
    user = User(
        username='readiness-signal-owner',
        email='readiness-signal-owner@example.test',
        password_hash='test-only-hash',
    )
    other_user = User(
        username='readiness-signal-other',
        email='readiness-signal-other@example.test',
        password_hash='test-only-hash',
    )
    db.session.add_all([user, other_user])
    db.session.flush()
    venture = VentureRecord(user_id=user.id, version=1, is_active=True, status='VALIDATED')
    archived_venture = VentureRecord(user_id=user.id, version=2, is_active=False, status='ARCHIVED')
    other_venture = VentureRecord(user_id=other_user.id, version=1, is_active=True, status='VALIDATED')
    db.session.add_all([venture, archived_venture, other_venture])
    db.session.flush()

    db.session.add_all([
        MarketValidityReport(
            user_id=user.id, venture_id=venture.id,
            report_data={'validity_score': 20, 'final_recommendation': 'PIVOT_OR_STOP'},
        ),
        MarketValidityReport(
            user_id=user.id, venture_id=archived_venture.id,
            report_data={'validity_score': 90, 'final_recommendation': 'PROCEED_TO_PHASE4'},
        ),
        MarketValidityReport(
            user_id=other_user.id, venture_id=other_venture.id,
            report_data={'validity_score': 90, 'final_recommendation': 'PROCEED_TO_PHASE4'},
        ),
        BusinessPillarsBlueprint(
            user_id=user.id, venture_id=venture.id,
            blueprint_data={'is_coherent': False}, ready_for_concept_testing=False,
        ),
        BusinessPillarsBlueprint(
            user_id=other_user.id, venture_id=other_venture.id,
            blueprint_data={'is_coherent': True}, ready_for_concept_testing=True,
        ),
    ])
    db.session.commit()

    readiness = resolve_persisted_venture_readiness(user.id)
    assert readiness == {
        'market_validity_level': LEVEL_HARD_BLOCK,
        'business_model_level': LEVEL_HARD_BLOCK,
    }

    decision = PathDecisionEngine().evaluate_routing(
        _healthy_profile(**readiness), {}, current_phase=3,
    )
    assert decision.priority_level == PRIORITY_MARKET_EVIDENCE
    assert decision.next_action.type == 'CUSTOMER_DISCOVERY'

    # Improve only the persisted Phase 3 report. The route should now get past
    # the market-evidence gate and expose the still-incoherent Phase 4 model.
    report = MarketValidityReport.query.filter_by(
        user_id=user.id, venture_id=venture.id,
    ).one()
    report.report_data = {
        'validity_score': 90,
        'final_recommendation': 'PROCEED_TO_PHASE4',
    }
    db.session.commit()
    updated_readiness = resolve_persisted_venture_readiness(user.id)
    decision = PathDecisionEngine().evaluate_routing(
        _healthy_profile(**updated_readiness), {}, current_phase=3,
    )
    assert updated_readiness['market_validity_level'] == LEVEL_OK
    assert decision.priority_level == PRIORITY_BUSINESS_MODEL
    assert decision.next_action.type == 'BUSINESS_MODEL_REVIEW'


def test_invalidated_and_outdated_phase_reports_do_not_drive_routing(client):
    user = User(
        username='readiness-signal-stale',
        email='readiness-signal-stale@example.test',
        password_hash='test-only-hash',
    )
    db.session.add(user)
    db.session.flush()
    venture = VentureRecord(user_id=user.id, version=1, is_active=True, status='VALIDATED')
    db.session.add(venture)
    db.session.flush()
    db.session.add_all([
        MarketValidityReport(
            user_id=user.id, venture_id=venture.id,
            report_data={'validity_score': 10}, deliverable_status='OUTDATED',
        ),
        BusinessPillarsBlueprint(
            user_id=user.id, venture_id=venture.id,
            blueprint_data={'is_coherent': False}, ready_for_concept_testing=False,
            deliverable_status='OUTDATED',
        ),
    ])
    db.session.commit()

    assert resolve_persisted_venture_readiness(user.id) == {}
