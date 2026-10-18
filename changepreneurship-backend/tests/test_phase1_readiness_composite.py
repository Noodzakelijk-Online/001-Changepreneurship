from src.services.phase1_rule_engine import (
    DimensionResult,
    LEVEL_HARD_BLOCK,
    LEVEL_HARD_STOP,
    LEVEL_WARNING,
    Phase1RuleEngine,
    ROUTE_CONTINUE,
    ROUTE_HARD_STOP,
    ROUTE_STABILIZE,
)
from src.services.macro_dimension_scoring import composite_inputs


def test_unassessed_dimensions_do_not_override_an_assessed_warning():
    level, route = Phase1RuleEngine().compute_overall_readiness({
        'financial': DimensionResult(score=55, level=LEVEL_WARNING),
        'strategic_positioning': None,
        'feasibility': None,
        'operational_readiness': None,
        'momentum_accountability': None,
        'communication': None,
        'technology': None,
        'impact_values': None,
        'misuse_risk': None,
    })

    assert level == LEVEL_WARNING
    assert route == ROUTE_CONTINUE


def test_newly_assessed_dimensions_participate_in_worst_case_composite():
    level, route = Phase1RuleEngine().compute_overall_readiness({
        'financial': DimensionResult(score=95, level=0),
        'strategic_positioning': DimensionResult(score=35, level=LEVEL_HARD_BLOCK),
        'feasibility': None,
    })

    assert level == LEVEL_HARD_BLOCK
    assert route == ROUTE_STABILIZE


def test_hard_stop_in_any_dimension_still_propagates():
    level, route = Phase1RuleEngine().compute_overall_readiness({
        'financial': DimensionResult(score=100, level=0),
        'misuse_risk': DimensionResult(score=0, level=LEVEL_HARD_STOP),
    })

    assert level == LEVEL_HARD_STOP
    assert route == ROUTE_HARD_STOP


def test_empty_or_unassessed_input_defaults_to_healthy_continue():
    engine = Phase1RuleEngine()

    assert engine.compute_overall_readiness({}) == (0, ROUTE_CONTINUE)
    assert engine.compute_overall_readiness({'feasibility': None}) == (0, ROUTE_CONTINUE)


def test_source_backed_macro_dimension_contributes_warning_without_becoming_blocker():
    mapped = composite_inputs({
        'operational_readiness': {
            'status': 'ASSESSED',
            'score': 20,
            'level': LEVEL_HARD_STOP,
        },
    })

    level, route = Phase1RuleEngine().compute_overall_readiness({
        'financial': DimensionResult(score=95, level=0),
        **mapped,
    })

    assert level == LEVEL_WARNING
    assert route == ROUTE_CONTINUE
