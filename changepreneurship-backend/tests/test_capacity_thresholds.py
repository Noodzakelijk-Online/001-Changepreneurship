from src.services.capacity_thresholds import (
    EARLY_STAGE_MAX_HOURS,
    HARD_BLOCK_HOURS,
    LIMITED_CAPACITY_MAX_HOURS,
    MICRO_SPRINT_MAX_HOURS,
    OVERLOAD_HOURS,
    SUSTAINABLE_HOURS,
)
from src.services.path_decision_engine import PathDecisionEngine, ROUTE_OPERATIONS_CLEANUP
from src.services.phase1_rule_engine import (
    LEVEL_HARD_BLOCK,
    LEVEL_HEALTHY,
    LEVEL_OK,
    LEVEL_SOFT_BLOCK,
    LEVEL_WARNING,
    Phase1RuleEngine,
)


def test_capacity_thresholds_are_centralized():
    assert (
        HARD_BLOCK_HOURS,
        MICRO_SPRINT_MAX_HOURS,
        LIMITED_CAPACITY_MAX_HOURS,
        EARLY_STAGE_MAX_HOURS,
        OVERLOAD_HOURS,
        SUSTAINABLE_HOURS,
    ) == (2, 6, 10, 20, 60, 50)


def test_phase_one_capacity_bands_use_shared_thresholds():
    engine = Phase1RuleEngine()

    assert engine.evaluate_time_capacity(HARD_BLOCK_HOURS - 1).level == LEVEL_HARD_BLOCK
    assert engine.evaluate_time_capacity(HARD_BLOCK_HOURS).level == LEVEL_SOFT_BLOCK
    assert engine.evaluate_time_capacity(MICRO_SPRINT_MAX_HOURS).level == LEVEL_WARNING
    assert engine.evaluate_time_capacity(LIMITED_CAPACITY_MAX_HOURS).level == LEVEL_OK
    assert engine.evaluate_time_capacity(EARLY_STAGE_MAX_HOURS).level == LEVEL_HEALTHY


def test_phase_one_and_path_routing_share_operational_overload_contract():
    phase_one = Phase1RuleEngine()
    path_engine = PathDecisionEngine()

    without_customers = phase_one.evaluate_time_capacity(80, paying_customers_exist=False)
    assert without_customers.level == LEVEL_SOFT_BLOCK
    assert without_customers.burnout_risk is True
    route_without_customers = path_engine.evaluate_routing(
        {}, {'weekly_available_hours': 80}, current_phase=1
    )
    assert route_without_customers.category != ROUTE_OPERATIONS_CLEANUP

    with_customers = phase_one.evaluate_time_capacity(
        OVERLOAD_HOURS, paying_customers_exist=True
    )
    assert with_customers.level == LEVEL_HARD_BLOCK
    route_with_customers = path_engine.evaluate_routing(
        {},
        {'weekly_available_hours': OVERLOAD_HOURS, 'has_paying_customers': True},
        current_phase=1,
    )
    assert route_with_customers.category == ROUTE_OPERATIONS_CLEANUP
