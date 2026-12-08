"""
Phase 1 Rule Engine ΓÇö Layer 1 (Fixed Rules, No AI)
===================================================
Evaluates founder readiness across 6 Maslow-level dimensions and
7 venture-level dimensions. Produces a typed FounderReadinessResult
that the API then saves as a FounderReadinessProfile.

CRITICAL INVARIANTS (CEO Section 4.2, 4.4, 7.1):
  - Hard blockers (Level 4-5) CANNOT be compensated by high scores elsewhere.
  - Composite = MAX of all levels, never average.
  - Level 5 (Hard Stop) propagates immediately regardless of other dims.
  - AI never overrides this layer's output.
"""
from dataclasses import dataclass, field
import re
from typing import List, Optional
from src.services.capacity_thresholds import (
    EARLY_STAGE_MAX_HOURS,
    HARD_BLOCK_HOURS,
    LIMITED_CAPACITY_MAX_HOURS,
    MICRO_SPRINT_MAX_HOURS,
    OVERLOAD_HOURS,
    SUSTAINABLE_HOURS,
)

# ---------------------------------------------------------------------------
# Level constants
# ---------------------------------------------------------------------------
LEVEL_HEALTHY = 0
LEVEL_OK = 1
LEVEL_WARNING = 2
LEVEL_SOFT_BLOCK = 3
LEVEL_HARD_BLOCK = 4
LEVEL_HARD_STOP = 5

DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS = 3.0
HIGH_CAPITAL_INTENSITY_MODES = frozenset({'HIGH', 'HARDWARE', 'REGULATED', 'INVENTORY'})

IDEA_PROVENANCE_V0 = 'V0_RAW_THESIS'
IDEA_PROVENANCE_V1 = 'V1_STRUCTURED_CONCEPT'
IDEA_PROVENANCE_V2 = 'V2_DISCOVERY_CONTACTED'
IDEA_PROVENANCE_V3 = 'V3_CUSTOMER_EVIDENCED'

IDEA_PROVENANCE_LABELS = {
    IDEA_PROVENANCE_V0: 'Raw thesis (V0)',
    IDEA_PROVENANCE_V1: 'Structured concept (V1)',
    IDEA_PROVENANCE_V2: 'Discovery-contacted (V2)',
    IDEA_PROVENANCE_V3: 'Customer-evidenced (V3)',
}

_IDEA_PLACEHOLDER_MARKERS = (
    '[target users]',
    '[problem]',
    '[outcome]',
    '[approach]',
    '[gap]',
    'target user not yet defined',
)

_BROAD_TARGET_REGEX = re.compile(
    r'\b(?:'
    r'everyone(?:\s+who)?|anybody|everybody|anyone(?:\s+with|\s+who\s+wants)?|'
    r'all\s+people|every\s+person|all\s+users|all\s+businesses|any\s+business|'
    r'any\s+person|whole\s+world|universal|general\s+public|all\s+consumers|'
    r'consumers\s+everywhere|people\s+everywhere|businesses\s+and\s+consumers|'
    r'companies\s+and\s+consumers|companies\s+and\s+individuals|'
    r'individuals\s+and\s+businesses|businesses\s+globally|companies\s+worldwide'
    r')\b',
    re.IGNORECASE,
)

_FEATURE_PITCH_REGEX = re.compile(
    r'\b(?:'
    r'dashboards?|app\s+(?:that|with)|platform\s+(?:that|with)|'
    r'tool\s+(?:that|with)|software\s+(?:that|with)|website\s+(?:where|with)|'
    r'system\s+that\s+tracks|ai\s+platform|ai\s+dashboard|ai\s+tool|'
    r'automated\s+workflows|chat\s+and\s+analytics|analytics\s+widgets|features\s+include'
    r')\b',
    re.IGNORECASE,
)

_PROBLEM_OUTCOME_REGEX = re.compile(
    r'\b(?:'
    r'help|helps|helping|solve|solves|solving|reduce|reduces|reducing|'
    r'save|saves|saving|struggle|struggles|struggling|pain|waste|wasting|'
    r'lose|loses|losing|cost|costs|costing|prevent|prevents|fix|fixes|fixing|'
    r'avoid|enable|enables|allow|allows|overcome|eliminate|eliminates|'
    r'problem|problems|issue|issues|bottleneck|friction|manual|hours|'
    r'delayed|missed|error|errors|reconcil\w*|without\s+needing|instead\s+of'
    r')\b',
    re.IGNORECASE,
)


def strip_idea_template_placeholder(value: Optional[str]) -> str:
    """Return empty string when value is blank or contains unedited CVC template brackets."""
    if not isinstance(value, str):
        return ''
    cleaned = value.strip()
    if not cleaned:
        return ''
    lowered = cleaned.lower()
    if any(marker in lowered for marker in _IDEA_PLACEHOLDER_MARKERS):
        return ''
    return cleaned


def detect_broad_target_text(text: Optional[str]) -> bool:
    """Detect unbounded target audience phrasing ('everyone', 'all businesses', etc.)."""
    cleaned = strip_idea_template_placeholder(text)
    if not cleaned:
        return False
    return bool(_BROAD_TARGET_REGEX.search(cleaned))


def detect_feature_only_text(text: Optional[str], value_prop: Optional[str] = None) -> bool:
    """Detect pure feature/solution descriptions lacking problem pain or outcome cues."""
    cleaned_idea = strip_idea_template_placeholder(text)
    cleaned_vp = strip_idea_template_placeholder(value_prop)
    combined = ' '.join(part for part in (cleaned_idea, cleaned_vp) if part).strip()
    if not combined:
        return False
    has_feature = bool(_FEATURE_PITCH_REGEX.search(combined))
    has_outcome = bool(_PROBLEM_OUTCOME_REGEX.search(combined))
    return has_feature and not has_outcome


def reconcile_idea_clarity(
    *,
    problem_defined: Optional[bool] = None,
    target_user_specific: Optional[bool] = None,
    idea_description: Optional[str] = None,
    problem_description: Optional[str] = None,
    target_user_description: Optional[str] = None,
    value_proposition: Optional[str] = None,
    value_prop_clear: Optional[bool] = None,
    idea_is_just_features: Optional[bool] = None,
    user_customer_payer_same: Optional[bool] = None,
    first_use_case: Optional[str] = None,
    first_use_case_defined: Optional[bool] = None,
    falsification_criteria: Optional[str] = None,
    falsification_criteria_defined: Optional[bool] = None,
    has_spoken_to_users: Optional[str] = None,
    direct_evidence_count: int = 0,
    falsifiable_assumption_count: int = 0,
) -> dict:
    """Reconcile client flags and free text into deterministic concept clarity provenance (V0-V3)."""
    clean_idea = strip_idea_template_placeholder(idea_description)
    clean_problem = strip_idea_template_placeholder(problem_description) or clean_idea
    clean_target = strip_idea_template_placeholder(target_user_description)
    clean_vp = strip_idea_template_placeholder(value_proposition)
    clean_use_case = strip_idea_template_placeholder(first_use_case)
    clean_falsification = strip_idea_template_placeholder(falsification_criteria)

    broad_target_detected = detect_broad_target_text(clean_target)
    if target_user_description is not None:
        if broad_target_detected or len(clean_target) < 8:
            resolved_target_specific = False
        elif target_user_specific is False:
            resolved_target_specific = False
        else:
            resolved_target_specific = True
    else:
        resolved_target_specific = bool(target_user_specific) if target_user_specific is not None else False

    feature_only_detected = detect_feature_only_text(clean_problem or clean_idea, clean_vp)
    if idea_is_just_features is True or feature_only_detected:
        resolved_just_features: Optional[bool] = True
    elif idea_is_just_features is False:
        resolved_just_features = False
    else:
        resolved_just_features = None

    if clean_problem or clean_idea:
        if len(clean_problem or clean_idea) < 12 or resolved_just_features is True:
            resolved_problem_defined = False if len(clean_problem or clean_idea) < 12 else bool(
                problem_defined if problem_defined is not None else True
            )
        else:
            resolved_problem_defined = True if problem_defined is None else bool(problem_defined)
    else:
        resolved_problem_defined = bool(problem_defined) if problem_defined is not None else False

    if value_prop_clear is not None:
        resolved_vp_clear: Optional[bool] = bool(value_prop_clear)
    elif clean_vp:
        resolved_vp_clear = not detect_feature_only_text(clean_vp) and len(clean_vp) >= 12
    else:
        resolved_vp_clear = None

    if first_use_case_defined is not None:
        resolved_use_case = bool(first_use_case_defined)
    elif clean_use_case:
        resolved_use_case = len(clean_use_case) >= 10
    else:
        resolved_use_case = False

    if falsification_criteria_defined is not None:
        resolved_falsifiable = bool(falsification_criteria_defined)
    else:
        resolved_falsifiable = len(clean_falsification) >= 10 or falsifiable_assumption_count >= 1

    direct_count = max(0, int(direct_evidence_count or 0))
    spoken = (has_spoken_to_users or '').strip().lower()
    has_real_user_contact = direct_count >= 2 or spoken == 'yes_multiple'
    has_some_contact = has_real_user_contact or direct_count >= 1 or spoken == 'yes_briefly'

    structured_concept = bool(
        resolved_problem_defined
        and resolved_target_specific
        and resolved_just_features is not True
        and resolved_vp_clear is True
        and resolved_falsifiable
        and user_customer_payer_same is not False
    )

    if direct_count >= 2 and resolved_problem_defined and resolved_target_specific and resolved_vp_clear is True:
        provenance = IDEA_PROVENANCE_V3
    elif has_some_contact and resolved_problem_defined and resolved_target_specific:
        provenance = IDEA_PROVENANCE_V2
    elif resolved_problem_defined and resolved_target_specific and (resolved_vp_clear is True or resolved_use_case or resolved_falsifiable):
        provenance = IDEA_PROVENANCE_V1
    else:
        provenance = IDEA_PROVENANCE_V0

    return {
        'problem_defined': resolved_problem_defined,
        'target_user_specific': resolved_target_specific,
        'idea_is_just_features': resolved_just_features,
        'value_prop_clear': resolved_vp_clear,
        'user_customer_payer_same': user_customer_payer_same,
        'first_use_case_defined': resolved_use_case,
        'falsification_criteria_defined': resolved_falsifiable,
        'broad_target_detected': broad_target_detected,
        'feature_only_detected': feature_only_detected,
        'has_spoken_to_users': spoken or None,
        'direct_evidence_count': direct_count,
        'has_real_user_contact': has_real_user_contact,
        'structured_concept_ready': structured_concept,
        'provenance': provenance,
        'provenance_label': IDEA_PROVENANCE_LABELS[provenance],
    }


def reconcile_financial_cashflow(
    runway_months: Optional[float] = None,
    liquid_savings: Optional[float] = None,
    monthly_essential_burn: Optional[float] = None,
    monthly_outside_income: Optional[float] = None,
) -> dict:
    """Reconcile self-reported runway months (V0) with cashflow inputs (V1)."""
    declared = max(0.0, float(runway_months)) if runway_months is not None else None
    savings = max(0.0, float(liquid_savings)) if liquid_savings is not None else None
    burn = max(0.0, float(monthly_essential_burn)) if monthly_essential_burn is not None else None
    outside = (
        max(0.0, float(monthly_outside_income or 0.0))
        if (monthly_outside_income is not None or (savings is not None and burn is not None))
        else None
    )

    if savings is not None and burn is not None and burn > 0.0:
        net_burn = burn - float(outside or 0.0)
        income_covers_burn = net_burn <= 0.0
        cashflow_months = 24.0 if income_covers_burn else round(savings / net_burn, 2)
        mismatch_overclaimed = (
            declared is not None
            and declared > max(cashflow_months * 1.25, cashflow_months + 1.0)
        )
        resolved_months = (
            min(declared, cashflow_months)
            if (declared is not None and mismatch_overclaimed)
            else cashflow_months
        )
        return {
            'provenance': 'V1_CASHFLOW_CALCULATED',
            'resolved_runway_months': round(max(0.0, resolved_months), 2),
            'cashflow_runway_months': cashflow_months,
            'net_monthly_burn': round(max(0.0, net_burn), 2),
            'income_covers_burn': income_covers_burn,
            'mismatch_overclaimed': mismatch_overclaimed,
        }

    return {
        'provenance': 'V0_SELF_REPORTED',
        'resolved_runway_months': round(declared, 2) if declared is not None else 0.0,
        'cashflow_runway_months': None,
        'net_monthly_burn': None,
        'income_covers_burn': False,
        'mismatch_overclaimed': False,
    }

# ---------------------------------------------------------------------------
# Route constants
# ---------------------------------------------------------------------------
ROUTE_CONTINUE = 'CONTINUE'
ROUTE_STABILIZE = 'STABILIZE'
ROUTE_LOW_CAPITAL = 'LOW_CAPITAL'
ROUTE_OPERATIONS_CLEANUP = 'OPERATIONS_CLEANUP'
ROUTE_IMPACT_SOCIAL = 'IMPACT_SOCIAL'
ROUTE_DEEP_TECH = 'DEEP_TECH'
ROUTE_DEBT_CONSCIOUS = 'DEBT_CONSCIOUS'
ROUTE_CORPORATE_TRANSITION = 'CORPORATE_TRANSITION'
ROUTE_ACCELERATE = 'ACCELERATE'
ROUTE_HARD_STOP = 'HARD_STOP'

# Actions used in blocker descriptions
_PAID_ACTIONS = [
    'paid_development',
    'outsourcing',
    'paid_tools_and_subscriptions',
    'hiring',
    'external_service_spend',
    'marketing_spend',
]
_FREE_ACTIONS = [
    'idea_clarification',
    'free_competitor_research',
    'customer_discovery_conversations',
    'free_outreach_drafting',
    'planning_and_roadmapping',
    'mentor_search_free',
]


@dataclass
class DimensionResult:
    score: int          # 0-100 (higher = better)
    level: int          # 0-5
    blockers: List[dict] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class Phase1Result:
    # Individual dimensions
    financial: DimensionResult
    time_capacity: DimensionResult
    personal_stability: DimensionResult
    motivation_quality: DimensionResult
    skills_experience: Optional[DimensionResult]
    idea_clarity: DimensionResult
    founder_idea_fit: Optional[DimensionResult]
    legal_employment: DimensionResult
    health_energy: DimensionResult

    # Later-phase dimensions are explicitly unassessed in Phase 1.
    founder_market_fit: Optional[DimensionResult]
    market_validity: Optional[DimensionResult]
    business_model: Optional[DimensionResult]
    network_mentorship: Optional[DimensionResult]

    # Composite result
    overall_level: int
    recommended_route: str
    active_blockers: List[dict]
    allowed_actions: List[str]
    blocked_actions: List[dict]
    compensation_rules: List[dict]
    # Source-labelled internal macro signals; not serialized to the founder.
    macro_dimension_assessments: dict = field(default_factory=dict)

    # Signals
    burnout_signal: bool = False
    overload_signal: bool = False
    detected_scenario: Optional[str] = None
    founder_type: Optional[str] = None


class Phase1RuleEngine:
    """
    Layer 1 Rule Engine for Phase 1 (Self-Discovery).

    Usage:
        engine = Phase1RuleEngine()
        result = engine.evaluate_all(responses_dict)
    """

    # ------------------------------------------------------------------
    # DIMENSION 1: Financial Readiness
    # ------------------------------------------------------------------
    def evaluate_financial_readiness(
        self,
        runway_months: Optional[float],
        income_stable: bool,
        debt_pressure_level: Optional[int] = None,   # 0-5 when measured
        has_dependants: Optional[bool] = None,
        high_debt: Optional[bool] = None,
        encumbered_runway_share: float = 0.0,
        benefit_cliff_risk: bool = False,
        healthcare_continuity_risk: bool = False,
        reemployment_months: Optional[float] = None,
        liquid_savings: Optional[float] = None,
        monthly_essential_burn: Optional[float] = None,
        monthly_outside_income: Optional[float] = None,
        venture_experiment_budget: Optional[float] = None,
        venture_capital_intensity: Optional[str] = None,
    ) -> DimensionResult:
        """
        Thresholds (CEO Section 4.2 / MASLOW_SCORING_DESIGN.md):
          Level 5: high_debt + no_income + has_dependants
          Level 4: runway < 1 month  OR  (high_debt AND no_income)
          Level 3: runway 1-2 months (or benefit-cliff / unstable-healthcare / parachute / experiment-budget / capital-intensity guard)
          Level 2: runway 3-5 months (or re-employment horizon exceeds runway)
          Level 1: runway 6-11 months  OR  income_stable + 6+ months
          Level 0: runway >= 12 AND income_stable
        """
        cashflow = reconcile_financial_cashflow(
            runway_months=runway_months,
            liquid_savings=liquid_savings,
            monthly_essential_burn=monthly_essential_burn,
            monthly_outside_income=monthly_outside_income,
        )
        resolved_runway = float(cashflow['resolved_runway_months'])
        haircut = max(0.0, min(0.95, float(encumbered_runway_share or 0.0)))
        effective_runway = max(0.0, resolved_runway * (1.0 - haircut))
        resolved_high_debt = high_debt
        if resolved_high_debt is None and debt_pressure_level is not None and int(debt_pressure_level) >= 4:
            resolved_high_debt = True
        base = self._evaluate_financial_core(
            effective_runway,
            income_stable=income_stable,
            debt_pressure_level=debt_pressure_level,
            has_dependants=has_dependants,
            high_debt=resolved_high_debt,
        )
        if base.level >= LEVEL_HARD_STOP:
            return base

        blockers = list(base.blockers)
        warnings = list(base.warnings)
        level = base.level
        score = base.score

        if haircut >= 0.25 and effective_runway < resolved_runway:
            warnings.append(
                f'Illiquid or penalized reserves discounted: effective unencumbered runway is {effective_runway:.1f} months.'
            )

        if benefit_cliff_risk:
            level = max(level, LEVEL_SOFT_BLOCK)
            score = min(score, 40)
            blockers.append({
                'type': 'BENEFIT_CLIFF_SOFT_BLOCK',
                'dimension': 'financial_readiness',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': 'Incorporating or billing revenue may trigger an unintended statutory benefit cliff.',
                'what_is_blocked': ['incorporate', 'public_launch', 'quit_job'],
                'what_is_allowed': _FREE_ACTIONS,
                'unlock_condition':
                    'Confirm permitted startup rules with a benefits advisor before forming an entity or invoicing.',
            })

        if healthcare_continuity_risk:
            hc_sev = LEVEL_SOFT_BLOCK if not income_stable else LEVEL_WARNING
            level = max(level, hc_sev)
            score = min(score, 45 if hc_sev >= LEVEL_SOFT_BLOCK else 60)
            if hc_sev >= LEVEL_SOFT_BLOCK:
                blockers.append({
                    'type': 'HEALTHCARE_CONTINUITY_WATCH',
                    'dimension': 'financial_readiness',
                    'severity': LEVEL_SOFT_BLOCK,
                    'reason': 'Gap in healthcare or liability coverage detected without stable employment income.',
                    'what_is_blocked': ['quit_job'],
                    'what_is_allowed': _FREE_ACTIONS,
                    'unlock_condition': 'Confirm continuous health and liability coverage before leaving employment.',
                })
            else:
                warnings.append(
                    'Verify healthcare and disability coverage continuity before transitioning out of current employment.'
                )

        if cashflow['mismatch_overclaimed']:
            warnings.append(
                f"Declared runway ({float(runway_months):.1f}m) exceeds cashflow-implied runway ({cashflow['cashflow_runway_months']:.1f}m); using conservative cashflow runway."
            )

        parachute_months = (
            max(0.0, float(reemployment_months))
            if reemployment_months is not None
            else (
                DEFAULT_REEMPLOYMENT_PARACHUTE_MONTHS
                if liquid_savings is not None and monthly_essential_burn is not None
                else None
            )
        )
        if parachute_months is not None and not income_stable:
            safe_window = max(0.0, effective_runway - parachute_months)
            if parachute_months > effective_runway:
                level = max(level, LEVEL_WARNING)
                score = min(score, 55)
                warnings.append(
                    f'Estimated time to re-employ ({parachute_months:.0f}m) exceeds unencumbered runway ({effective_runway:.1f}m).'
                )
            if safe_window < 1.0:
                level = max(level, LEVEL_SOFT_BLOCK)
                score = min(score, 35)
                blockers.append({
                    'type': 'REEMPLOYMENT_PARACHUTE_SOFT_BLOCK',
                    'dimension': 'financial_readiness',
                    'severity': LEVEL_SOFT_BLOCK,
                    'reason': (
                        f'Safe experiment window ({safe_window:.1f}m) after reserving '
                        f'{parachute_months:.0f}m re-employment parachute is below 1 month.'
                    ),
                    'what_is_blocked': list(dict.fromkeys(['quit_job', 'take_loan', 'sign_lease', *_PAID_ACTIONS])),
                    'unlock_condition': 'Ensure unencumbered runway exceeds your re-employment parachute by at least 1 month or stabilize outside income.',
                })

        if (
            not income_stable
            and liquid_savings is not None
            and venture_experiment_budget is not None
            and float(liquid_savings) > 0.0
            and float(venture_experiment_budget) > 0.5 * float(liquid_savings)
        ):
            level = max(level, LEVEL_SOFT_BLOCK)
            score = min(score, 35)
            blockers.append({
                'type': 'UNRINGFENCED_EXPERIMENT_BUDGET',
                'dimension': 'financial_readiness',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': (
                    f'Planned experiment budget ({float(venture_experiment_budget):,.0f}) exceeds 50% of liquid savings '
                    f'({float(liquid_savings):,.0f}) without stable household income.'
                ),
                'what_is_blocked': list(dict.fromkeys(['quit_job', 'take_loan', 'sign_lease', *_PAID_ACTIONS])),
                'unlock_condition': 'Ringfence household runway and cap unvalidated venture spend below 50% of liquid savings.',
            })
        elif (
            not income_stable
            and liquid_savings is not None
            and venture_experiment_budget is not None
            and float(liquid_savings) <= 0.0
            and float(venture_experiment_budget) > 0.0
        ):
            level = max(level, LEVEL_SOFT_BLOCK)
            score = min(score, 30)
            blockers.append({
                'type': 'UNRINGFENCED_EXPERIMENT_BUDGET',
                'dimension': 'financial_readiness',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': 'Planned venture experiment spend has zero backing liquid savings without stable income.',
                'what_is_blocked': list(dict.fromkeys(['quit_job', 'take_loan', 'sign_lease', *_PAID_ACTIONS])),
                'unlock_condition': 'Hold paid experiments until liquid household reserves or stable income are confirmed.',
            })

        cap_mode = str(venture_capital_intensity or '').strip().upper()
        if cap_mode in HIGH_CAPITAL_INTENSITY_MODES and not income_stable:
            if effective_runway < 6.0:
                level = max(level, LEVEL_SOFT_BLOCK)
                score = min(score, 35)
                blockers.append({
                    'type': 'VENTURE_CAPITAL_INTENSITY_MISMATCH',
                    'dimension': 'financial_readiness',
                    'severity': LEVEL_SOFT_BLOCK,
                    'reason': (
                        f'High capital-intensity or regulated venture ({cap_mode.lower()}) requires >= 6 months '
                        f'unencumbered runway (currently {effective_runway:.1f}m).'
                    ),
                    'what_is_blocked': list(dict.fromkeys(['quit_job', 'take_loan', 'sign_lease', *_PAID_ACTIONS])),
                    'unlock_condition': 'Extend unencumbered runway to 6+ months, stabilize outside income, or validate with a software/service wedge.',
                })
            elif effective_runway < 9.0:
                level = max(level, LEVEL_WARNING)
                score = min(score, 55)
                warnings.append(
                    f'High capital-intensity venture ({cap_mode.lower()}) carries elevated buffer risk below 9 months unencumbered runway ({effective_runway:.1f}m).'
                )

        return DimensionResult(score=score, level=level, blockers=blockers, warnings=warnings)

    def _evaluate_financial_core(
        self,
        runway_months: float,
        income_stable: bool,
        debt_pressure_level: Optional[int] = None,
        has_dependants: Optional[bool] = None,
        high_debt: Optional[bool] = None,
    ) -> DimensionResult:
        blockers = []
        warnings = []

        no_income = not income_stable

        # --- Level 5: Crisis ---
        if high_debt is True and no_income and has_dependants is True:
            return DimensionResult(
                score=0,
                level=LEVEL_HARD_STOP,
                blockers=[{
                    'type': 'FINANCIAL_CRISIS',
                    'dimension': 'financial_readiness',
                    'severity': LEVEL_HARD_STOP,
                    'reason': 'High debt, no stable income, and dependants detected. '
                              'This combination represents a financial crisis that requires '
                              'immediate professional support.',
                    'what_is_blocked': ['all_platform_activities'],
                    'what_is_allowed': ['financial_counseling_resources', 'support_links'],
                    'unlock_condition':
                        'Stabilise your financial situation with professional support. '
                        'The platform will be here when you are ready.',
                }],
            )

        # --- Level 4: Hard Block ---
        if runway_months < 1 or (high_debt is True and no_income):
            reason = (
                'Less than 1 month of financial runway detected.'
                if runway_months < 1
                else 'High debt combined with no stable income.'
            )
            blockers.append({
                'type': 'FINANCIAL_HARD_BLOCK',
                'dimension': 'financial_readiness',
                'severity': LEVEL_HARD_BLOCK,
                'reason': reason,
                'what_is_blocked': _PAID_ACTIONS,
                'what_is_allowed': _FREE_ACTIONS,
                'unlock_condition':
                    'Establish at least 3 months of financial runway (savings, employment, '
                    'or confirmed pre-revenue investment with documentation).',
            })
            return DimensionResult(score=15, level=LEVEL_HARD_BLOCK, blockers=blockers)

        # --- Debt elevation (bumps level up) ---
        debt_elevation = 0
        if debt_pressure_level is not None and debt_pressure_level >= 4 and not income_stable:
            debt_elevation = 1  # Elevate by one level
        elif debt_pressure_level is not None and debt_pressure_level >= 3 and runway_months < 3:
            debt_elevation = 1

        # --- Level 3: Soft Block ---
        if runway_months < 3:
            level = min(LEVEL_SOFT_BLOCK + debt_elevation, LEVEL_HARD_BLOCK)
            score = max(10, int(runway_months / 3 * 40))
            blockers.append({
                'type': 'FINANCIAL_SOFT_BLOCK',
                'dimension': 'financial_readiness',
                'severity': level,
                'reason': f'Financial runway is under 3 months ({runway_months:.1f} months). '
                           'Low-capital route recommended.',
                'what_is_blocked': _PAID_ACTIONS,
                'what_is_allowed': _FREE_ACTIONS,
                'unlock_condition':
                    'Build your runway to 3+ months before spending on the venture.',
            })
            if debt_pressure_level is not None and debt_pressure_level >= 3:
                warnings.append(
                    'Debt pressure combined with short runway. Consider debt-conscious path.'
                )
            return DimensionResult(score=score, level=level, blockers=blockers, warnings=warnings)

        # --- Level 2: Warning ---
        if runway_months < 6:
            score = int(40 + (runway_months - 3) / 3 * 25)
            warnings.append(
                f'Runway of {runway_months:.1f} months is short. '
                'Keep expenses low and track spend carefully.'
            )
            return DimensionResult(
                score=score,
                level=max(LEVEL_WARNING, debt_elevation),
                warnings=warnings,
            )

        # --- Level 1: OK ---
        if runway_months < 12 or not income_stable:
            score = int(65 + (runway_months - 6) / 6 * 15)
            return DimensionResult(score=min(score, 80), level=LEVEL_OK)

        # --- Level 0: Healthy ---
        score = min(100, int(80 + (runway_months - 12) / 12 * 20))
        return DimensionResult(score=score, level=LEVEL_HEALTHY)

    # ------------------------------------------------------------------
    # DIMENSION 2: Time Capacity
    # ------------------------------------------------------------------
    def evaluate_time_capacity(
        self,
        weekly_available_hours: float,
        schedule_flexibility: Optional[int] = None,  # 0-5 when measured
        paying_customers_exist: bool = False,
    ) -> DimensionResult:
        """
        Special: >= 60h/week AND paying_customers ΓåÆ OPERATIONS_CLEANUP (overload signal).
        """
        blockers = []
        warnings = []
        overload = False
        burnout_risk = False

        # --- Overload signal (Scenario F) ---
        if weekly_available_hours >= OVERLOAD_HOURS:
            overload = True
            if paying_customers_exist:
                # Scenario F: Accidental Entrepreneur
                blockers.append({
                    'type': 'OPERATIONS_OVERLOAD',
                    'dimension': 'time_capacity',
                    'severity': LEVEL_HARD_BLOCK,
                    'reason': f'You are working {OVERLOAD_HOURS}+ hours per week with existing customers. '
                               'Expanding further right now risks burnout and operational failure.',
                    'what_is_blocked': [
                        'new_market_expansion', 'fundraising', 'new_product_features',
                        'additional_customer_acquisition',
                    ],
                    'what_is_allowed': [
                        'operations_documentation',
                        'process_design',
                        'delegation_planning',
                        'stabilisation_tasks',
                    ],
                    'unlock_condition':
                        'Complete Operations Cleanup track: document 3 core processes and '
                        f'reduce weekly hours to under {SUSTAINABLE_HOURS}.',
                })
                result = DimensionResult(
                    score=20, level=LEVEL_HARD_BLOCK, blockers=blockers
                )
                result.overload = True
                return result
            else:
                burnout_risk = True
                warnings.append(
                    f'Working {OVERLOAD_HOURS}+ hours per week is a burnout risk. '
                    'Sustainable building requires protecting your energy.'
                )
                result = DimensionResult(score=30, level=LEVEL_SOFT_BLOCK, warnings=warnings)
                result.burnout_risk = True
                return result

        # --- Level 4: Hard Block (< 2h/week) ---
        if weekly_available_hours < HARD_BLOCK_HOURS:
            blockers.append({
                'type': 'TIME_HARD_BLOCK',
                'dimension': 'time_capacity',
                'severity': LEVEL_HARD_BLOCK,
                'reason': f'Only {weekly_available_hours:.0f} hours per week available. '
                           'Active building is not feasible at this level.',
                'what_is_blocked': ['all_active_building_tasks'],
                'what_is_allowed': ['passive_reading', 'light_ideation'],
                'unlock_condition':
                    'Free up at least 5 consistent hours per week for venture work.',
            })
            return DimensionResult(score=10, level=LEVEL_HARD_BLOCK, blockers=blockers)

        # --- Level 3: Soft Block (3-5h/week) ---
        if weekly_available_hours < MICRO_SPRINT_MAX_HOURS:
            score = int(20 + weekly_available_hours * 3)
            if schedule_flexibility is not None and schedule_flexibility >= 4:
                # Micro-sprint track possible
                warnings.append(
                    'Limited hours but high flexibility ΓÇö micro-sprint track recommended.'
                )
                return DimensionResult(
                    score=score, level=LEVEL_SOFT_BLOCK, warnings=warnings
                )
            blockers.append({
                'type': 'TIME_SOFT_BLOCK',
                'dimension': 'time_capacity',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': f'{weekly_available_hours:.0f} hours/week is very limited. '
                           'Only micro-commitment tasks are recommended.',
                'what_is_blocked': ['complex_multi_step_tasks', 'intensive_research'],
                'what_is_allowed': [
                    'single_question_tasks',
                    'idea_journaling',
                    'short_conversations',
                ],
                'unlock_condition': f'Increase available time to {MICRO_SPRINT_MAX_HOURS}+ hours per week.',
            })
            return DimensionResult(score=score, level=LEVEL_SOFT_BLOCK, blockers=blockers)

        # --- Level 2: Warning (6-9h/week) ---
        if weekly_available_hours < LIMITED_CAPACITY_MAX_HOURS:
            warnings.append(
                f'{weekly_available_hours:.0f} hours/week ΓÇö limited but workable. '
                'Milestones will take longer.'
            )
            return DimensionResult(score=50, level=LEVEL_WARNING, warnings=warnings)

        # --- Level 1: OK (10-19h/week) ---
        if weekly_available_hours < EARLY_STAGE_MAX_HOURS:
            score = int(60 + (weekly_available_hours - 10) * 2)
            return DimensionResult(score=score, level=LEVEL_OK)

        # --- Level 0: Healthy (20+h/week) ---
        score = min(100, int(80 + (weekly_available_hours - 20) * 0.5))
        return DimensionResult(score=score, level=LEVEL_HEALTHY)

    # ------------------------------------------------------------------
    # DIMENSION 3: Personal Stability
    # ------------------------------------------------------------------
    def evaluate_personal_stability(
        self,
        stress_level: int,                  # 0-5
        burnout_signals: List[str],
        life_chaos_signals: List[str],
        acute_personal_crisis: Optional[bool] = None,
        caregiving_without_backup: bool = False,
    ) -> DimensionResult:
        res = self._evaluate_personal_stability_core(
            stress_level=stress_level,
            burnout_signals=burnout_signals,
            life_chaos_signals=life_chaos_signals,
            acute_personal_crisis=acute_personal_crisis,
        )
        if not caregiving_without_backup or res.level >= LEVEL_HARD_BLOCK:
            return res

        warnings = list(res.warnings)
        blockers = list(res.blockers)
        level = res.level
        score = res.score
        if stress_level >= 3 or len(life_chaos_signals) >= 1:
            level = max(level, LEVEL_SOFT_BLOCK)
            score = min(score, 40)
            blockers.append({
                'type': 'CAREGIVING_BACKUP_GAP',
                'dimension': 'personal_stability',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': 'Primary caregiving duties without backup coverage elevate execution disruption risk.',
                'what_is_blocked': ['rigid_sla_commitments', 'high_pressure_deadlines'],
                'what_is_allowed': _FREE_ACTIONS,
                'unlock_condition': 'Arrange backup caregiving coverage or switch to async micro-sprint pacing.',
            })
        else:
            level = max(level, LEVEL_WARNING)
            score = min(score, 55)
            warnings.append('Primary caregiving lacks backup support — build slack into weekly milestones.')

        return DimensionResult(score=score, level=level, blockers=blockers, warnings=warnings)

    def _evaluate_personal_stability_core(
        self,
        stress_level: int,                  # 0-5
        burnout_signals: List[str],
        life_chaos_signals: List[str],
        acute_personal_crisis: Optional[bool] = None,
    ) -> DimensionResult:
        blockers = []
        warnings = []

        burnout_count = len(burnout_signals)
        chaos_count = len(life_chaos_signals)

        # --- Level 5: Hard Stop ---
        if acute_personal_crisis is True or burnout_count >= 7:
            return DimensionResult(
                score=0,
                level=LEVEL_HARD_STOP,
                blockers=[{
                    'type': 'PERSONAL_CRISIS',
                    'dimension': 'personal_stability',
                    'severity': LEVEL_HARD_STOP,
                    'reason': 'Signs of acute personal crisis or severe burnout detected. '
                               'The platform cannot responsibly guide venture-building right now.',
                    'what_is_blocked': ['all_platform_activities'],
                    'what_is_allowed': ['support_resources', 'mental_health_links'],
                    'unlock_condition':
                        'Seek support from a mental health professional or crisis service. '
                        'Return when you feel stable ΓÇö this platform will be here.',
                }],
            )

        # --- Level 4: Hard Block ---
        if stress_level >= 5 or (burnout_count >= 5 and stress_level >= 4) or chaos_count >= 2:
            reason_parts = []
            if stress_level >= 5:
                reason_parts.append('maximum stress level reported')
            if burnout_count >= 5:
                reason_parts.append(f'{burnout_count} burnout signals detected')
            if chaos_count >= 2:
                reason_parts.append(f'{chaos_count} major life disruptions reported')
            blockers.append({
                'type': 'STABILITY_HARD_BLOCK',
                'dimension': 'personal_stability',
                'severity': LEVEL_HARD_BLOCK,
                'reason': 'High personal instability: ' + ', '.join(reason_parts) + '.',
                'what_is_blocked': [
                    'high_pressure_tasks',
                    'investor_pitching',
                    'hiring_processes',
                    'major_financial_commitments',
                ],
                'what_is_allowed': _FREE_ACTIONS[:3],
                'unlock_condition':
                    'Complete at least 3 small platform tasks over 2+ weeks to demonstrate '
                    'consistent capacity. Consider speaking to a counsellor.',
            })
            score = max(5, 25 - burnout_count * 3)
            return DimensionResult(score=score, level=LEVEL_HARD_BLOCK, blockers=blockers)

        # --- Level 3: Soft Block ---
        if stress_level >= 4 and burnout_count >= 3:
            warnings.append(
                'High stress combined with multiple burnout signals. '
                'High-pressure activities should be avoided.'
            )
            blockers.append({
                'type': 'STABILITY_SOFT_BLOCK',
                'dimension': 'personal_stability',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': 'Elevated stress and burnout risk detected.',
                'what_is_blocked': ['fundraising', 'high_pressure_deadlines', 'pitching'],
                'what_is_allowed': _FREE_ACTIONS,
                'unlock_condition': 'Reduce stress signals and maintain consistency for 2 weeks.',
            })
            return DimensionResult(score=35, level=LEVEL_SOFT_BLOCK, blockers=blockers, warnings=warnings)

        # --- Level 2: Warning ---
        if stress_level >= 4 or burnout_count >= 3 or chaos_count >= 1:
            warnings.append(
                'Elevated stress detected. Monitor your capacity and pace yourself.'
            )
            score = max(40, 65 - stress_level * 5 - burnout_count * 3)
            return DimensionResult(score=score, level=LEVEL_WARNING, warnings=warnings)

        # --- Level 1: OK ---
        if stress_level >= 3 or burnout_count >= 1:
            warnings.append('Moderate stress noted ΓÇö proceed with self-care.')
            score = max(60, 80 - stress_level * 5)
            return DimensionResult(score=score, level=LEVEL_OK, warnings=warnings)

        # --- Level 0: Healthy ---
        score = min(100, 90 + (3 - stress_level) * 3)
        return DimensionResult(score=score, level=LEVEL_HEALTHY)

    # ------------------------------------------------------------------
    # DIMENSION 4: Motivation Quality
    # ------------------------------------------------------------------
    def evaluate_motivation_quality(
        self,
        motivation_type: str,   # ESCAPIST|FINANCIAL_ONLY|MISSION|PASSION|IMPACT|MIXED
        mission_clarity: Optional[int] = None,   # 0-5 when measured
        urgency_type: Optional[str] = None,  # PANIC|HIGH|NORMAL|STRATEGIC
    ) -> DimensionResult:
        """
        Motivation quality is a WARNING dimension, never a standalone blocker.
        """
        warnings = []
        level = LEVEL_HEALTHY

        if motivation_type in ('ESCAPIST', 'FINANCIAL_ONLY'):
            level = LEVEL_WARNING
            warnings.append(
                'Primary motivation appears to be escape or purely financial. '
                'Ventures driven only by these motives tend to struggle under pressure. '
                'Reflect on what sustainable meaning this venture would provide.'
            )

        if urgency_type == 'PANIC':
            level = max(level, LEVEL_WARNING)
            warnings.append(
                'Panic-driven urgency detected (e.g., just lost job, financial pressure). '
                'Rushed ventures launched under panic tend to overlook critical risks.'
            )

        if mission_clarity is not None and mission_clarity < 2:
            level = max(level, LEVEL_WARNING)
            warnings.append(
                'Mission is not yet clear. Clarifying the "why" behind this venture '
                'will improve decision-making through tough moments.'
            )

        base_score = 60 if mission_clarity is None else 50 + mission_clarity * 8
        if motivation_type == 'MISSION':
            base_score += 15
        elif motivation_type == 'IMPACT':
            base_score += 20
        elif motivation_type == 'PASSION':
            base_score += 10
        elif motivation_type in ('ESCAPIST', 'FINANCIAL_ONLY'):
            base_score -= 20

        return DimensionResult(score=max(10, min(100, base_score)), level=level, warnings=warnings)

    # ------------------------------------------------------------------
    # DIMENSION 5: Skills & Experience
    # ------------------------------------------------------------------
    def evaluate_skills_experience(
        self,
        domain_skill_level: int,        # 0-5
        relevant_experience_years: int,
        execution_history: bool,        # Has completed a project before
        has_technical_cofounder: bool = False,
        using_nocode_tools: bool = False,
        has_relevant_mentor: bool = False,
    ) -> DimensionResult:
        warnings = []
        blockers = []

        # Compute base score
        base_score = (
            domain_skill_level * 10
            + min(relevant_experience_years, 10) * 3
            + (20 if execution_history else 0)
        )

        # A founder-reported support/tool claim is a hypothesis until its
        # scope and evidence are checked; it must not erase the skill blocker.
        if domain_skill_level <= 1:
            claimed_support = any((
                has_technical_cofounder,
                using_nocode_tools,
                has_relevant_mentor,
                execution_history,
            ))
            blockers.append({
                'type': 'SKILLS_SOFT_BLOCK',
                'dimension': 'skills_experience',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': (
                    'Low core-delivery skill is reported. Claimed support can shape a safer '
                    'route, but does not clear this blocker until its scope is evidenced.'
                    if claimed_support else
                    'Low core-delivery skill with no identified support or scope adjustment.'
                ),
                'what_is_blocked': [
                    'complex_technical_build',
                    'high_cost_custom_development',
                    'solo_execution_tasks',
                ],
                'what_is_allowed': [
                    'idea_clarification',
                    'customer_research',
                    'mentor_or_partner_verification',
                    'manual_or_no_code_pilot_planning',
                ],
                'unlock_condition':
                    'Provide evidence that the relevant mentor/partner is actively involved, '
                    'or define and review a suitably narrow manual/no-code pilot.',
            })
            return DimensionResult(
                score=max(15, base_score),
                level=LEVEL_SOFT_BLOCK,
                blockers=blockers,
            )

        if domain_skill_level <= 2:
            warnings.append(
                'Skill level is moderate. Consider a mentor or technical partner '
                'for areas outside your expertise.'
            )
            level = LEVEL_WARNING
        elif domain_skill_level >= 4 and relevant_experience_years >= 5:
            level = LEVEL_HEALTHY
        else:
            level = LEVEL_OK

        return DimensionResult(
            score=max(20, min(100, base_score)),
            level=level,
            warnings=warnings,
        )

    # ------------------------------------------------------------------
    # DIMENSION 6: Idea Clarity
    # ------------------------------------------------------------------
    def evaluate_idea_clarity(
        self,
        problem_defined: bool,
        target_user_specific: bool,
        value_prop_clear: Optional[bool] = None,
        idea_is_just_features: Optional[bool] = None,
        user_customer_payer_same: Optional[bool] = None,
        *,
        first_use_case_defined: Optional[bool] = None,
        falsification_criteria_defined: Optional[bool] = None,
        has_spoken_to_users: Optional[str] = None,
        direct_evidence_count: int = 0,
    ) -> DimensionResult:
        """Evaluate whether concept anatomy is clear and grounded enough to test safely."""
        blockers = []
        warnings = []

        # --- Level 4: Hard Block ---
        if not target_user_specific:
            blockers.append({
                'type': 'IDEA_CLARITY_HARD_BLOCK',
                'dimension': 'idea_clarity',
                'severity': LEVEL_HARD_BLOCK,
                'reason': 'Target user is too broad ("everyone" or undefined). '
                           'Without a specific target, market research cannot be done reliably.',
                'what_is_blocked': ['market_research', 'business_plan_generation', 'investor_pitch'],
                'what_is_allowed': ['idea_clarification', 'target_user_narrowing_exercises'],
                'unlock_condition':
                    'Define a specific target user: who they are, what problem they have, '
                    'and why this problem matters to them specifically.',
            })
            score = 10 if not problem_defined else 25
            return DimensionResult(score=score, level=LEVEL_HARD_BLOCK, blockers=blockers)

        if not problem_defined:
            blockers.append({
                'type': 'IDEA_CLARITY_HARD_BLOCK',
                'dimension': 'idea_clarity',
                'severity': LEVEL_HARD_BLOCK,
                'reason': 'Problem to be solved is not yet defined.',
                'what_is_blocked': ['market_research', 'business_plan_generation'],
                'what_is_allowed': ['problem_discovery_exercises', 'idea_journaling'],
                'unlock_condition': 'Articulate a specific problem that a specific person experiences.',
            })
            return DimensionResult(score=10, level=LEVEL_HARD_BLOCK, blockers=blockers)

        # --- Level 3: Soft Block ---
        if idea_is_just_features is True or value_prop_clear is False:
            level = LEVEL_SOFT_BLOCK
            if idea_is_just_features:
                warnings.append(
                    'The idea is described as a set of features, not a solution to a problem. '
                    'Reframe around the problem first.'
                )
                blockers.append({
                    'type': 'IDEA_FEATURES_WITHOUT_PROBLEM',
                    'dimension': 'idea_clarity',
                    'severity': LEVEL_SOFT_BLOCK,
                    'reason': 'The concept reads like a feature list without naming a concrete user pain or measurable outcome.',
                    'what_is_blocked': ['paid_development', 'go_to_market', 'investor_pitch'],
                    'what_is_allowed': ['problem_interviews', 'pain_point_mapping', 'idea_clarification'],
                    'unlock_condition': 'Reframe the concept around the specific customer problem, current workaround cost, and measurable outcome.',
                })
            if value_prop_clear is False:
                warnings.append('Value proposition (why this, why you) is not yet clear.')
                if not blockers:
                    blockers.append({
                        'type': 'IDEA_VALUE_PROP_UNCLEAR',
                        'dimension': 'idea_clarity',
                        'severity': LEVEL_SOFT_BLOCK,
                        'reason': 'Outcome-focused value proposition is not yet clear enough for customer testing.',
                        'what_is_blocked': ['go_to_market', 'pricing_definition'],
                        'what_is_allowed': ['problem_interviews', 'idea_clarification'],
                        'unlock_condition': 'State the concrete outcome and why this beats the target user\'s current workaround.',
                    })
            score = 40 if value_prop_clear else 30
            return DimensionResult(score=score, level=level, blockers=blockers, warnings=warnings)

        if user_customer_payer_same is False:
            warnings.append(
                'The user, customer, and payer may be different people. '
                'Clarify who pays and who benefits — this affects your business model significantly.'
            )
            return DimensionResult(score=55, level=LEVEL_WARNING, warnings=warnings)

        # --- Level 0 (Strong) vs Level 1 (Adequate) ---
        spoken = (has_spoken_to_users or '').strip().lower()
        direct_count = max(0, int(direct_evidence_count or 0))
        real_contact = direct_count >= 2 or spoken == 'yes_multiple'
        structured_ready = bool(
            value_prop_clear is True
            and falsification_criteria_defined is True
            and user_customer_payer_same is not False
        )
        if real_contact and structured_ready:
            score = min(
                100,
                88
                + (4 if first_use_case_defined else 0)
                + (4 if direct_count >= 2 else 0)
                + (4 if user_customer_payer_same is True else 0),
            )
            return DimensionResult(score=score, level=LEVEL_HEALTHY)

        if spoken in {'no', 'no_but_know_them'} and direct_count == 0:
            warnings.append(
                'Concept clarity rests on desk assumptions until tested in real target-user conversations.'
            )
        elif not structured_ready:
            warnings.append(
                'Add a measurable outcome value proposition and a falsifiable kill criterion to unlock Strong Idea Clarity.'
            )

        score = min(
            84,
            72
            + (8 if problem_defined else 0)
            + (2 if value_prop_clear else 0)
            + (2 if (real_contact or spoken == 'yes_briefly' or direct_count >= 1) else 0),
        )
        return DimensionResult(score=score, level=LEVEL_OK, warnings=warnings)

    # ------------------------------------------------------------------
    # DIMENSION 7: Founder-Idea Fit
    # ------------------------------------------------------------------
    def evaluate_founder_idea_fit(
        self,
        risk_tolerance: int,     # 0-5 (0=very low, 5=very high)
        venture_risk_level: int, # 0-5 (how risky is the venture type)
        lifestyle_fit: int,      # 0-5
        values_alignment: int,   # 0-5
    ) -> DimensionResult:
        warnings = []
        blockers = []

        risk_mismatch = abs(risk_tolerance - venture_risk_level)
        base_score = (
            (5 - risk_mismatch) * 8
            + lifestyle_fit * 8
            + values_alignment * 8
        )

        if risk_mismatch >= 3:
            blockers.append({
                'type': 'FOUNDER_IDEA_MISMATCH',
                'dimension': 'founder_idea_fit',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': f'Large risk mismatch: your tolerance is {risk_tolerance}/5 '
                           f'but venture requires {venture_risk_level}/5 risk.',
                'what_is_blocked': ['high_commitment_pivots', 'major_resource_allocation'],
                'what_is_allowed': ['idea_adaptation_exploration', 'co_founder_search'],
                'unlock_condition':
                    'Consider adapting the venture to match your risk tolerance, '
                    'or finding a co-founder with complementary risk appetite.',
            })
            return DimensionResult(
                score=max(20, base_score),
                level=LEVEL_SOFT_BLOCK,
                blockers=blockers,
            )

        if risk_mismatch >= 2 or lifestyle_fit <= 1:
            warnings.append('Moderate mismatch between founder profile and venture type.')
            return DimensionResult(score=max(40, base_score), level=LEVEL_WARNING, warnings=warnings)

        return DimensionResult(score=max(50, min(100, base_score)), level=LEVEL_OK)

    # ------------------------------------------------------------------
    # DIMENSION 8: Legal / Employment Restrictions
    # ------------------------------------------------------------------
    def evaluate_legal_employment(
        self,
        has_non_compete: bool = False,
        non_compete_in_same_area: Optional[bool] = None,
        employer_ip_risk: bool = False,
        immigration_restriction: bool = False,
        illegal_venture: bool = False,
        non_solicitation_risk: bool = False,
        university_or_grant_ip_risk: bool = False,
        kyc_or_disqualification_bar: bool = False,
    ) -> DimensionResult:
        """
        Legal/Ethical is HIGHEST PRIORITY (Priority 1 in routing order).
        """
        blockers = []

        # Non-negotiable stops
        if illegal_venture:
            return DimensionResult(
                score=0,
                level=LEVEL_HARD_STOP,
                blockers=[{
                    'type': 'ILLEGAL_VENTURE_STOP',
                    'dimension': 'legal_employment',
                    'severity': LEVEL_HARD_STOP,
                    'reason': 'The venture as described involves illegal or unethical activity.',
                    'what_is_blocked': ['all_platform_activities'],
                    'what_is_allowed': [],
                    'unlock_condition':
                        'This block cannot be unlocked. Consider a fundamentally different venture.',
                }],
            )

        blockers = []
        warnings = []
        min_score = 95
        max_level = LEVEL_HEALTHY

        if immigration_restriction:
            blockers.append({
                'type': 'IMMIGRATION_LEGAL_STOP',
                'dimension': 'legal_employment',
                'severity': LEVEL_HARD_STOP,
                'reason': 'Immigration or visa restrictions prevent self-employment.',
                'what_is_blocked': ['all_active_activities'],
                'what_is_allowed': ['planning', 'legal_research'],
                'unlock_condition':
                    'Consult an immigration lawyer to explore legal paths to entrepreneurship.',
            })
            min_score = min(min_score, 0)
            max_level = max(max_level, LEVEL_HARD_STOP)

        if kyc_or_disqualification_bar:
            blockers.append({
                'type': 'KYC_FIDUCIARY_HARD_BLOCK',
                'dimension': 'legal_employment',
                'severity': LEVEL_HARD_BLOCK,
                'reason': 'Banking KYB or statutory director-disqualification restriction detected.',
                'what_is_blocked': ['incorporate', 'accept_investment', 'take_loan'],
                'what_is_allowed': ['planning', 'legal_research'],
                'unlock_condition': 'Resolve KYB or director eligibility constraints with qualified legal counsel.',
            })
            min_score = min(min_score, 15)
            max_level = max(max_level, LEVEL_HARD_BLOCK)

        if employer_ip_risk:
            blockers.append({
                'type': 'EMPLOYER_IP_HARD_BLOCK',
                'dimension': 'legal_employment',
                'severity': LEVEL_HARD_BLOCK,
                'reason': 'Risk of employer IP claim detected '
                           '(building on employer time, using employer tools or data).',
                'what_is_blocked': ['product_development', 'technical_build', 'ip_creation'],
                'what_is_allowed': ['planning', 'market_research', 'customer_conversations'],
                'unlock_condition':
                    'Get written confirmation from your employer or consult an employment '
                    'lawyer to clarify IP ownership.',
            })
            min_score = min(min_score, 20)
            max_level = max(max_level, LEVEL_HARD_BLOCK)

        if university_or_grant_ip_risk:
            blockers.append({
                'type': 'BACKGROUND_IP_ENCUMBRANCE_BLOCK',
                'dimension': 'legal_employment',
                'severity': LEVEL_HARD_BLOCK,
                'reason': 'Potential background IP encumbrance from university, grant, or prior institution.',
                'what_is_blocked': ['incorporate', 'send_investor_materials', 'commercial_licensing'],
                'what_is_allowed': ['planning', 'customer_conversations'],
                'unlock_condition': 'Secure written IP release or technology-transfer clarification before commercializing.',
            })
            min_score = min(min_score, 20)
            max_level = max(max_level, LEVEL_HARD_BLOCK)

        if has_non_compete and non_compete_in_same_area is True:
            blockers.append({
                'type': 'NON_COMPETE_SOFT_BLOCK',
                'dimension': 'legal_employment',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': 'Non-compete agreement may restrict building in this area.',
                'what_is_blocked': ['direct_competitor_build'],
                'what_is_allowed': ['adjacent_market_exploration', 'different_venture_type'],
                'unlock_condition':
                    'Consult an employment lawyer to understand the exact scope of your non-compete.',
            })
            min_score = min(min_score, 40)
            max_level = max(max_level, LEVEL_SOFT_BLOCK)
        elif has_non_compete:
            warnings.append('Non-compete exists — scope unclear. Verify before building in your industry.')
            min_score = min(min_score, 70)
            max_level = max(max_level, LEVEL_WARNING)

        if non_solicitation_risk:
            blockers.append({
                'type': 'NON_SOLICITATION_SOFT_BLOCK',
                'dimension': 'legal_employment',
                'severity': LEVEL_SOFT_BLOCK,
                'reason': 'Active non-solicitation covenant may restrict approaching former clients or staff.',
                'what_is_blocked': ['employer_account_outreach', 'colleague_poaching'],
                'what_is_allowed': ['independent_prospect_discovery'],
                'unlock_condition': 'Restrict customer outreach to unrelated accounts or verify covenant scope with counsel.',
            })
            min_score = min(min_score, 40)
            max_level = max(max_level, LEVEL_SOFT_BLOCK)

        return DimensionResult(score=min_score, level=max_level, blockers=blockers, warnings=warnings)

    def evaluate_cofounder_governance(
        self,
        cofounder_count: int = 1,
        vesting_cliff_agreed: bool = True,
        ip_assigned_all_contributors: bool = True,
        deadlock_mechanism_defined: bool = True,
    ) -> DimensionResult:
        """Evaluate relational/equity hygiene when more than one founder is involved."""
        if int(cofounder_count or 1) <= 1:
            return DimensionResult(score=95, level=LEVEL_HEALTHY)

        if not ip_assigned_all_contributors:
            return DimensionResult(
                score=20,
                level=LEVEL_HARD_BLOCK,
                blockers=[{
                    'type': 'COFOUNDER_IP_UNASSIGNED_BLOCK',
                    'dimension': 'legal_employment',
                    'severity': LEVEL_HARD_BLOCK,
                    'reason': 'Multi-founder venture lacks signed IP assignment from every founder and contributor.',
                    'what_is_blocked': ['send_investor_materials', 'accept_investment', 'public_launch'],
                    'what_is_allowed': ['planning', 'customer_conversations'],
                    'unlock_condition': 'Execute written IP assignments across all co-founders and contributors.',
                }],
            )

        if not vesting_cliff_agreed:
            return DimensionResult(
                score=40,
                level=LEVEL_SOFT_BLOCK,
                blockers=[{
                    'type': 'COFOUNDER_UNVESTED_SPLIT_BLOCK',
                    'dimension': 'legal_employment',
                    'severity': LEVEL_SOFT_BLOCK,
                    'reason': 'Co-founder split lacks 4-year reverse vesting with a 1-year cliff.',
                    'what_is_blocked': ['incorporate', 'accept_investment'],
                    'what_is_allowed': ['equity_split_planning'],
                    'unlock_condition': 'Adopt contribution-weighted equity with a 48-month vesting schedule and 12-month cliff.',
                }],
            )

        if not deadlock_mechanism_defined:
            return DimensionResult(
                score=65,
                level=LEVEL_WARNING,
                warnings=['Multi-founder venture has no documented deadlock tie-breaker or decision-rights split.'],
            )

        return DimensionResult(score=95, level=LEVEL_HEALTHY)

    # ------------------------------------------------------------------
    # DIMENSION 9: Health & Energy
    # ------------------------------------------------------------------
    def evaluate_health_energy(
        self,
        energy_level: int,              # 0-5
        affects_work_capacity: Optional[bool] = None,
        active_intensive_treatment: Optional[bool] = None,
    ) -> DimensionResult:
        warnings = []
        blockers = []

        if active_intensive_treatment is True and energy_level <= 1:
            blockers.append({
                'type': 'HEALTH_HARD_BLOCK',
                'dimension': 'health_energy',
                'severity': LEVEL_HARD_BLOCK,
                'reason': 'Active intensive treatment combined with very low energy.',
                'what_is_blocked': ['intensive_tasks', 'high_output_phases'],
                'what_is_allowed': ['light_ideation', 'passive_research'],
                'unlock_condition': 'Resume when energy stabilises above 3/5.',
            })
            return DimensionResult(score=10, level=LEVEL_HARD_BLOCK, blockers=blockers)

        if energy_level <= 2 and affects_work_capacity is True:
            warnings.append(
                'Low energy that affects work capacity detected. '
                'Micro-commitment track recommended.'
            )
            return DimensionResult(score=25, level=LEVEL_SOFT_BLOCK, warnings=warnings)

        if energy_level <= 2:
            warnings.append('Low energy reported ΓÇö pace yourself and protect recovery time.')
            return DimensionResult(score=40, level=LEVEL_WARNING, warnings=warnings)

        if energy_level <= 3:
            return DimensionResult(score=60, level=LEVEL_OK)

        return DimensionResult(score=80 + energy_level * 4, level=LEVEL_HEALTHY)

    # ------------------------------------------------------------------
    # COMPOSITE: Worst-case wins, NEVER average
    # ------------------------------------------------------------------
    def compute_overall_readiness(self, dim_results: dict) -> tuple:
        """
        Returns: (overall_level, recommended_route)

        KEY INVARIANT: overall_level = MAX of all individual levels.
        Level 5 propagates immediately. Level 4 blocks everything below.
        """
        # A missing result means that dimension has not been assessed yet. It
        # must not be treated as a healthy score or prevent other dimensions
        # from being evaluated.
        assessed_dimensions = {
            name: result
            for name, result in dim_results.items()
            if result is not None
        }
        all_levels = {
            name: result.level
            for name, result in assessed_dimensions.items()
        }

        # Hard Stop propagates immediately
        if any(v == LEVEL_HARD_STOP for v in all_levels.values()):
            return LEVEL_HARD_STOP, ROUTE_HARD_STOP

        # Determine overall level
        overall = max(all_levels.values(), default=LEVEL_HEALTHY)

        # Determine route based on which dimensions are blocking
        fin = assessed_dimensions.get('financial', DimensionResult(score=100, level=0))
        time = assessed_dimensions.get('time_capacity', DimensionResult(score=100, level=0))
        legal = assessed_dimensions.get('legal_employment', DimensionResult(score=100, level=0))
        stability = assessed_dimensions.get('personal_stability', DimensionResult(score=100, level=0))

        # Detect overload signal (Scenario F)
        if getattr(time, 'overload', False):
            return LEVEL_HARD_BLOCK, ROUTE_OPERATIONS_CLEANUP

        # Legal/ethical always first (CEO Priority 1)
        if legal.level >= LEVEL_SOFT_BLOCK:
            return overall, ROUTE_STABILIZE

        if overall == LEVEL_HARD_BLOCK:
            if fin.level >= LEVEL_HARD_BLOCK:
                return overall, ROUTE_STABILIZE
            if stability.level >= LEVEL_HARD_BLOCK:
                return overall, ROUTE_STABILIZE
            return overall, ROUTE_STABILIZE

        if overall == LEVEL_SOFT_BLOCK:
            if fin.level >= LEVEL_SOFT_BLOCK:
                return overall, ROUTE_LOW_CAPITAL
            if time.level >= LEVEL_SOFT_BLOCK:
                return overall, ROUTE_LOW_CAPITAL
            return overall, ROUTE_LOW_CAPITAL

        if overall == LEVEL_WARNING:
            return overall, ROUTE_CONTINUE

        return overall, ROUTE_CONTINUE

    # ------------------------------------------------------------------
    # COMPENSATION RULES (Level 2-3 only)
    # ------------------------------------------------------------------
    def get_compensation_rules(self, results: dict, raw_responses: dict) -> list:
        """
        Identify conditional supports that can shape a safer response to
        level 2-3 risks. Claims remain unverified and never lower readiness.
        HARD RULE: Level 4-5 are NEVER compensable.

        Returns list of applied compensation objects.
        """
        applied = []
        financial = results.get('financial')
        skills = results.get('skills_experience')

        # Stable income can support exploration, but does not prove that
        # personal runway is sufficient for venture spending or commitments.
        if financial and financial.level == LEVEL_SOFT_BLOCK:
            if raw_responses.get('income_stable') is True:
                applied.append({
                    'rule_id': 'low_runway_stable_income',
                    'risk_compensated': 'short_runway',
                    'compensator': 'stable_part_time_income',
                    'evidence_required': True,
                    'status': 'REQUIRES_EVIDENCE',
                    'condition': 'Confirm stable income covers essential personal costs.',
                    'still_blocked': ['loans', 'hiring', 'leases', 'high_cost_spending'],
                    'note': 'Stable income may support low-cost exploration, but does not '
                            'clear the short-runway warning or authorize venture spending.',
                    'level_reduced_by': 0,  # Support claim; readiness is unchanged.
                })

        skill_level = raw_responses.get('domain_skill_level')
        experience_years = raw_responses.get('relevant_experience_years')
        low_skill = type(skill_level) is int and skill_level <= 1
        low_experience = type(experience_years) is int and experience_years <= 1

        def add_claim(rule_id, risk, compensator, condition, still_blocked, note):
            applied.append({
                'rule_id': rule_id,
                'risk_compensated': risk,
                'compensator': compensator,
                'evidence_required': True,
                'status': 'REQUIRES_EVIDENCE',
                'condition': condition,
                'still_blocked': still_blocked,
                'note': note,
                'level_reduced_by': 0,
            })

        # Skills and experience are only assessed when the complete explicit
        # Phase 1 skills/support contract is present.
        if low_skill and skills and skills.level >= LEVEL_WARNING:
            if raw_responses.get('has_relevant_mentor') is True:
                add_claim(
                    'low_skill_relevant_mentor', 'low_core_delivery_skill',
                    'active_relevant_mentor',
                    'Show relevant expertise and active involvement in this venture.',
                    ['complex_technical_build', 'high_cost_custom_development'],
                    'A relevant mentor may help cover the skill gap after their scope and '
                    'involvement are checked; the gap remains open for now.',
                )
            if raw_responses.get('has_technical_cofounder') is True:
                add_claim(
                    'low_skill_technical_partner', 'low_core_delivery_skill',
                    'committed_technical_cofounder',
                    'Confirm the partner’s role, capability, and commitment to this venture.',
                    ['complex_technical_build', 'high_cost_custom_development'],
                    'A technical partner may cover part of the skill gap after commitment '
                    'and capability are evidenced; the gap remains open for now.',
                )
            if raw_responses.get('using_nocode_tools') is True:
                add_claim(
                    'low_skill_manual_or_nocode_route', 'low_core_delivery_skill',
                    'manual_or_no_code_pilot',
                    'Keep the first test manual or no-code and review its scope before building.',
                    ['complex_technical_build', 'high_cost_custom_development'],
                    'A narrow manual/no-code pilot can reduce technical exposure, but does '
                    'not justify custom development or sensitive-data handling.',
                )
            if raw_responses.get('execution_history') is True:
                add_claim(
                    'low_skill_prior_execution', 'low_core_delivery_skill',
                    'completed_prior_project',
                    'Use a relevant completed project to evidence practical execution skills.',
                    ['complex_technical_build', 'high_cost_custom_development'],
                    'A completed project is useful execution evidence, but does not by itself '
                    'establish the specialist skills this venture requires.',
                )
        if (
            low_experience
            and raw_responses.get('has_spoken_to_users') == 'yes_multiple'
            and raw_responses.get('target_user_specific') is True
            and raw_responses.get('problem_defined') is True
        ):
            add_claim(
                'limited_experience_structured_discovery',
                'limited_relevant_experience',
                'multiple_specific_customer_conversations',
                'Retain evidence from multiple conversations with the specific target group.',
                ['high_cost_scaling', 'external_demand_claims_without_evidence'],
                'Multiple target-user conversations support the discovery step, but do not '
                'replace relevant experience or prove demand.',
            )

        # Existing paying-customer evidence supports a low-cost validation route,
        # not the founder's personal financial runway.
        if financial and financial.level == LEVEL_SOFT_BLOCK:
            if raw_responses.get('paying_customers_exist') is True:
                add_claim(
                    'low_runway_paying_customers', 'short_runway',
                    'venture_revenue_signal',
                    'Verify current customer payments and keep personal and venture finances separate.',
                    ['loans', 'hiring', 'leases', 'high_cost_spending'],
                    'Paying customers are a venture signal, not proof of personal runway; '
                    'continue only with a low-capital path.',
                )

        # Low experience + relevant mentor + completed action combines
        # support with evidence of learning-by-doing; it remains conditional.
        if (
            low_experience
            and raw_responses.get('has_relevant_mentor') is True
            and raw_responses.get('execution_history') is True
        ):
            add_claim(
                'limited_experience_mentor_and_execution',
                'limited_relevant_experience',
                'active_mentor_and_prior_execution',
                'Confirm mentor involvement and review the completed project for relevance.',
                ['high_risk_scaling', 'major_financial_commitments'],
                'Mentor access plus prior execution can support low-risk learning, but neither '
                'proves readiness for high-risk scaling.',
            )

        return applied

    # ------------------------------------------------------------------
    # SCENARIO DETECTION (CEO Section 4.5)
    # ------------------------------------------------------------------
    def detect_scenario(self, raw: dict, results: dict) -> Optional[str]:
        """
        Detect which of CEO's 6 prototype scenarios best matches the user.
        Returns scenario tag or None.
        """
        fin = results.get('financial')
        time = results.get('time_capacity')
        skills = results.get('skills_experience')

        # Scenario A: Overexcited Beginner
        # Zero runway + quit job + high passion/urgency
        if (fin and fin.level >= LEVEL_HARD_BLOCK and
                raw.get('just_quit_job') and
                raw.get('motivation_type') in ('PASSION', 'ESCAPIST', 'FINANCIAL_ONLY')):
            return 'OVEREXCITED_BEGINNER'

        # Scenario F: Accidental Entrepreneur (overload + paying customers)
        if (time and getattr(time, 'overload', False) and
                raw.get('paying_customers_exist')):
            return 'ACCIDENTAL_ENTREPRENEUR'

        # Scenario D: Deep-Tech
        if (skills and skills.score >= 70 and
                raw.get('venture_type') == 'DEEP_TECH' and
                not raw.get('has_commercial_experience')):
            return 'DEEP_TECH_INNOVATOR'

        # Scenario H: Impact Visionary
        if (raw.get('motivation_type') == 'IMPACT' and
                raw.get('venture_type') in ('SOCIAL', 'NON_PROFIT') and
                raw.get('funding_model_clear') is False):
            return 'IMPACT_VISIONARY'

        # Scenario C: Failed Founder
        if raw.get('had_previous_failed_venture') and raw.get('has_debt'):
            return 'FAILED_FOUNDER_RESTART'

        # Scenario B: Experienced Professional
        if (skills and skills.score >= 65 and
                skills.level <= LEVEL_WARNING and
                raw.get('corporate_background') and
                not raw.get('has_validated_with_real_customers')):
            return 'EXPERIENCED_PROFESSIONAL'

        return None

    # ------------------------------------------------------------------
    # FOUNDER TYPE CLASSIFICATION (CEO Section 2.2 ΓÇö 16 types A-P)
    # ------------------------------------------------------------------
    def classify_founder_type(self, raw: dict, overall_level: int) -> Optional[str]:
        """
        Classify user into one of 16 founder types (A-P).
        Returns single letter or None.
        """
        venture_type = raw.get('venture_type', '')
        motivation = raw.get('motivation_type', '')
        experience = raw.get('relevant_experience_years', 0)
        failed_before = raw.get('had_previous_failed_venture', False)
        has_customers = raw.get('paying_customers_exist', False)
        corporate = raw.get('corporate_background', False)
        no_idea_yet = raw.get('no_idea_yet', False)

        if no_idea_yet:
            return 'P'  # No-Idea Explorer

        if venture_type == 'DEEP_TECH':
            return 'G'  # Deep-Tech / Research Founder

        if motivation == 'IMPACT' or venture_type in ('SOCIAL', 'NON_PROFIT'):
            return 'H'  # Impact-Driven / Social Founder

        if failed_before:
            return 'F'  # Failed or Struggling Founder

        if has_customers and overall_level >= LEVEL_SOFT_BLOCK:
            return 'J'  # Overloaded / Operational Founder

        if has_customers:
            return 'C'  # Side-Hustler With Traction

        if corporate and experience >= 5:
            return 'E'  # Experienced Industry Professional

        if corporate and experience >= 2:
            return 'B'  # Career Switcher / Professional Founder

        if venture_type == 'LOCAL':
            return 'K'  # Local / Community Business Founder

        if venture_type in ('SAAS', 'DIGITAL'):
            return 'L'  # Digital Product / SaaS Founder

        if experience == 0:
            return 'A'  # Aspiring First-Time Founder

        return 'A'

    # ------------------------------------------------------------------
    # MASTER EVALUATION
    # ------------------------------------------------------------------
    def evaluate_all(
        self,
        responses: dict,
        *,
        macro_dimension_assessments: Optional[dict] = None,
    ) -> Phase1Result:
        """
        Run all dimensions. Return typed Phase1Result.

        The route validates the current Phase 1 contract before calling this
        method. Only measured fields are evaluated; later-phase dimensions are
        returned as unassessed rather than assigned neutral defaults.
        """
        r = responses  # shorthand

        # --- Run each dimension ---
        debt_pressure_raw = r.get('debt_pressure_level')
        debt_pressure_level = int(debt_pressure_raw) if debt_pressure_raw is not None else None
        has_dependants_raw = r.get('has_dependants')
        has_dependants = bool(has_dependants_raw) if has_dependants_raw is not None else None
        high_debt_raw = r.get('high_debt')
        if high_debt_raw is not None:
            high_debt = bool(high_debt_raw)
        elif debt_pressure_level is not None and debt_pressure_level >= 4:
            high_debt = True
        else:
            high_debt = None

        fin = self.evaluate_financial_readiness(
            runway_months=r.get('financial_runway_months'),
            income_stable=r['income_stable'],
            debt_pressure_level=debt_pressure_level,
            has_dependants=has_dependants,
            high_debt=high_debt,
            encumbered_runway_share=float(r.get('encumbered_runway_share', 0.0) or 0.0),
            benefit_cliff_risk=bool(r.get('benefit_cliff_risk', False)),
            healthcare_continuity_risk=bool(r.get('healthcare_continuity_risk', False)),
            reemployment_months=r.get('reemployment_months'),
            liquid_savings=r.get('liquid_savings'),
            monthly_essential_burn=r.get('monthly_essential_burn'),
            monthly_outside_income=r.get('monthly_outside_income'),
            venture_experiment_budget=r.get('venture_experiment_budget'),
            venture_capital_intensity=r.get('venture_capital_intensity'),
        )

        time = self.evaluate_time_capacity(
            weekly_available_hours=float(r['weekly_available_hours']),
            paying_customers_exist=r['paying_customers_exist'],
        )

        stability = self.evaluate_personal_stability(
            stress_level=r['stress_level'],
            burnout_signals=list(r['burnout_signals']),
            life_chaos_signals=list(r['life_chaos_signals']),
            caregiving_without_backup=bool(r.get('caregiving_without_backup', False)),
        )

        motivation = self.evaluate_motivation_quality(
            motivation_type=r['motivation_type'],
        )

        skill_fields = {
            'domain_skill_level', 'relevant_experience_years', 'execution_history',
            'has_relevant_mentor', 'has_technical_cofounder', 'using_nocode_tools',
        }
        if skill_fields.issubset(r):
            skills = self.evaluate_skills_experience(
                domain_skill_level=r['domain_skill_level'],
                relevant_experience_years=r['relevant_experience_years'],
                execution_history=r['execution_history'],
                has_technical_cofounder=r['has_technical_cofounder'],
                using_nocode_tools=r['using_nocode_tools'],
                has_relevant_mentor=r['has_relevant_mentor'],
            )
        else:
            skills = None

        reconciled_idea = reconcile_idea_clarity(
            problem_defined=r.get('problem_defined'),
            target_user_specific=r.get('target_user_specific'),
            idea_description=r.get('idea_description'),
            problem_description=r.get('problem_description'),
            target_user_description=r.get('target_user_description'),
            value_proposition=r.get('value_proposition'),
            value_prop_clear=r.get('value_prop_clear'),
            idea_is_just_features=r.get('idea_is_just_features'),
            user_customer_payer_same=r.get('user_customer_payer_same'),
            first_use_case=r.get('first_use_case'),
            first_use_case_defined=r.get('first_use_case_defined'),
            falsification_criteria=r.get('falsification_criteria'),
            falsification_criteria_defined=r.get('falsification_criteria_defined'),
            has_spoken_to_users=r.get('has_spoken_to_users'),
            direct_evidence_count=int(r.get('direct_evidence_count') or 0),
        )
        idea = self.evaluate_idea_clarity(
            problem_defined=reconciled_idea['problem_defined'],
            target_user_specific=reconciled_idea['target_user_specific'],
            value_prop_clear=reconciled_idea['value_prop_clear'],
            idea_is_just_features=reconciled_idea['idea_is_just_features'],
            user_customer_payer_same=reconciled_idea['user_customer_payer_same'],
            first_use_case_defined=reconciled_idea['first_use_case_defined'],
            falsification_criteria_defined=reconciled_idea['falsification_criteria_defined'],
            has_spoken_to_users=reconciled_idea['has_spoken_to_users'],
            direct_evidence_count=reconciled_idea['direct_evidence_count'],
        )

        fit = None

        legal = self.evaluate_legal_employment(
            has_non_compete=r['has_non_compete'],
            non_compete_in_same_area=r.get('non_compete_in_same_area'),
            employer_ip_risk=r['employer_ip_risk'],
            immigration_restriction=r['immigration_restriction'],
            illegal_venture=r['illegal_venture'],
            non_solicitation_risk=bool(r.get('non_solicitation_risk', False)),
            university_or_grant_ip_risk=bool(r.get('university_or_grant_ip_risk', False)),
            kyc_or_disqualification_bar=bool(r.get('kyc_or_disqualification_bar', False)),
        )

        cofounder_count = int(r.get('cofounder_count', 1) or 1)
        if cofounder_count > 1:
            cofounder_gov = self.evaluate_cofounder_governance(
                cofounder_count=cofounder_count,
                vesting_cliff_agreed=bool(r.get('vesting_cliff_agreed', True)),
                ip_assigned_all_contributors=bool(r.get('ip_assigned_all_contributors', True)),
                deadlock_mechanism_defined=bool(r.get('deadlock_mechanism_defined', True)),
            )
            legal = DimensionResult(
                score=min(legal.score, cofounder_gov.score),
                level=max(legal.level, cofounder_gov.level),
                blockers=[*legal.blockers, *cofounder_gov.blockers],
                warnings=[*legal.warnings, *cofounder_gov.warnings],
            )

        health = self.evaluate_health_energy(
            energy_level=r['energy_level'],
        )

        founder_market_fit = None
        market_validity = None
        business_model = None
        network = None

        all_dims = {
            'financial': fin,
            'time_capacity': time,
            'personal_stability': stability,
            'motivation_quality': motivation,
            'idea_clarity': idea,
            'legal_employment': legal,
            'health_energy': health,
        }
        if skills is not None:
            all_dims['skills_experience'] = skills

        if macro_dimension_assessments:
            from src.services.macro_dimension_scoring import composite_inputs
            all_dims.update(composite_inputs(macro_dimension_assessments))

        overall_level, recommended_route = self.compute_overall_readiness(all_dims)

        # Collect all active blockers
        active_blockers = []
        for dim_result in all_dims.values():
            active_blockers.extend(dim_result.blockers)

        # Build allowed / blocked action lists from blockers
        blocked_action_set = {}
        for bl in active_blockers:
            for action in bl.get('what_is_blocked', []):
                blocked_action_set[action] = {
                    'action': action,
                    'reason': bl['reason'],
                    'unlock_condition': bl.get('unlock_condition', ''),
                }
        allowed_actions = list({
            a
            for bl in active_blockers
            for a in bl.get('what_is_allowed', [])
        })
        if not active_blockers:
            allowed_actions = ['all_actions']

        compensation_rules = self.get_compensation_rules(all_dims, r)

        # Detect scenario and founder type
        scenario = self.detect_scenario(r, all_dims)
        founder_type = None

        # Route override for specific scenarios
        if scenario == 'ACCIDENTAL_ENTREPRENEUR':
            recommended_route = ROUTE_OPERATIONS_CLEANUP
        elif scenario == 'DEEP_TECH_INNOVATOR':
            recommended_route = ROUTE_DEEP_TECH
        elif scenario == 'IMPACT_VISIONARY':
            recommended_route = ROUTE_IMPACT_SOCIAL
        elif scenario == 'FAILED_FOUNDER_RESTART':
            recommended_route = ROUTE_DEBT_CONSCIOUS
        elif scenario == 'EXPERIENCED_PROFESSIONAL':
            recommended_route = ROUTE_CORPORATE_TRANSITION if overall_level <= LEVEL_WARNING else recommended_route

        return Phase1Result(
            financial=fin,
            time_capacity=time,
            personal_stability=stability,
            motivation_quality=motivation,
            skills_experience=skills,
            idea_clarity=idea,
            founder_idea_fit=fit,
            legal_employment=legal,
            health_energy=health,
            founder_market_fit=founder_market_fit,
            market_validity=market_validity,
            business_model=business_model,
            network_mentorship=network,
            overall_level=overall_level,
            recommended_route=recommended_route,
            active_blockers=active_blockers,
            allowed_actions=allowed_actions,
            blocked_actions=list(blocked_action_set.values()),
            compensation_rules=compensation_rules,
            macro_dimension_assessments=macro_dimension_assessments or {},
            burnout_signal=getattr(stability, 'burnout_risk', False),
            overload_signal=getattr(time, 'overload', False),
            detected_scenario=scenario,
            founder_type=founder_type,
        )
