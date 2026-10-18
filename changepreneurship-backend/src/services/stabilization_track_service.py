"""
StabilizationTrackService — TASK-09
=====================================
Generates a concrete stabilization plan for users with HARD_BLOCK / HARD_STOP
from Phase 1. CEO §2.3 / §3.4: "Underprepared users need a preparation track —
do not crush their ambition, redirect it."

Plan types:
  INCOME_RESTORATION  — no income detected
  DEBT_OVERVIEW       — high debt / no runway
  RUNWAY_PLANNING     — low savings but not zero
  TIME_RESTORATION    — no available time
  BURNOUT_RECOVERY    — burnout signal detected
  IDEA_CLARIFICATION  — problem or target-user definition needs rework
  MARKET_VALIDATION   — direct customer evidence is missing or weak
  MENTOR_ADVISOR      — relevant support or expertise gap
  FOUNDER_IDEA_FIT_REWORK — venture demands do not fit the founder yet
  ACCOUNTABILITY_RESET — follow-through needs a smaller, reviewable cadence

Each task:
  title, why_it_matters, concrete_steps, estimated_weeks, unlock_condition
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

# ── Task templates per blocker type ──────────────────────────────────────────

_PLANS: Dict[str, List[Dict[str, Any]]] = {
    'INCOME_RESTORATION': [
        {
            'id': 'ir_1',
            'title': 'Audit your current income and expenses',
            'why_it_matters': (
                'You cannot make confident venture decisions without knowing '
                'your actual financial baseline. Guessing leads to poor risk assessment.'
            ),
            'concrete_steps': [
                'List all income sources and monthly amounts (employment, freelance, benefits, support)',
                'List all fixed monthly expenses (rent, utilities, subscriptions, debt repayments)',
                'Calculate your monthly surplus or deficit',
                'Set a target: reach 3 months of expenses covered before advancing',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'Monthly surplus confirmed (income > expenses)',
        },
        {
            'id': 'ir_2',
            'title': 'Identify one short-term income option',
            'why_it_matters': (
                'A short-term income source reduces the financial pressure that '
                'distorts validation decisions. You need breathing room to think clearly.'
            ),
            'concrete_steps': [
                'Review your skills: what service could you offer in 2-4 weeks?',
                'Research 3 platforms (Upwork, Fiverr, local jobs) for your skill set',
                'Apply to at least 5 opportunities this week',
                'Aim for enough to cover basic expenses (not a career — just breathing room)',
            ],
            'estimated_weeks': 4,
            'unlock_condition': '3+ months runway from any combination of income sources',
        },
    ],
    'DEBT_OVERVIEW': [
        {
            'id': 'do_1',
            'title': 'Map all current debts and monthly obligations',
            'why_it_matters': (
                'Hidden debt creates invisible venture risk. '
                'You cannot assess how much venture pressure you can handle without a clear picture.'
            ),
            'concrete_steps': [
                'List all debts: credit cards, loans, family debts, overdue bills',
                'Note: minimum monthly payment, total balance, interest rate',
                'Calculate total monthly debt service (all minimums combined)',
                'Check if any debt has a default risk within 3 months',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'All debts mapped; no imminent default risk',
        },
        {
            'id': 'do_2',
            'title': 'Create a minimum debt stabilisation plan',
            'why_it_matters': (
                'A venture that compounds on top of active debt is a debt crisis waiting to happen. '
                'Stabilise first — building on a solid floor is not failure, it is strategy.'
            ),
            'concrete_steps': [
                'Contact lenders if any debt is at risk of default — early contact avoids penalties',
                'Prioritise highest-interest or highest-risk debt first',
                'Set a 60-day target: no new debt added; all minimums paid on time',
                'Only advance to venture-building once no debt is in arrears',
            ],
            'estimated_weeks': 8,
            'unlock_condition': 'No debt in arrears; monthly debt service manageable with income',
        },
    ],
    'RUNWAY_PLANNING': [
        {
            'id': 'rp_1',
            'title': 'Calculate your current venture runway',
            'why_it_matters': (
                'Runway determines how long you can validate before needing revenue. '
                'Founders who do not know their runway make decisions based on hope, not evidence.'
            ),
            'concrete_steps': [
                'Monthly basic living costs × 3 = minimum safe venture start threshold',
                'Current savings ÷ monthly costs = months of runway',
                'If < 3 months: extend runway before starting active venture work',
                'Identify one cost you can reduce (subscriptions, lifestyle, recurring expenses)',
            ],
            'estimated_weeks': 2,
            'unlock_condition': 'Calculated runway ≥ 3 months',
        },
        {
            'id': 'rp_2',
            'title': 'Build 3 months of venture runway',
            'why_it_matters': (
                'Three months is the minimum to complete Phase 1-3 validation without financial panic. '
                'Less than this and financial pressure will corrupt your validation decisions.'
            ),
            'concrete_steps': [
                'Set a specific savings target: monthly costs × 3 = target amount',
                'Open a dedicated account and label it "Venture Fund"',
                'Transfer a fixed amount monthly — even small amounts build the habit',
                'Do not start Phase 2+ until target is reached or employed income covers costs',
            ],
            'estimated_weeks': 12,
            'unlock_condition': 'Venture fund = 3 months of living costs',
        },
    ],
    'TIME_RESTORATION': [
        {
            'id': 'tr_1',
            'title': 'Audit your weekly time commitments',
            'why_it_matters': (
                'Venture-building with less than 5 hours/week produces no meaningful validation. '
                'You need to find real time, not wishful time.'
            ),
            'concrete_steps': [
                'Track your actual time for 1 week (not planned — actual)',
                'Identify the 3 biggest time consumers that are negotiable',
                'Find one commitment you can reduce or delegate',
                'Target: 5+ hours per week of protected venture time',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'At least 5 hours/week of consistent protected time',
        },
        {
            'id': 'tr_2',
            'title': 'Create a protected weekly venture block',
            'why_it_matters': (
                'Inconsistent sporadic effort produces zero learning. '
                'Even 5 hours/week is enough — but only if it is consistent.'
            ),
            'concrete_steps': [
                'Block specific time slots in your calendar (treat as unmovable meetings)',
                'Tell household members or flatmates your venture hours',
                'Start small: one 2-hour block and one 3-hour block per week minimum',
                'Protect these blocks for 4 consecutive weeks before proceeding',
            ],
            'estimated_weeks': 4,
            'unlock_condition': '4 weeks of 5+ hours/week completed without interruption',
        },
    ],
    'BURNOUT_RECOVERY': [
        {
            'id': 'br_1',
            'title': 'Acknowledge the burnout and pause active venture work',
            'why_it_matters': (
                'Burnout impairs decision-making and pattern recognition — '
                'the two most critical skills in Phase 1-3. Starting a venture in this state '
                'creates poor foundations that fail later under pressure.'
            ),
            'concrete_steps': [
                'Stop all non-essential commitments for 2 weeks',
                'Sleep 8 hours consistently for 14 days',
                'Do not make any major decisions (career, money, relationships) during this period',
                'Talk to someone you trust about what is causing the burnout',
            ],
            'estimated_weeks': 4,
            'unlock_condition': 'Self-assessed energy ≥ 7/10 for 2 consecutive weeks',
        },
        {
            'id': 'br_2',
            'title': 'Build a sustainable work rhythm before restarting',
            'why_it_matters': (
                'Returning to venture-building after burnout requires a different approach. '
                'Slow and consistent beats fast and fragile — especially at Phase 1.'
            ),
            'concrete_steps': [
                'Start with Phase 1 reflection only — no external commitments',
                'Maximum 5 hours/week for the first month back',
                'Check in with yourself weekly: is energy sustainable?',
                'Only increase hours if previous week felt manageable',
            ],
            'estimated_weeks': 8,
            'unlock_condition': 'Consistent 5 hours/week for 4 weeks without energy crash',
        },
    ],
    'IDEA_CLARIFICATION': [
        {
            'id': 'ic_1',
            'title': 'Describe one person and one important problem',
            'why_it_matters': (
                'Clear scope makes every later customer conversation more useful. '
                'A narrow starting point is a testable hypothesis, not a permanent limit.'
            ),
            'concrete_steps': [
                'Name one specific type of person who experiences the problem',
                'Describe when and how the problem occurs in their own context',
                'Separate what you observed from what you currently assume',
                'Write one sentence describing the problem without proposing a solution',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'A specific target user and problem statement are documented.',
        },
        {
            'id': 'ic_2',
            'title': 'Check the problem description with potential users',
            'why_it_matters': 'A problem is clearer when people outside the founding team recognize it in their own words.',
            'concrete_steps': [
                'Speak with three people who fit the target-user description',
                'Ask about their recent experience; do not pitch a solution first',
                'Record exact phrases, workarounds, and how often the problem occurs',
                'Revise the problem statement only where the conversations provide evidence',
            ],
            'estimated_weeks': 2,
            'unlock_condition': 'Three conversations are summarized and the problem statement reflects what was learned.',
        },
    ],
    'MARKET_VALIDATION': [
        {
            'id': 'mv_1',
            'title': 'Plan low-cost customer discovery',
            'why_it_matters': 'Market claims need evidence from intended customers, not only founder belief or desk research.',
            'concrete_steps': [
                'List the riskiest customer and demand assumptions',
                'Choose a small group of people who can speak from relevant experience',
                'Prepare neutral questions about current behavior and alternatives',
                'Set a no-spend limit for this discovery round',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'A small, low-cost discovery plan is ready to run.',
        },
        {
            'id': 'mv_2',
            'title': 'Collect and classify external demand signals',
            'why_it_matters': 'Separating opinion from behavior prevents enthusiasm from being mistaken for demand.',
            'concrete_steps': [
                'Complete at least five conversations with intended customers',
                'Record what each person currently does, spends, or has tried',
                'Separate direct observations from positive but non-committal opinions',
                'Update the market hypothesis and note evidence that would disprove it',
            ],
            'estimated_weeks': 2,
            'unlock_condition': 'Five conversations and their evidence strength are recorded for review.',
        },
    ],
    'MENTOR_ADVISOR': [
        {
            'id': 'ma_1',
            'title': 'Define the expertise gap before seeking support',
            'why_it_matters': 'A focused question makes it easier to find relevant support and keeps advice actionable.',
            'concrete_steps': [
                'Name the decision or skill gap that is currently slowing progress',
                'Describe what experience a useful mentor or advisor should have',
                'Prepare a short venture summary and one specific question',
                'Mark legal, financial, or regulated questions for a qualified professional',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'The support gap and the expertise required are clearly stated.',
        },
        {
            'id': 'ma_2',
            'title': 'Request one bounded feedback conversation',
            'why_it_matters': 'A time-limited conversation can test assumptions without creating dependency on a single advisor.',
            'concrete_steps': [
                'Identify three potential contacts through existing networks or relevant communities',
                'Send a respectful, specific request for a short conversation',
                'Ask for feedback on one decision rather than general approval',
                'Record advice as input to evaluate, not as evidence that customers want the venture',
            ],
            'estimated_weeks': 3,
            'unlock_condition': 'One relevant feedback conversation is summarized with follow-up questions.',
        },
    ],
    'FOUNDER_IDEA_FIT_REWORK': [
        {
            'id': 'ff_1',
            'title': 'Map venture demands against your current capacity',
            'why_it_matters': 'A workable venture path should fit the founder’s current skills, time, resources, and constraints.',
            'concrete_steps': [
                'List the three most important activities the venture currently requires',
                'Mark which activities you can do confidently and which need support',
                'Compare required hours and risk with your current capacity and commitments',
                'Identify one demand that can be reduced, delayed, learned, or supported',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'A documented fit-and-gap map identifies a feasible next step.',
        },
        {
            'id': 'ff_2',
            'title': 'Run a smaller fit experiment',
            'why_it_matters': 'A bounded experiment tests whether the current venture direction is sustainable before larger commitments.',
            'concrete_steps': [
                'Choose one low-risk venture task that fits your available time',
                'Set a clear timebox and a stop condition before starting',
                'Complete the task without taking on debt, hiring, or paid development',
                'Review energy, learning, and skill gaps before choosing the next experiment',
            ],
            'estimated_weeks': 2,
            'unlock_condition': 'One bounded experiment is reviewed against the founder’s capacity and learning goals.',
        },
    ],
    'ACCOUNTABILITY_RESET': [
        {
            'id': 'ar_1',
            'title': 'Choose one small commitment for the next week',
            'why_it_matters': 'A manageable commitment creates a reliable feedback loop without adding pressure or shame.',
            'concrete_steps': [
                'Choose one task that can be completed in under two hours',
                'Write down what “done” means and when you will review it',
                'Remove or defer one competing task if the week is already full',
                'Tell a trusted person or use a private reminder if accountability support helps',
            ],
            'estimated_weeks': 1,
            'unlock_condition': 'One small task is completed or consciously renegotiated by its review date.',
        },
        {
            'id': 'ar_2',
            'title': 'Review the obstacle and reset the cadence',
            'why_it_matters': 'Missed commitments often reveal a scope, timing, or support problem; they are information, not a character judgment.',
            'concrete_steps': [
                'Review what helped or prevented completion without self-blame',
                'Reduce the next task until it fits the time actually available',
                'Set a weekly check-in and keep no more than one active venture commitment',
                'Seek additional support if wellbeing or urgent life demands are the real constraint',
            ],
            'estimated_weeks': 2,
            'unlock_condition': 'A realistic weekly cadence is agreed and followed for two review cycles.',
        },
    ],
}


class StabilizationTrackService:
    """
    Generates a personalised stabilization plan based on Phase 1 blockers.
    """

    def build_plan(
        self,
        blockers: List[Dict[str, Any]],
        result_dimensions: Dict[str, Any] = None,
    ) -> Dict[str, Any]:
        """
        Return a full stabilization plan with tasks and metadata.

        Args:
            blockers: list of active blocker dicts from Phase1RuleEngine
            result_dimensions: optional dimension scores from Phase1RuleEngine
        """
        try:
            return self._build(blockers, result_dimensions or {})
        except Exception as exc:
            logger.error(
                '[StabilizationTrack] build_plan failed error_type=%s',
                type(exc).__name__,
            )
            return self._empty_plan()

    # -------------------------------------------------------------------------

    def _build(
        self,
        blockers: List[Dict[str, Any]],
        dimensions: Dict[str, Any],
    ) -> Dict[str, Any]:
        detected_types = self._detect_plan_types(blockers, dimensions)
        tasks = []
        for plan_type in detected_types:
            tasks.extend(_PLANS.get(plan_type, []))

        # Deduplicate by task id
        seen = set()
        unique_tasks = []
        for t in tasks:
            if t['id'] not in seen:
                seen.add(t['id'])
                unique_tasks.append(t)

        total_weeks = max((t['estimated_weeks'] for t in unique_tasks), default=4)

        return {
            'plan_types': detected_types,
            'total_tasks': len(unique_tasks),
            'estimated_weeks': total_weeks,
            'tasks': unique_tasks,
            'intro_message': self._intro_message(detected_types),
            'unlock_summary': 'Complete all tasks and re-run your Phase 1 assessment to continue.',
        }

    def _detect_plan_types(
        self,
        blockers: List[Dict[str, Any]],
        dimensions: Dict[str, Any],
    ) -> List[str]:
        types = []
        blocker_codes = set(b.get('code', '') for b in blockers)
        blocker_text = ' '.join(
            ' '.join(str(b.get(key, '')) for key in ('message', 'reason', 'code', 'type', 'dimension')).lower()
            for b in blockers if isinstance(b, dict)
        )

        def score_for(dimension: str, default: int = 100) -> int:
            value = (dimensions.get(dimension) or {}).get('score')
            return value if isinstance(value, (int, float)) and not isinstance(value, bool) else default

        financial_score = score_for('financial')
        time_score = score_for('time_capacity')
        stability_score = score_for('personal_stability')

        if financial_score < 30 or any(
            kw in blocker_text for kw in ('no income', 'zero income', 'no revenue', 'no salary')
        ):
            types.append('INCOME_RESTORATION')
        elif financial_score < 50 or any(
            kw in blocker_text for kw in ('debt', 'arrears', 'loan', 'credit')
        ):
            types.append('DEBT_OVERVIEW')
        elif financial_score < 70 or any(
            kw in blocker_text for kw in ('runway', 'savings', 'financial', 'months')
        ):
            types.append('RUNWAY_PLANNING')

        if time_score < 30 or any(
            kw in blocker_text for kw in ('no time', 'zero hours', 'no capacity')
        ):
            types.append('TIME_RESTORATION')

        if stability_score < 30 or any(
            kw in blocker_text for kw in ('burnout', 'burnt out', 'exhausted', 'overwhelmed')
        ):
            types.append('BURNOUT_RECOVERY')

        idea_score = score_for('idea_clarity')
        founder_idea_fit_score = score_for('founder_idea_fit')
        market_score = score_for('market_validity')
        mentor_score = score_for('network_mentorship')

        blocker_dimensions = {
            str(blocker.get('dimension', '')).lower()
            for blocker in blockers if isinstance(blocker, dict)
        }
        if idea_score < 60 or 'idea_clarity' in blocker_dimensions or any(
            phrase in blocker_text for phrase in ('unclear problem', 'target user', 'idea clarity')
        ):
            types.append('IDEA_CLARIFICATION')

        if market_score < 60 or 'market_validity' in blocker_dimensions or any(
            phrase in blocker_text for phrase in ('market validation', 'customer discovery', 'market demand')
        ):
            types.append('MARKET_VALIDATION')

        if mentor_score < 60 or 'network_mentorship' in blocker_dimensions or any(
            phrase in blocker_text for phrase in ('mentor', 'advisor', 'network support')
        ):
            types.append('MENTOR_ADVISOR')

        if founder_idea_fit_score < 60 or 'founder_idea_fit' in blocker_dimensions or any(
            phrase in blocker_text for phrase in ('founder-idea fit', 'founder idea fit')
        ):
            types.append('FOUNDER_IDEA_FIT_REWORK')

        if any(
            phrase in blocker_text for phrase in (
                'accountability', 'missed commitment', 'follow-through',
                'follow through', 'inactivity',
            )
        ):
            types.append('ACCOUNTABILITY_RESET')

        # Default: if no specific type detected, use RUNWAY_PLANNING as a generic start
        if not types:
            types.append('RUNWAY_PLANNING')

        return types

    def _intro_message(self, plan_types: List[str]) -> str:
        if 'BURNOUT_RECOVERY' in plan_types:
            return (
                'You are not rejected — you are being redirected to build on a stable foundation. '
                'Rest and recovery are venture-building prerequisites, not detours.'
            )
        if 'INCOME_RESTORATION' in plan_types:
            return (
                'Your venture ambition is valid. Right now, the highest-leverage action is not '
                'building your idea — it is securing the financial stability that lets you validate '
                'without distorting your decisions. These tasks are your real Phase 0.'
            )
        return (
            'You are not rejected — you are being redirected. The tasks below address '
            'the specific constraints that currently limit your venture-building capacity. '
            'Complete them, then re-run Phase 1 to proceed.'
        )

    def _empty_plan(self) -> Dict[str, Any]:
        return {
            'plan_types': ['RUNWAY_PLANNING'],
            'total_tasks': 2,
            'estimated_weeks': 12,
            'tasks': _PLANS['RUNWAY_PLANNING'],
            'intro_message': (
                'Complete the tasks below to stabilise your foundation, '
                'then re-run your Phase 1 assessment.'
            ),
            'unlock_summary': 'Complete all tasks and re-run your Phase 1 assessment to continue.',
        }
