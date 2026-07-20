"""Deterministic growth-strategy assessment derived from real operating choices."""
from __future__ import annotations


MAJOR_CITY_MARKETS = {'amsterdam', 'rotterdam', 'utrecht', 'the hague', 'brussels', 'berlin', 'london'}


class GrowthStrategyEngine:
    """Evaluate pricing, location, capital and experiment readiness without inventing facts."""

    @staticmethod
    def evaluate(data: dict) -> dict:
        price = float(data.get('monthly_price') or 0)
        competitor_price = float(data.get('competitor_monthly_price') or 0)
        expected_revenue = float(data.get('expected_monthly_revenue_per_customer') or 0)
        route = (data.get('growth_route') or 'organic').lower()
        city = (data.get('target_city') or '').strip()
        city_is_major = city.lower() in MAJOR_CITY_MARKETS
        signals, actions, blockers = [], [], []

        if competitor_price and price > competitor_price * 1.25:
            signals.append('price_pressure')
            actions.append('Test a lower-friction entry offer and state the paid upgrade value explicitly.')
        if expected_revenue and price and expected_revenue < price:
            blockers.append('Expected customer revenue cannot be lower than the required base price.')
        if data.get('included_uses_per_period') is not None and not data.get('upgrade_trigger'):
            actions.append('Define the behavioural upgrade trigger before testing the access model.')

        if city and not city_is_major:
            signals.append('location_density_uncertain')
            actions.append('Validate demand density and unit economics locally before committing to a location-led expansion.')
        if route == 'acquisition':
            if not data.get('acquisition_cash_flow_verified'):
                blockers.append('Acquisition growth requires verified cash flow and financing capacity.')
            if not data.get('target_asset_or_location_validated'):
                blockers.append('Acquisition growth requires a validated target asset or location.')
        if not data.get('experiment_hypothesis'):
            actions.append('Run a small build-measure-learn experiment before scaling the selected model.')

        status = 'blocked' if blockers else ('iterate' if actions else 'ready_to_test')
        return {
            'status': status,
            'signals': signals,
            'blockers': blockers,
            'next_actions': actions,
            'strategy': {
                'growth_route': route,
                'target_city': city or None,
                'city_density_assessment': 'major_city_candidate' if city_is_major else ('needs_evidence' if city else 'unknown'),
                'pricing_model': 'usage_or_frequency_gated' if data.get('included_uses_per_period') is not None else 'not_specified',
            },
        }
