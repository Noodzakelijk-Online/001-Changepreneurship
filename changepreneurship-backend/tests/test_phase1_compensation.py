from src.routes.phase1 import _phase1_submission_validation_error
from src.services.phase1_rule_engine import (
    LEVEL_SOFT_BLOCK,
    Phase1RuleEngine,
)


def _phase1_payload(**overrides):
    payload = {
        'idea_description': 'A specific problem for independent retailers',
        'motivation_raw': 'I want to solve a recurring problem',
        'target_user_description': 'Independent retail operators',
        'primary_fear': 'Running out of time before validating demand',
        'weekly_available_hours': 10,
        'financial_runway_months': 8,
        'income_stable': True,
        'has_spoken_to_users': 'yes_multiple',
        'has_non_compete': False,
        'employer_ip_risk': False,
        'immigration_restriction': False,
        'illegal_venture': False,
        'motivation_type': 'MISSION',
        'target_user_specific': True,
        'problem_defined': True,
        'paying_customers_exist': False,
        'stress_level': 2,
        'burnout_signals': [],
        'life_chaos_signals': [],
        'energy_level': 4,
    }
    payload.update(overrides)
    return payload


def _skill_signals(**overrides):
    signals = {
        'domain_skill_level': 1,
        'relevant_experience_years': 0,
        'execution_history': True,
        'has_relevant_mentor': True,
        'has_technical_cofounder': True,
        'using_nocode_tools': True,
    }
    signals.update(overrides)
    return signals


def test_phase1_compensation_exposes_five_supported_skill_and_learning_rules():
    result = Phase1RuleEngine().evaluate_all(_phase1_payload(**_skill_signals()))

    rules = {rule['rule_id']: rule for rule in result.compensation_rules}
    assert {
        'low_skill_relevant_mentor',
        'low_skill_technical_partner',
        'low_skill_manual_or_nocode_route',
        'low_skill_prior_execution',
        'limited_experience_structured_discovery',
    } <= rules.keys()
    assert all(rule['evidence_required'] for rule in rules.values())
    assert all(rule['status'] == 'REQUIRES_EVIDENCE' for rule in rules.values())
    assert all(rule['level_reduced_by'] == 0 for rule in rules.values())
    assert result.skills_experience.level == LEVEL_SOFT_BLOCK
    assert any(blocker['type'] == 'SKILLS_SOFT_BLOCK' for blocker in result.active_blockers)
    assert 'complex_technical_build' in result.active_blockers[-1]['what_is_blocked']


def test_phase1_compensation_ignores_unavailable_or_irrelevant_claims():
    result = Phase1RuleEngine().evaluate_all(_phase1_payload(**_skill_signals(
        domain_skill_level=3,
        relevant_experience_years=4,
        execution_history=False,
        has_relevant_mentor=False,
        has_technical_cofounder=False,
        using_nocode_tools=False,
        has_spoken_to_users='yes_briefly',
    )))

    assert result.compensation_rules == []
    assert result.skills_experience.level < LEVEL_SOFT_BLOCK


def test_low_runway_compensation_keeps_personal_risk_and_high_cost_actions_blocked():
    result = Phase1RuleEngine().evaluate_all(_phase1_payload(
        financial_runway_months=2,
        income_stable=True,
        paying_customers_exist=True,
        **_skill_signals(
            domain_skill_level=4,
            relevant_experience_years=4,
            execution_history=False,
            has_relevant_mentor=False,
            has_technical_cofounder=False,
            using_nocode_tools=False,
        ),
    ))

    rules = {rule['rule_id']: rule for rule in result.compensation_rules}
    assert 'low_runway_stable_income' in rules
    assert 'low_runway_paying_customers' in rules
    assert result.financial.level == LEVEL_SOFT_BLOCK
    assert all(rule['level_reduced_by'] == 0 for rule in rules.values())
    assert 'high_cost_spending' in rules['low_runway_paying_customers']['still_blocked']


def test_phase1_support_contract_is_optional_for_old_clients_but_atomic_when_supplied():
    base = _phase1_payload()
    assert _phase1_submission_validation_error(base) is None
    assert _phase1_submission_validation_error({**base, **_skill_signals()}) is None
    assert _phase1_submission_validation_error({**base, 'domain_skill_level': 1}) == (
        'Experience and support fields must be provided together'
    )
    assert 'domain_skill_level must be an integer from 0 to 5' in (
        _phase1_submission_validation_error({
            **base,
            **_skill_signals(domain_skill_level=6),
        })
    )
