from src.services.overperformance_verification import (
    MIN_EXTERNAL_EVIDENCE_SCORE,
    OVERPERFORMANCE_COMPONENT_WEIGHTS,
    VERIFIED_OVERPERFORMANCE_MIN_SCORE,
    score_overperformance_verification,
)
from src.services.path_decision_engine import (
    OVERPERFORMANCE_GENUINE,
    OVERPERFORMANCE_POLISHED,
    ROUTE_REAL_WORLD_TASK,
    PathDecisionEngine,
    PRIORITY_STABILITY,
)


def test_weighted_formula_uses_the_ceo_component_weights_and_external_evidence_floor():
    result = score_overperformance_verification({
        'self_report_quality': 100,
        'internal_consistency': 80,
        'behavioral_completion': 50,
        'external_evidence': 90,
        'longitudinal_reliability': 70,
    })

    assert sum(OVERPERFORMANCE_COMPONENT_WEIGHTS.values()) == 100
    assert OVERPERFORMANCE_COMPONENT_WEIGHTS == {
        'self_report_quality': 25,
        'internal_consistency': 20,
        'behavioral_completion': 20,
        'external_evidence': 25,
        'longitudinal_reliability': 10,
    }
    assert result.weighted_score == 80.5
    assert result.is_complete is True
    assert result.is_verified is True


def test_unknown_or_invalid_component_scores_never_count_as_verified():
    result = score_overperformance_verification({
        'self_report_quality': 100,
        'internal_consistency': 100,
        'behavioral_completion': 100,
        'external_evidence': 100,
        'longitudinal_reliability': None,
    })

    assert result.weighted_score is None
    assert result.observed_weight == 90
    assert result.missing_components == ('longitudinal_reliability',)
    assert result.is_complete is False
    assert result.is_verified is False


def test_approved_thresholds_allow_exact_minimum_total_and_external_evidence():
    result = score_overperformance_verification({
        'self_report_quality': 100,
        'internal_consistency': 100,
        'behavioral_completion': 50,
        'external_evidence': MIN_EXTERNAL_EVIDENCE_SCORE,
        'longitudinal_reliability': 50,
    })

    assert VERIFIED_OVERPERFORMANCE_MIN_SCORE == 75
    assert result.weighted_score == 75
    assert result.is_verified is True


def test_strong_weighted_total_does_not_override_external_evidence_floor():
    result = score_overperformance_verification({
        'self_report_quality': 100,
        'internal_consistency': 100,
        'behavioral_completion': 100,
        'external_evidence': MIN_EXTERNAL_EVIDENCE_SCORE - 1,
        'longitudinal_reliability': 100,
    })

    assert result.weighted_score >= VERIFIED_OVERPERFORMANCE_MIN_SCORE
    assert result.is_verified is False


def test_self_reported_excellence_with_missing_verification_is_rerouted_and_gated():
    decision = PathDecisionEngine().evaluate_routing(
        founder_profile={
            'overall_readiness_level': 0,
            'legal_employment_level': 0,
            'financial_level': 0,
            'personal_stability_level': 0,
            'idea_clarity_level': 0,
            'market_validity_level': 0,
            'business_model_level': 0,
            'time_capacity_level': 0,
            'active_blockers': [],
        },
        responses={},
        current_phase=2,
    )

    assert decision.category == ROUTE_REAL_WORLD_TASK
    assert decision.priority_level == 10
    assert decision.overperformance_signal == OVERPERFORMANCE_POLISHED
    assert decision.next_action.type == 'VERIFY_OVERPERFORMANCE'
    assert len(decision.verification_tasks) == 5
    assert all('_' not in task for task in decision.verification_tasks)
    assert all('signal' not in task.lower() for task in decision.verification_tasks)
    assert any('customer feedback' in task for task in decision.verification_tasks)
    assert 'investor_outreach' in {blocker['action'] for blocker in decision.blocked_actions}
    assert 'low_cost_customer_validation' in decision.allowed_actions


def test_verified_overperformance_preserves_normal_phase_and_stability_gates():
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
    }
    components = {
        'self_report_quality': 100,
        'internal_consistency': 100,
        'behavioral_completion': 100,
        'external_evidence': 100,
        'longitudinal_reliability': 100,
    }

    verified = PathDecisionEngine().evaluate_routing(
        founder_profile=profile,
        responses={},
        current_phase=2,
        session_data={'overperformance_components': components},
    )
    financially_blocked = PathDecisionEngine().evaluate_routing(
        founder_profile={**profile, 'financial_level': 4},
        responses={},
        current_phase=2,
        session_data={'overperformance_components': components},
    )

    assert verified.overperformance_signal == OVERPERFORMANCE_GENUINE
    assert verified.priority_level == 11
    assert financially_blocked.priority_level == PRIORITY_STABILITY
    assert financially_blocked.overperformance_signal is None
