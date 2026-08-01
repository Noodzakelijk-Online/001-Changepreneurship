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
            (b.get('message', '') + ' ' + b.get('code', '')).lower()
            for b in blockers
        )

        financial_score = (dimensions.get('financial') or {}).get('score', 100)
        time_score = (dimensions.get('time_capacity') or {}).get('score', 100)
        stability_score = (dimensions.get('personal_stability') or {}).get('score', 100)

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
