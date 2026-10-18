"""Shared founder-capacity thresholds used by readiness and routing rules."""

HARD_BLOCK_HOURS = 2
MICRO_SPRINT_MAX_HOURS = 6
LIMITED_CAPACITY_MAX_HOURS = 10
EARLY_STAGE_MAX_HOURS = 20
OVERLOAD_HOURS = 60
SUSTAINABLE_HOURS = 50


def is_operational_overload(weekly_hours: float, paying_customers_exist: bool) -> bool:
    """Only route operational overload when high workload affects live customers."""
    return weekly_hours >= OVERLOAD_HOURS and bool(paying_customers_exist)
