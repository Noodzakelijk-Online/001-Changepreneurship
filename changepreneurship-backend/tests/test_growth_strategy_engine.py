from src.services.growth_strategy_engine import GrowthStrategyEngine


def test_acquisition_without_cash_flow_is_blocked():
    result = GrowthStrategyEngine.evaluate({'growth_route': 'acquisition', 'target_city': 'Amsterdam'})
    assert result['status'] == 'blocked'
    assert any('cash flow' in blocker for blocker in result['blockers'])


def test_price_pressure_produces_a_testable_upgrade_action():
    result = GrowthStrategyEngine.evaluate({
        'monthly_price': 30,
        'competitor_monthly_price': 16,
        'included_uses_per_period': 3,
        'upgrade_trigger': 'fourth_visit',
        'experiment_hypothesis': 'Low-friction access converts frequent users.',
    })
    assert result['status'] == 'iterate'
    assert 'price_pressure' in result['signals']
