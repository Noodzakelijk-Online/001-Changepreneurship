"""
Runway & Unit Economics Simulation Service
==========================================
Simulates startup cash runway, net monthly burn rate, Customer Acquisition Cost (CAC),
Lifetime Value (LTV), LTV:CAC health ratios, and multi-month cash projections.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional


@dataclass
class MonthCashProjection:
    month_index: int
    starting_cash_eur: float
    projected_revenue_eur: float
    projected_fixed_cost_eur: float
    projected_variable_cost_eur: float
    net_cash_flow_eur: float
    ending_cash_eur: float


class RunwayUnitEconomicsService:
    """Calculates operational runway and unit economics for startup founders."""

    @classmethod
    def simulate(cls, payload: Dict[str, Any]) -> Dict[str, Any]:
        cash_reserve = max(float(payload.get('current_cash_reserve_eur') or 0.0), 0.0)
        fixed_costs = max(float(payload.get('monthly_fixed_costs_eur') or 0.0), 0.0)
        variable_costs = max(float(payload.get('monthly_variable_costs_eur') or 0.0), 0.0)
        current_mrr = max(float(payload.get('monthly_revenue_eur') or 0.0), 0.0)
        mrr_growth_rate = float(payload.get('monthly_mrr_growth_percent') or 5.0) / 100.0

        cac = max(float(payload.get('cac_acquisition_cost_eur') or 150.0), 1.0)
        arpu = max(float(payload.get('arpu_monthly_revenue_per_customer_eur') or 49.0), 1.0)
        gross_margin_pct = max(min(float(payload.get('gross_margin_percent') or 80.0) / 100.0, 1.0), 0.1)
        monthly_churn_pct = max(min(float(payload.get('monthly_churn_rate_percent') or 4.0) / 100.0, 1.0), 0.005)

        total_costs = fixed_costs + variable_costs
        net_burn = total_costs - current_mrr

        # Runway calculation
        if net_burn <= 0:
            runway_months = 999.0  # Cash-flow positive / profitable
            runway_status = 'PROFITABLE'
        elif cash_reserve <= 0:
            runway_months = 0.0
            runway_status = 'CRITICAL'
        else:
            runway_months = round(cash_reserve / net_burn, 1)
            if runway_months >= 18.0:
                runway_status = 'EXCELLENT'
            elif runway_months >= 12.0:
                runway_status = 'COMFORTABLE'
            elif runway_months >= 6.0:
                runway_status = 'CAUTION'
            else:
                runway_status = 'CRITICAL'

        # Unit economics
        # LTV = (ARPU * Gross Margin) / Churn
        ltv = round((arpu * gross_margin_pct) / monthly_churn_pct, 2)
        ltv_cac_ratio = round(ltv / cac, 2)
        cac_payback_months = round(cac / (arpu * gross_margin_pct), 1)

        if ltv_cac_ratio >= 5.0:
            unit_economics_status = 'EXCELLENT'
        elif ltv_cac_ratio >= 3.0:
            unit_economics_status = 'HEALTHY'
        elif ltv_cac_ratio >= 1.5:
            unit_economics_status = 'MEDIOCRE'
        else:
            unit_economics_status = 'UNSUSTAINABLE'

        # 24-month Cash Flow Projection Table
        projections: List[MonthCashProjection] = []
        running_cash = cash_reserve
        running_mrr = current_mrr
        break_even_month: Optional[int] = None

        for m in range(1, 25):
            m_fixed = fixed_costs
            m_var = variable_costs * (1.0 + (m - 1) * 0.02)  # slight variable cost scale
            m_revenue = running_mrr
            net_flow = m_revenue - (m_fixed + m_var)

            if net_flow >= 0 and break_even_month is None:
                break_even_month = m

            end_cash = running_cash + net_flow
            projections.append(
                MonthCashProjection(
                    month_index=m,
                    starting_cash_eur=round(running_cash, 2),
                    projected_revenue_eur=round(m_revenue, 2),
                    projected_fixed_cost_eur=round(m_fixed, 2),
                    projected_variable_cost_eur=round(m_var, 2),
                    net_cash_flow_eur=round(net_flow, 2),
                    ending_cash_eur=round(end_cash, 2),
                )
            )
            running_cash = max(end_cash, 0.0)
            running_mrr = running_mrr * (1.0 + mrr_growth_rate)

        # Sensitivity Matrix: 3 actionable scenarios
        sensitivity = [
            {
                'scenario': 'Baseline (Current Operations)',
                'ltv_cac_ratio': ltv_cac_ratio,
                'runway_months': runway_months,
                'cac_payback_months': cac_payback_months,
            },
            {
                'scenario': '+20% Higher CAC (Ad Inflation)',
                'ltv_cac_ratio': round(ltv / (cac * 1.2), 2),
                'runway_months': max(round(cash_reserve / (net_burn * 1.08), 1), 0.0) if net_burn > 0 else 999.0,
                'cac_payback_months': round((cac * 1.2) / (arpu * gross_margin_pct), 1),
            },
            {
                'scenario': 'Churn Reduced by 1.5% (Higher Retention)',
                'ltv_cac_ratio': round(((arpu * gross_margin_pct) / max(monthly_churn_pct - 0.015, 0.005)) / cac, 2),
                'runway_months': round(runway_months * 1.15, 1) if runway_months < 900 else 999.0,
                'cac_payback_months': cac_payback_months,
            },
        ]

        # Actionable recommendations
        recommendations = []
        if runway_months < 6.0 and runway_status != 'PROFITABLE':
            recommendations.append("URGENT: Runway is under 6 months. Freeze non-essential fixed tooling and secure customer prepayments.")
        elif runway_months < 12.0 and runway_status != 'PROFITABLE':
            recommendations.append("Runway is between 6 and 12 months. Begin investor bridge or grant applications now to avoid fundraising pressure.")
        else:
            recommendations.append("Runway is comfortable (>12 months). Focus on validating customer acquisition channels and conversion rates.")

        if ltv_cac_ratio < 3.0:
            recommendations.append(f"LTV:CAC ratio ({ltv_cac_ratio}:1) is below the healthy 3:1 venture benchmark. Increase ARPU with premium tiers or reduce CAC via organic channels.")
        else:
            recommendations.append(f"LTV:CAC ratio ({ltv_cac_ratio}:1) is healthy. Unit economics demonstrate strong margin for scalable marketing spend.")

        if cac_payback_months > 12.0:
            recommendations.append(f"CAC payback period ({cac_payback_months} months) exceeds 12 months. Introduce upfront annual billing incentives (e.g. 2 months free) to recover acquisition cash faster.")

        return {
            'metrics': {
                'cash_reserve_eur': cash_reserve,
                'monthly_fixed_costs_eur': fixed_costs,
                'monthly_variable_costs_eur': variable_costs,
                'total_monthly_costs_eur': total_costs,
                'monthly_revenue_eur': current_mrr,
                'net_monthly_burn_eur': round(net_burn, 2),
                'runway_months': runway_months,
                'runway_status': runway_status,
                'ltv_eur': ltv,
                'cac_eur': cac,
                'ltv_cac_ratio': ltv_cac_ratio,
                'ltv_cac_status': unit_economics_status,
                'cac_payback_months': cac_payback_months,
                'break_even_month_projected': break_even_month,
            },
            'projections_24_months': [asdict(p) for p in projections],
            'sensitivity_analysis': sensitivity,
            'recommendations': recommendations,
        }
