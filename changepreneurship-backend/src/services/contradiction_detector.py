"""
ContradictionDetector ΓÇö Sprint 2 (S2-04)
=========================================
Detects logical contradictions between a user's stated values/constraints
and their stated intentions/goals.

CEO Section 3.4 Example 5:
  "User says very low risk tolerance but wants to quit job, take loans,
  build a high-risk product ΓåÆ contradiction."

Rules:
  - Level 3 contradiction = Soft Block (slow down, explain)
  - Level 4+ contradiction = must be resolved before progress on that dimension
  - NEVER block on a single data point alone ΓÇö must be multiple corroborating signals
  - Contradiction is NOT a failure; it is information to surface and discuss
"""
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any, List, Optional


def _dec_or_none(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).replace("€", "").replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None
    return dec if dec.is_finite() else None


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
CONTRADICTION_LEVEL_NOTE = 1       # Informational, no block
CONTRADICTION_LEVEL_WARNING = 2    # Warning, pace down
CONTRADICTION_LEVEL_SOFT = 3       # Soft block on affected dimension
CONTRADICTION_LEVEL_HARD = 4       # Must resolve before progress


@dataclass
class Contradiction:
    type: str
    level: int
    dimension_a: str
    dimension_b: str
    explanation: str
    recommendation: str
    affected_actions: List[str] = field(default_factory=list)


@dataclass
class ContradictionResult:
    contradictions: List[Contradiction]
    max_level: int
    has_blocking_contradiction: bool  # level >= 4
    summary: str


class ContradictionDetector:
    """
    Stateless detector ΓÇö call evaluate(responses) with the current answer set.
    """

    def evaluate(self, responses: dict) -> ContradictionResult:
        """
        Evaluate all contradiction rules against the given response dict.
        Returns ContradictionResult.
        """
        found: List[Contradiction] = []
        r = responses

        # -- Rule 1: Low risk tolerance + high-risk actions ---------------
        risk_tol = int(r.get('risk_tolerance', 3))
        actions = r.get('intended_actions', [])

        if risk_tol <= 1:
            if r.get('intend_to_quit_job'):
                found.append(Contradiction(
                    type='RISK_ACTION_MISMATCH',
                    level=CONTRADICTION_LEVEL_HARD,
                    dimension_a='risk_tolerance',
                    dimension_b='intended_actions',
                    explanation=(
                        'You indicated a very low risk tolerance, but also plan to '
                        'quit your job to pursue this. Quitting employment is a high-risk action.'
                    ),
                    recommendation=(
                        'Consider building this as a side project until it generates income '
                        'that replaces your salary, or revisit your risk tolerance assessment.'
                    ),
                    affected_actions=['quit_job'],
                ))

            if r.get('intend_to_take_loan'):
                found.append(Contradiction(
                    type='RISK_ACTION_MISMATCH',
                    level=CONTRADICTION_LEVEL_HARD,
                    dimension_a='risk_tolerance',
                    dimension_b='intended_actions',
                    explanation=(
                        'You indicated a very low risk tolerance, but plan to take on debt '
                        'to fund this venture. Debt increases your personal financial risk significantly.'
                    ),
                    recommendation=(
                        'Consider starting without debt and only adding financing once you have '
                        'evidence that the venture works.'
                    ),
                    affected_actions=['take_loan', 'debt_financing'],
                ))

            venture_risk = int(r.get('venture_risk_level', 2))
            if venture_risk >= 4:
                found.append(Contradiction(
                    type='RISK_VENTURE_MISMATCH',
                    level=CONTRADICTION_LEVEL_SOFT,
                    dimension_a='risk_tolerance',
                    dimension_b='venture_risk_level',
                    explanation=(
                        f'Your risk tolerance ({risk_tol}/5) is much lower than the '
                        f'venture type requires ({venture_risk}/5).'
                    ),
                    recommendation=(
                        'Consider a lower-risk venture variant, a co-founder with higher '
                        'risk tolerance, or a lifestyle-business model that reduces exposure.'
                    ),
                    affected_actions=['high_commitment_pivots', 'major_financial_bets'],
                ))

        # -- Rule 2: Zero runway + paid development intent ----------------
        runway = float(r.get('financial_runway_months', 6))
        if runway < 1 and r.get('intend_paid_development'):
            found.append(Contradiction(
                type='RUNWAY_ACTION_MISMATCH',
                level=CONTRADICTION_LEVEL_HARD,
                dimension_a='financial_runway',
                dimension_b='intended_actions',
                explanation=(
                    'You have less than 1 month of financial runway, but plan to spend '
                    'on development. This combination is high-risk and unsustainable.'
                ),
                recommendation=(
                    'Secure financial stability first. Use the free path '
                    '(conversations, research, planning) until you have 3+ months of runway.'
                ),
                affected_actions=['paid_development', 'outsourcing', 'hiring'],
            ))

        # -- Rule 3: Mission = social impact + model = aggressive VC ------
        motivation = r.get('motivation_type', '')
        funding_model = r.get('funding_model_preference', '')
        venture_type = r.get('venture_type', '')

        if motivation == 'IMPACT' and venture_type in ('SOCIAL', 'NON_PROFIT'):
            if funding_model in ('AGGRESSIVE_VC', 'QUICK_EXIT', 'HIGH_GROWTH'):
                found.append(Contradiction(
                    type='MISSION_MODEL_MISMATCH',
                    level=CONTRADICTION_LEVEL_WARNING,
                    dimension_a='motivation_type',
                    dimension_b='funding_model_preference',
                    explanation=(
                        'Your stated mission is social impact, but your preferred funding model '
                        'is oriented toward rapid growth and exit. These can conflict ΓÇö VC investors '
                        'typically prioritise returns over mission.'
                    ),
                    recommendation=(
                        'Consider grant funding, impact investment, revenue-based financing, '
                        'or mission-aligned investors who accept patient capital.'
                    ),
                    affected_actions=[],
                ))

        # -- Rule 4: Escape motivation + zero evidence --------------------
        if motivation in ('ESCAPIST',) and not r.get('has_spoken_to_users') and not r.get('has_validated'):
            found.append(Contradiction(
                type='MOTIVATION_EVIDENCE_GAP',
                level=CONTRADICTION_LEVEL_WARNING,
                dimension_a='motivation_type',
                dimension_b='evidence_level',
                explanation=(
                    'Your primary motivation appears to be escaping your current situation. '
                    'Without any market evidence, ventures built primarily around escape '
                    'tend to have higher failure rates.'
                ),
                recommendation=(
                    'Before going further, speak to at least 3 potential customers. '
                    'This costs nothing and will give you much better signal.'
                ),
                affected_actions=[],
            ))

        # -- Rule 5: Time available < 5h + goal = full-time business ------
        hours = float(r.get('weekly_available_hours', 10))
        goal_type = r.get('venture_goal_type', '')

        if hours < 5 and goal_type in ('FULL_TIME_REPLACEMENT', 'SCALE_FAST', 'FULL_TIME'):
            found.append(Contradiction(
                type='CAPACITY_GOAL_MISMATCH',
                level=CONTRADICTION_LEVEL_WARNING,
                dimension_a='time_capacity',
                dimension_b='venture_goal_type',
                explanation=(
                    f'You have {hours:.0f} hours/week available, but your goal is to build '
                    f'a full-time business. Most ventures require 15-20+ hours/week to '
                    f'reach income-replacement level.'
                ),
                recommendation=(
                    'Either adjust the timeline expectations (this will take 2-3x longer), '
                    'or identify which commitments could be reduced to free up more time.'
                ),
                affected_actions=[],
            ))

        # -- Rule 6: Strong domain skills + "no-one has this problem" -----
        skill = int(r.get('domain_skill_level', 0))
        problem_validated = r.get('problem_real_for_others', True)

        if skill >= 4 and not problem_validated and r.get('idea_based_on_own_frustration'):
            found.append(Contradiction(
                type='EXPERT_BLIND_SPOT',
                level=CONTRADICTION_LEVEL_WARNING,
                dimension_a='skills_experience',
                dimension_b='market_validity',
                explanation=(
                    'Your domain expertise is high, which is great ΓÇö but experts sometimes '
                    'build solutions that only they need. Your frustration is a valid signal, '
                    'but it needs to be validated with people outside your level of expertise.'
                ),
                recommendation=(
                    'Interview 5-10 potential customers who are NOT experts in your domain. '
                    'Pay special attention to how they describe the problem.'
                ),
                affected_actions=[],
            ))

        # -- Rule 7: Paying customers + planning major pivot ---------------
        if r.get('paying_customers_exist') and r.get('planning_major_pivot'):
            found.append(Contradiction(
                type='TRACTION_PIVOT_TENSION',
                level=CONTRADICTION_LEVEL_WARNING,
                dimension_a='market_validity',
                dimension_b='intended_actions',
                explanation=(
                    'You already have paying customers, but plan a major pivot. '
                    'Pivoting away from what already works is a high-risk move that '
                    'deserves careful analysis first.'
                ),
                recommendation=(
                    'Before pivoting, document exactly why current customers pay you. '
                    'Interview at least 3 of them about the proposed change direction.'
                ),
                affected_actions=['major_pivot'],
            ))

        # -- Rule 8: Multi-founder unvested equal split --------------------
        cofounder_count = int(r.get('cofounder_count', 1) or 1)
        if cofounder_count > 1 and r.get('cofounder_vesting_agreed') is False and (
            r.get('equal_equity_split')
            or r.get('intend_to_incorporate')
            or r.get('intend_to_accept_investment')
        ):
            found.append(Contradiction(
                type='COFOUNDER_UNVESTED_EQUAL_SPLIT',
                level=CONTRADICTION_LEVEL_HARD,
                dimension_a='legal_employment',
                dimension_b='intended_actions',
                explanation=(
                    'You are incorporating or splitting equity among co-founders without '
                    'a 4-year reverse vesting schedule and 1-year cliff.'
                ),
                recommendation=(
                    'Adopt contribution-weighted equity allocation with a 48-month vesting '
                    'schedule and 12-month cliff before issuing shares.'
                ),
                affected_actions=['incorporate', 'accept_investment'],
            ))

        # -- Rule 9: Benefit-cliff exposure + incorporation/launch intent ---
        if r.get('benefit_cliff_risk') is True and (
            r.get('intend_to_incorporate')
            or r.get('intend_public_launch')
            or r.get('intend_to_quit_job')
        ):
            found.append(Contradiction(
                type='BENEFIT_CLIFF_UNHEDGED_INCORPORATION',
                level=CONTRADICTION_LEVEL_HARD,
                dimension_a='financial_readiness',
                dimension_b='intended_actions',
                explanation=(
                    'Forming an entity or invoicing while exposed to a statutory benefit cliff '
                    'can unexpectedly terminate housing, unemployment, or healthcare support.'
                ),
                recommendation=(
                    'Confirm startup exemption rules with an official benefits counselor '
                    'and build an emergency cash buffer before incorporating.'
                ),
                affected_actions=['incorporate', 'public_launch', 'quit_job'],
            ))

        # -- Rule 10: Status/visibility avoidance + outbound B2B goal ------
        if r.get('status_avoidance') is True and goal_type in (
            'FULL_TIME_REPLACEMENT', 'SCALE_FAST', 'FULL_TIME', 'B2B_SALES',
        ):
            found.append(Contradiction(
                type='OUTBOUND_SALES_VISIBILITY_AVOIDANCE',
                level=CONTRADICTION_LEVEL_SOFT,
                dimension_a='communication',
                dimension_b='venture_goal_type',
                explanation=(
                    'Your venture model requires proactive customer selling, yet you flagged '
                    'hesitation around public visibility or direct rejection.'
                ),
                recommendation=(
                    'Run 5 structured low-stakes 1-on-1 discovery asks with warm contacts '
                    'or partner with a commercially active co-founder.'
                ),
                affected_actions=['outbound_sales'],
            ))

        # -- Rule 11: Bottom-up vs Top-down TAM >= SAM >= SOM contradiction --
        tam = _dec_or_none(r.get('tam_eur'))
        sam = _dec_or_none(r.get('sam_eur'))
        som = _dec_or_none(r.get('som_eur'))
        reach = _dec_or_none(r.get('reachable_accounts'))
        conv_pct = _dec_or_none(r.get('conversion_rate_pct'))
        conv_ratio = _dec_or_none(r.get('conversion_rate'))
        acv = _dec_or_none(r.get('acv_eur'))
        with localcontext() as ctx:
            ctx.prec = 28
            conv = (
                (conv_pct / Decimal('100'))
                if (conv_pct is not None and Decimal('0') <= conv_pct <= Decimal('100'))
                else (conv_ratio if (conv_ratio is not None and Decimal('0') <= conv_ratio <= Decimal('1')) else None)
            )
            if (tam is not None and sam is not None and sam > tam) or (
                sam is not None and som is not None and som > sam
            ) or (tam is not None and som is not None and som > tam):
                found.append(Contradiction(
                    type='TAM_SAM_SOM_HIERARCHY_CONTRADICTION',
                    level=CONTRADICTION_LEVEL_HARD,
                    dimension_a='market_sizing',
                    dimension_b='economic_model',
                    explanation=(
                        'Market sizing violates the strict TAM >= SAM >= SOM containment rule.'
                    ),
                    recommendation=(
                        'Ensure SAM is a reachable subset of TAM and SOM is a realistic capture subset of SAM.'
                    ),
                    affected_actions=['market_sizing', 'investor_export'],
                ))
            if reach is not None and conv is not None and acv is not None and som is not None and som > 0:
                bu_som = reach * conv * acv
                if bu_som > 0:
                    div_ratio = max(som, bu_som) / min(som, bu_som)
                    if div_ratio > Decimal('3'):
                        found.append(Contradiction(
                            type='BOTTOM_UP_TOP_DOWN_SOM_DIVERGENCE',
                            level=CONTRADICTION_LEVEL_HARD if div_ratio > Decimal('5') else CONTRADICTION_LEVEL_SOFT,
                            dimension_a='market_sizing',
                            dimension_b='sales_operations',
                            explanation=(
                                f'Stated SOM (€{som:,.0f}) diverges by {div_ratio:.1f}x from bottom-up '
                                f'capacity (€{bu_som:,.0f} = reachable accounts × conversion × ACV).'
                            ),
                            recommendation=(
                                'Reconcile your top-down SOM claim with your reachable accounts, realistic conversion rate, and ACV.'
                            ),
                            affected_actions=['market_sizing', 'financial_model'],
                        ))

        # -- Rule 12: Weekly hours vs outbound / delivery capacity math -----
        outbound_touches = _dec_or_none(r.get('planned_weekly_outbound_count'))
        hours_per_touch = _dec_or_none(r.get('hours_per_outbound_touch')) or Decimal('0.25')
        avail_hours = _dec_or_none(r.get('weekly_available_hours'))
        if outbound_touches is not None and outbound_touches > 0 and avail_hours is not None:
            with localcontext() as ctx:
                ctx.prec = 28
                req_hours = outbound_touches * hours_per_touch
                if avail_hours <= 0 or req_hours > avail_hours:
                    over_hard = avail_hours <= 0 or (req_hours / avail_hours) > Decimal('1.5')
                    found.append(Contradiction(
                        type='OUTBOUND_CAPACITY_MATH_MISMATCH',
                        level=CONTRADICTION_LEVEL_HARD if over_hard else CONTRADICTION_LEVEL_SOFT,
                        dimension_a='time_capacity',
                        dimension_b='sales_operations',
                        explanation=(
                            f'Planned outbound activity requires {req_hours:.1f} hrs/wk, exceeding '
                            f'your {avail_hours:.1f} available weekly hours.'
                        ),
                        recommendation=(
                            'Lower weekly outreach volume, streamline preparation time, or free up dedicated founder hours.'
                        ),
                        affected_actions=['outbound_sales'],
                    ))

        # -- Rule 13: Negative contribution margin / unsustainable LTV:CAC --
        price_unit = _dec_or_none(r.get('price_per_unit'))
        var_unit = _dec_or_none(r.get('variable_cost_per_unit'))
        if price_unit is not None and var_unit is not None and price_unit <= var_unit:
            found.append(Contradiction(
                type='NON_POSITIVE_CONTRIBUTION_MARGIN',
                level=CONTRADICTION_LEVEL_HARD,
                dimension_a='economic_model',
                dimension_b='growth_intent',
                explanation=(
                    'Unit price does not exceed variable cost per unit, so scaling sales increases losses.'
                ),
                recommendation=(
                    'Raise unit price or reduce variable fulfilment/transaction costs before scaling volume.'
                ),
                affected_actions=['paid_acquisition', 'scaling'],
            ))

        # -- Rule 14: Stichting / ANBI governance & zero-dividend rule ------
        entity_track = str(r.get('entity_track') or '').upper()
        legal_form = str(r.get('legal_form') or '').lower()
        is_stichting = entity_track == 'STICHTING' or legal_form in ('stichting', 'stichting_anbi')
        if is_stichting and (
            r.get('distributes_dividends') is True
            or r.get('has_equity_shareholders') is True
            or r.get('equal_equity_split') is True
        ):
            found.append(Contradiction(
                type='STICHTING_EQUITY_DIVIDEND_CONTRADICTION',
                level=CONTRADICTION_LEVEL_HARD,
                dimension_a='legal_employment',
                dimension_b='ownership_rights',
                explanation=(
                    'A Dutch Stichting has no shareholders and is legally prohibited from distributing '
                    'profits or dividends under Art. 2:285(3) BW.'
                ),
                recommendation=(
                    'Remove equity/dividend clauses or switch entity track to BV if investor equity returns are required.'
                ),
                affected_actions=['incorporate', 'accept_investment'],
            ))

        max_level = max((c.level for c in found), default=0)
        has_blocking = any(c.level >= CONTRADICTION_LEVEL_HARD for c in found)

        if not found:
            summary = 'No significant contradictions detected.'
        elif has_blocking:
            summary = (
                f'{len(found)} contradiction(s) detected, including {sum(1 for c in found if c.level >= 4)} '
                f'that require resolution before you can continue.'
            )
        else:
            summary = (
                f'{len(found)} potential inconsistency(ies) noted. '
                f'These are worth reflecting on ΓÇö they do not block your progress.'
            )

        return ContradictionResult(
            contradictions=found,
            max_level=max_level,
            has_blocking_contradiction=has_blocking,
            summary=summary,
        )
