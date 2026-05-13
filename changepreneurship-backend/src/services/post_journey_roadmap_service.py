"""
PostJourneyRoadmapService — Step 2
====================================
Generates a mode-specific 30/60/90-day roadmap from venture state,
Phase 7 report, and founder matrix.

Every roadmap item has:
  - id, period, title, why, source, success_metric, creates_action_type,
    requires_approval, linked_artifacts, risk_reduced

CEO §2.4: "The user knows the next 30, 60, and 90 days of work."
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# ── Roadmap templates per mode ────────────────────────────────────────────────
# Each item: period in ('0_30', '31_60', '61_90')
_ROADMAPS: Dict[str, List[Dict[str, Any]]] = {

    'operations': [
        # 0-30
        {
            'id': 'ops_30_1', 'period': '0_30',
            'title': 'Document the end-to-end delivery workflow',
            'why': 'Manual delivery without documentation creates single points of failure and prevents delegation.',
            'source': ['phase7_report.operational_lessons', 'founder_matrix.routing_modifiers'],
            'success_metric': 'Delivery workflow written, reviewed, and no critical gaps remaining.',
            'creates_action_type': 'DOCUMENT_OPERATING_PROCEDURES',
            'requires_approval': True,
            'linked_artifacts': ['business_prototype_test_report', 'venture_environment'],
            'risk_reduced': 'delivery_failure',
        },
        {
            'id': 'ops_30_2', 'period': '0_30',
            'title': 'Define 3 measurable operational KPIs',
            'why': 'Without metrics, you cannot detect operational drift before it becomes a crisis.',
            'source': ['phase7_report.scale_readiness'],
            'success_metric': 'KPIs defined, baseline measured, monitoring rhythm set.',
            'creates_action_type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
            'requires_approval': False,
            'linked_artifacts': ['business_prototype_test_report'],
            'risk_reduced': 'operational_drift',
        },
        {
            'id': 'ops_30_3', 'period': '0_30',
            'title': 'Identify the first task to automate or delegate',
            'why': 'Founders are the operational bottleneck in most early ventures. One delegation removes the highest-friction constraint.',
            'source': ['founder_matrix.time_capacity', 'founder_matrix.skills_experience'],
            'success_metric': 'One task automated, outsourced, or handed to a specific person.',
            'creates_action_type': 'DOCUMENT_OPERATING_PROCEDURES',
            'requires_approval': False,
            'linked_artifacts': ['venture_environment'],
            'risk_reduced': 'founder_bottleneck',
        },
        # 31-60
        {
            'id': 'ops_60_1', 'period': '31_60',
            'title': 'Run a delivery retrospective with real customer evidence',
            'why': 'Without structured review, operational problems compound invisibly.',
            'source': ['phase7_report.what_broke', 'evidence_ledger.direct_count'],
            'success_metric': 'Retrospective completed; 3+ actionable fixes identified and assigned.',
            'creates_action_type': 'RECORD_OUTCOME',
            'requires_approval': False,
            'linked_artifacts': ['business_prototype_test_report'],
            'risk_reduced': 'operational_blindspot',
        },
        {
            'id': 'ops_60_2', 'period': '31_60',
            'title': 'Set up a weekly operating check-in rhythm',
            'why': 'Consistent accountability catches problems early and keeps momentum.',
            'source': ['founder_matrix.operational_discipline'],
            'success_metric': 'Weekly check-in template created; first 4 check-ins scheduled.',
            'creates_action_type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
            'requires_approval': False,
            'linked_artifacts': [],
            'risk_reduced': 'accountability_gap',
        },
        # 61-90
        {
            'id': 'ops_90_1', 'period': '61_90',
            'title': 'Evaluate growth readiness based on operational stability',
            'why': 'After 60 days of structured operations, you can make an evidence-based decision about growth timing.',
            'source': ['phase7_report.scale_readiness', 'founder_matrix.financial_readiness'],
            'success_metric': 'Readiness assessment completed; next mode decision made with evidence.',
            'creates_action_type': 'APPROVE_OPERATING_MODE',
            'requires_approval': True,
            'linked_artifacts': ['business_prototype_test_report', 'business_pillars_blueprint'],
            'risk_reduced': 'premature_scaling',
        },
    ],

    'funding': [
        {
            'id': 'fund_30_1', 'period': '0_30',
            'title': 'Complete funding readiness review',
            'why': 'Approaching investors without a readiness check increases rejection risk and wastes credibility.',
            'source': ['phase7_report.scale_readiness', 'deliverables.phase_4'],
            'success_metric': 'Readiness checklist completed; key gaps identified and prioritised.',
            'creates_action_type': 'REVIEW_FUNDING_READINESS',
            'requires_approval': False,
            'linked_artifacts': ['business_pillars_blueprint', 'market_validity_report'],
            'risk_reduced': 'premature_funding_outreach',
        },
        {
            'id': 'fund_30_2', 'period': '0_30',
            'title': 'Prepare a one-page venture summary for external review',
            'why': 'A crisp one-pager forces clarity and creates the foundation for all external materials.',
            'source': ['venture_record', 'phase7_report.insights'],
            'success_metric': 'One-pager reviewed by mentor or advisor; no critical clarity gaps.',
            'creates_action_type': 'GENERATE_EXPORT_PACKAGE',
            'requires_approval': True,
            'linked_artifacts': ['venture_snapshot', 'business_pillars_blueprint'],
            'risk_reduced': 'unclear_pitch',
        },
        {
            'id': 'fund_60_1', 'period': '31_60',
            'title': 'Build target list of 10 relevant funding sources',
            'why': 'Funding outreach without a targeted list leads to generic, low-conversion pitches.',
            'source': ['phase7_report.decision'],
            'success_metric': '10 specific funding sources researched; approach strategy defined for each.',
            'creates_action_type': 'PREPARE_MENTOR_OUTREACH',
            'requires_approval': False,
            'linked_artifacts': [],
            'risk_reduced': 'scattershot_funding_approach',
        },
        {
            'id': 'fund_60_2', 'period': '31_60',
            'title': 'Get mentor review of pitch materials',
            'why': 'An experienced reviewer catches weaknesses before funders do.',
            'source': ['founder_matrix.network_mentorship'],
            'success_metric': 'Mentor review completed; pitch materials revised based on feedback.',
            'creates_action_type': 'PREPARE_MENTOR_OUTREACH',
            'requires_approval': False,
            'linked_artifacts': ['venture_snapshot'],
            'risk_reduced': 'unreviewed_pitch',
        },
        {
            'id': 'fund_90_1', 'period': '61_90',
            'title': 'Initiate first funding conversation',
            'why': 'After preparation, real feedback from funders is the only way to validate the pitch.',
            'source': ['phase7_report.scale_score'],
            'success_metric': 'At least one funding conversation initiated; feedback captured.',
            'creates_action_type': 'PREPARE_MENTOR_OUTREACH',
            'requires_approval': True,
            'linked_artifacts': ['venture_snapshot', 'market_validity_report'],
            'risk_reduced': 'funding_delay',
        },
    ],

    'optimization': [
        {
            'id': 'opt_30_1', 'period': '0_30',
            'title': 'Audit the top operational bottleneck identified in Phase 7',
            'why': 'Phase 7 identified specific operational issues. Fixing the highest-impact one first creates immediate improvement.',
            'source': ['phase7_report.what_broke', 'phase7_report.operational_lessons'],
            'success_metric': 'Bottleneck identified, root cause clear, fix plan in place.',
            'creates_action_type': 'DOCUMENT_OPERATING_PROCEDURES',
            'requires_approval': True,
            'linked_artifacts': ['business_prototype_test_report', 'venture_environment'],
            'risk_reduced': 'operational_failure',
        },
        {
            'id': 'opt_30_2', 'period': '0_30',
            'title': 'Review pricing logic and margin',
            'why': 'Pricing problems compound over time. Early correction is cheaper than post-scale correction.',
            'source': ['phase7_report.decision', 'business_pillars_blueprint'],
            'success_metric': 'Pricing model reviewed; margin calculated; adjustment decision made.',
            'creates_action_type': 'DOCUMENT_OPERATING_PROCEDURES',
            'requires_approval': False,
            'linked_artifacts': ['business_pillars_blueprint'],
            'risk_reduced': 'pricing_erosion',
        },
        {
            'id': 'opt_60_1', 'period': '31_60',
            'title': 'Run 3 customer interviews on specific operational pain points',
            'why': 'Phase 7 identified customer-side friction. Direct evidence is needed before redesigning delivery.',
            'source': ['phase7_report.what_broke', 'evidence_ledger'],
            'success_metric': '3 customer interviews completed; patterns documented.',
            'creates_action_type': 'RECORD_OUTCOME',
            'requires_approval': False,
            'linked_artifacts': ['market_validity_report'],
            'risk_reduced': 'building_wrong_fix',
        },
        {
            'id': 'opt_90_1', 'period': '61_90',
            'title': 'Evaluate whether operations are stable enough for growth',
            'why': 'After fixes, the question becomes: is the venture now ready for the next mode?',
            'source': ['phase7_report.scale_readiness'],
            'success_metric': 'Mode re-evaluation complete; decision made with evidence.',
            'creates_action_type': 'APPROVE_OPERATING_MODE',
            'requires_approval': True,
            'linked_artifacts': ['business_prototype_test_report'],
            'risk_reduced': 'premature_mode_change',
        },
    ],

    'growth': [
        {
            'id': 'growth_30_1', 'period': '0_30',
            'title': 'Define 3 customer acquisition experiments',
            'why': 'Growth without structured experiments wastes resources on untested channels.',
            'source': ['phase7_report.traction_evidence', 'evidence_ledger.direct_count'],
            'success_metric': '3 acquisition experiments designed with hypothesis, metric, and timeline.',
            'creates_action_type': 'RECORD_OUTCOME',
            'requires_approval': False,
            'linked_artifacts': ['market_validity_report', 'business_prototype_test_report'],
            'risk_reduced': 'growth_without_learning',
        },
        {
            'id': 'growth_60_1', 'period': '31_60',
            'title': 'Run the highest-confidence acquisition experiment',
            'why': 'Real-world test produces evidence that no internal planning can replace.',
            'source': ['phase7_report.what_worked'],
            'success_metric': 'Experiment run; conversion rate or lead volume measured.',
            'creates_action_type': 'RECORD_OUTCOME',
            'requires_approval': True,
            'linked_artifacts': ['market_validity_report'],
            'risk_reduced': 'channel_uncertainty',
        },
        {
            'id': 'growth_90_1', 'period': '61_90',
            'title': 'Evaluate which acquisition channel to double down on',
            'why': 'Focus beats breadth. After 60 days of tests, the evidence should indicate a priority channel.',
            'source': ['evidence_ledger', 'phase7_report.insights'],
            'success_metric': 'One channel selected; resources allocated; next 90-day growth plan updated.',
            'creates_action_type': 'APPROVE_OPERATING_MODE',
            'requires_approval': True,
            'linked_artifacts': ['business_prototype_test_report'],
            'risk_reduced': 'resource_dilution',
        },
    ],

    'accountability': [
        {
            'id': 'acc_30_1', 'period': '0_30',
            'title': 'Resolve the active blocker',
            'why': 'No meaningful operating action can be taken safely while the blocker is active.',
            'source': ['blockers'],
            'success_metric': 'Blocker resolved; venture state refreshed; no hard-stop conditions.',
            'creates_action_type': 'RESOLVE_BLOCKER',
            'requires_approval': False,
            'linked_artifacts': [],
            'risk_reduced': 'unsafe_progression',
        },
        {
            'id': 'acc_60_1', 'period': '31_60',
            'title': 'Re-assess founder readiness after stabilisation',
            'why': 'Blocker resolution may have changed the founder situation significantly.',
            'source': ['phase_gates.self_discovery'],
            'success_metric': 'Phase 1 re-assessment complete; readiness profile updated.',
            'creates_action_type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
            'requires_approval': False,
            'linked_artifacts': ['founder_readiness_profile'],
            'risk_reduced': 'stale_readiness_signal',
        },
        {
            'id': 'acc_90_1', 'period': '61_90',
            'title': 'Choose operating mode based on stabilised state',
            'why': 'After stabilisation, the venture needs a forward operating plan.',
            'source': ['venture_state'],
            'success_metric': 'Operating mode selected; 90-day plan approved.',
            'creates_action_type': 'APPROVE_OPERATING_MODE',
            'requires_approval': True,
            'linked_artifacts': [],
            'risk_reduced': 'aimless_continuation',
        },
    ],

    'new_venture': [
        {
            'id': 'pivot_30_1', 'period': '0_30',
            'title': 'Write a pivot hypothesis based on Phase 7 learnings',
            'why': 'Pivoting without a clear hypothesis re-enters the same failure cycle.',
            'source': ['phase7_report.what_broke', 'phase7_report.what_must_change'],
            'success_metric': 'Pivot hypothesis written: new problem, new customer, revised value proposition.',
            'creates_action_type': 'DEFINE_PIVOT_HYPOTHESIS',
            'requires_approval': False,
            'linked_artifacts': ['business_prototype_test_report', 'market_validity_report'],
            'risk_reduced': 'repeating_failed_pattern',
        },
        {
            'id': 'pivot_60_1', 'period': '31_60',
            'title': 'Validate pivot hypothesis with 5 customer conversations',
            'why': 'The pivot direction must be tested before rebuilding the venture structure.',
            'source': ['evidence_ledger'],
            'success_metric': '5 conversations completed; pivot direction confirmed or revised.',
            'creates_action_type': 'RECORD_OUTCOME',
            'requires_approval': False,
            'linked_artifacts': ['market_validity_report'],
            'risk_reduced': 'pivot_without_evidence',
        },
        {
            'id': 'pivot_90_1', 'period': '61_90',
            'title': 'Re-enter Phase 2 with revised venture hypothesis',
            'why': 'After validation, the pivot is ready to become a structured venture.',
            'source': ['phase_gates', 'evidence_ledger'],
            'success_metric': 'Phase 2 re-entered with a revised, evidence-supported hypothesis.',
            'creates_action_type': 'APPROVE_OPERATING_MODE',
            'requires_approval': True,
            'linked_artifacts': ['venture_record'],
            'risk_reduced': 'stalled_pivot',
        },
    ],
}


class PostJourneyRoadmapService:
    """
    Generates a mode-specific 30/60/90-day roadmap from post-journey decision.
    """

    def build(
        self,
        user_id: int,
        mode_id: str,
        state: Optional[Dict[str, Any]] = None,
        phase7_report: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Returns full roadmap dict with days_0_30, days_31_60, days_61_90.
        Never raises.
        """
        try:
            return self._build(user_id, mode_id, state, phase7_report)
        except Exception:
            logger.exception('[PostJourneyRoadmap] build failed for user_id=%d', user_id)
            return self._empty_roadmap(mode_id)

    # -------------------------------------------------------------------------

    def _build(
        self,
        user_id: int,
        mode_id: str,
        state: Optional[Dict[str, Any]],
        phase7_report: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        template_key = mode_id if mode_id in _ROADMAPS else 'operations'
        items = list(_ROADMAPS[template_key])

        # Personalise items from context signals
        if state:
            items = self._personalise(items, state, phase7_report)

        days_0_30  = [i for i in items if i['period'] == '0_30']
        days_31_60 = [i for i in items if i['period'] == '31_60']
        days_61_90 = [i for i in items if i['period'] == '61_90']

        return {
            'mode_id': mode_id,
            'generated_for': 'post_journey',
            'days_0_30':   days_0_30,
            'days_31_60':  days_31_60,
            'days_61_90':  days_61_90,
            'total_items': len(items),
            'source_version': 'post_journey_roadmap_v1',
        }

    def _personalise(
        self,
        items: List[Dict[str, Any]],
        state: Dict[str, Any],
        phase7_report: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Light personalisation: inject normalized Phase 7 specifics where available."""
        if not phase7_report:
            return items
        what_broke = self._first_text(
            phase7_report.get('what_broke')
            or (phase7_report.get('result_data') or {}).get('what_broke')
        )
        what_worked = self._first_text(
            phase7_report.get('what_worked')
            or (phase7_report.get('result_data') or {}).get('what_worked')
        )
        what_must_change = self._first_text(
            phase7_report.get('what_must_change')
            or (phase7_report.get('result_data') or {}).get('what_must_change')
        )
        personalised = []
        for item in items:
            entry = dict(item)
            if what_broke and 'what_broke' in str(item.get('source', [])):
                entry['why'] = entry['why'] + f' Phase 7 finding: "{str(what_broke)[:120]}"'
            if what_worked and 'what_worked' in str(item.get('source', [])):
                entry['why'] = entry['why'] + f' Build on: "{str(what_worked)[:120]}"'
            if what_must_change and 'what_must_change' in str(item.get('source', [])):
                entry['why'] = entry['why'] + f' Required change: "{str(what_must_change)[:120]}"'
            personalised.append(entry)
        return personalised

    @staticmethod
    def _first_text(value: Any) -> str:
        if value is None:
            return ''
        if isinstance(value, list):
            return str(value[0]) if value else ''
        if isinstance(value, tuple):
            return str(value[0]) if value else ''
        return str(value)

    @staticmethod
    def _empty_roadmap(mode_id: str) -> Dict[str, Any]:
        return {
            'mode_id': mode_id,
            'generated_for': 'post_journey',
            'days_0_30': [],
            'days_31_60': [],
            'days_61_90': [],
            'total_items': 0,
            'source_version': 'post_journey_roadmap_v1',
            'error': 'roadmap_generation_failed',
        }
