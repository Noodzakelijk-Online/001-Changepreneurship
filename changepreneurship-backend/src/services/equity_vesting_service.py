"""
Co-Founder Equity Split & Vesting Service
=========================================
Calculates fair, contribution-weighted equity allocations for co-founding teams
and generates 48-month (4-year) reverse vesting schedules with a standard
12-month cliff, leaver clauses, and acceleration models.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import List, Dict, Any


@dataclass
class CoFounderInput:
    id: str
    name: str
    role_title: str
    hours_per_week: float  # e.g. 40.0 full-time
    cash_invested_eur: float  # Personal capital contributed
    originator_of_idea: bool  # Conceived original concept
    technical_ip_creator: bool  # Wrote early codebase / built prototypes
    domain_experience_years: float  # Industry background
    has_relevant_network: bool  # Introduces initial enterprise pilots/investors
    full_time_commitment: bool  # 100% focused on venture


@dataclass
class CoFounderEquityResult:
    id: str
    name: str
    role_title: str
    calculated_equity_percent: float
    raw_score: float
    vesting_schedule_summary: str
    monthly_vested_percent: float
    cliff_release_percent: float


@dataclass
class VestingMilestone:
    month: int
    vested_percent_cumulative: float
    milestone_label: str


class EquityVestingService:
    """Deterministic equity weighting and vesting schedule generator."""

    # Standard contribution weights (Slicing Pie inspired)
    WEIGHT_FULL_TIME = 30.0
    WEIGHT_TECHNICAL_IP = 25.0
    WEIGHT_COMMERCIAL_NETWORK = 15.0
    WEIGHT_CASH_CONTRIBUTION_PER_10K = 10.0  # Cap at 25 points
    WEIGHT_IDEA_ORIGINATOR = 10.0
    WEIGHT_DOMAIN_EXPERIENCE = 10.0

    @classmethod
    def calculate_split(cls, founders: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not founders:
            return {
                'founders': [],
                'total_equity_percent': 100.0,
                'standard_vesting_terms': cls.get_standard_vesting_terms(),
            }

        parsed_founders: List[CoFounderInput] = []
        for idx, f in enumerate(founders):
            parsed_founders.append(
                CoFounderInput(
                    id=str(f.get('id') or f"founder_{idx+1}"),
                    name=str(f.get('name') or f"Founder {idx+1}"),
                    role_title=str(f.get('role_title') or "Co-Founder"),
                    hours_per_week=float(f.get('hours_per_week') or 40.0),
                    cash_invested_eur=float(f.get('cash_invested_eur') or 0.0),
                    originator_of_idea=bool(f.get('originator_of_idea', False)),
                    technical_ip_creator=bool(f.get('technical_ip_creator', False)),
                    domain_experience_years=float(f.get('domain_experience_years') or 0.0),
                    has_relevant_network=bool(f.get('has_relevant_network', False)),
                    full_time_commitment=bool(f.get('full_time_commitment', True)),
                )
            )

        # Compute raw weighted score per founder
        scores: Dict[str, float] = {}
        for f in parsed_founders:
            score = 0.0
            # Time commitment
            commitment_ratio = min(max(f.hours_per_week / 40.0, 0.0), 1.5)
            score += cls.WEIGHT_FULL_TIME * commitment_ratio
            if f.full_time_commitment:
                score += 5.0

            # Technical IP
            if f.technical_ip_creator:
                score += cls.WEIGHT_TECHNICAL_IP

            # Idea Originator
            if f.originator_of_idea:
                score += cls.WEIGHT_IDEA_ORIGINATOR

            # Network & Traction
            if f.has_relevant_network:
                score += cls.WEIGHT_COMMERCIAL_NETWORK

            # Domain experience
            exp_points = min(f.domain_experience_years * 2.0, cls.WEIGHT_DOMAIN_EXPERIENCE)
            score += exp_points

            # Cash contribution
            cash_points = min((f.cash_invested_eur / 10000.0) * cls.WEIGHT_CASH_CONTRIBUTION_PER_10K, 25.0)
            score += cash_points

            scores[f.id] = max(score, 1.0)

        total_score = sum(scores.values())

        results: List[CoFounderEquityResult] = []
        for f in parsed_founders:
            pct = round((scores[f.id] / total_score) * 100.0, 2)
            cliff_pct = round(pct * 0.25, 2)  # 25% at 1 year
            monthly_pct = round((pct * 0.75) / 36.0, 3)  # remaining 75% over 36 months

            results.append(
                CoFounderEquityResult(
                    id=f.id,
                    name=f.name,
                    role_title=f.role_title,
                    calculated_equity_percent=pct,
                    raw_score=round(scores[f.id], 1),
                    vesting_schedule_summary=f"4-year vesting with 1-year cliff: {cliff_pct}% at month 12, then {monthly_pct}%/month",
                    monthly_vested_percent=monthly_pct,
                    cliff_release_percent=cliff_pct,
                )
            )

        # Normalize minor rounding variance to exactly 100.00%
        diff = 100.0 - sum(r.calculated_equity_percent for r in results)
        if results and abs(diff) > 0.001:
            results[0].calculated_equity_percent = round(results[0].calculated_equity_percent + diff, 2)

        return {
            'founders': [asdict(r) for r in results],
            'total_equity_percent': 100.0,
            'standard_vesting_terms': cls.get_standard_vesting_terms(),
            'vesting_milestones_sample': [asdict(m) for m in cls.generate_vesting_milestones()],
            'accord_recommendations': [
                "Implement a 4-year reverse vesting schedule with a 1-year cliff for all co-founders.",
                "Define 'Good Leaver' (illness, agreed exit: retains vested shares) vs 'Bad Leaver' (breach, voluntary walk-out: repurchased at nominal €0.01 value).",
                "Include a 10%-15% Employee Stock Option Pool (ESOP) unallocated before angel/seed fundraising.",
                "Include double-trigger acceleration: full vesting only if the venture is acquired AND founder is dismissed without cause.",
            ],
        }

    @staticmethod
    def get_standard_vesting_terms() -> Dict[str, Any]:
        return {
            'total_vesting_months': 48,
            'cliff_months': 12,
            'cliff_release_fraction': 0.25,
            'post_cliff_monthly_vesting_months': 36,
            'good_leaver_policy': 'Retains vested percentage; unvested shares repurchased by company at nominal par value (€0.01).',
            'bad_leaver_policy': 'All shares (vested and unvested) forfeit or repurchased at nominal par value for material cause or breach.',
            'acceleration': 'Double-trigger acceleration upon change of control + termination without cause within 12 months.',
        }

    @staticmethod
    def generate_vesting_milestones() -> List[VestingMilestone]:
        return [
            VestingMilestone(month=0, vested_percent_cumulative=0.0, milestone_label="Day 1 / Inception: 0% vested (Vesting starts)"),
            VestingMilestone(month=6, vested_percent_cumulative=0.0, milestone_label="Month 6: Pre-cliff period (0% vested)"),
            VestingMilestone(month=12, vested_percent_cumulative=25.0, milestone_label="Month 12: 1-Year Cliff met (25.0% vests instantly)"),
            VestingMilestone(month=24, vested_percent_cumulative=50.0, milestone_label="Month 24: Year 2 milestone (50.0% vested)"),
            VestingMilestone(month=36, vested_percent_cumulative=75.0, milestone_label="Month 36: Year 3 milestone (75.0% vested)"),
            VestingMilestone(month=48, vested_percent_cumulative=100.0, milestone_label="Month 48: Fully vested (100.0% ownership secured)"),
        ]
