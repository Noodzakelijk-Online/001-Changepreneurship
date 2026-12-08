"""
PostJourneyRoadmapService — Step 2
====================================
Generates a mode-specific 30/60/90-day roadmap from venture state,
Phase 7 report, and founder matrix.

Every roadmap item has:
  - id, period, title, why, source, success_metric, creates_action_type,
    requires_approval, linked_artifacts, risk_reduced
  - strategic_objective, concrete_output, action_steps, decision_gate,
    owner, cadence, inputs_needed, do_not_do, evidence_to_collect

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
            'success_metric': 'One named bottleneck has an owner, root cause, fix deadline, and before/after metric.',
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
            'success_metric': 'Current price, gross margin, delivery cost, and one pricing decision are documented.',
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

    'monitoring': [
        {
            'id': 'mon_30_1', 'period': '0_30',
            'title': 'Define 3-5 monthly monitoring KPIs',
            'why': 'Stable ventures drift without measurable signals. KPIs make invisible problems visible.',
            'source': ['phase7_report.what_worked', 'phase7_report.scale_readiness'],
            'success_metric': '3-5 KPIs defined with baselines; first month measured.',
            'creates_action_type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
            'requires_approval': False,
            'linked_artifacts': ['business_prototype_test_report'],
            'risk_reduced': 'invisible_decline',
        },
        {
            'id': 'mon_30_2', 'period': '0_30',
            'title': 'Review runway and monthly burn rate',
            'why': 'Financial health is the most critical stability signal. Catching drift early prevents crises.',
            'source': ['phase7_report.financial_reality_check'],
            'success_metric': 'Runway reviewed; burn rate and income tracked; threshold alert defined.',
            'creates_action_type': 'RECORD_OUTCOME',
            'requires_approval': False,
            'linked_artifacts': ['business_pillars_blueprint'],
            'risk_reduced': 'financial_surprise',
        },
        {
            'id': 'mon_60_1', 'period': '31_60',
            'title': 'Run a 30-day retrospective on KPI performance',
            'why': 'Monthly retrospectives catch early decline signals before they become hard blockers.',
            'source': ['phase7_report.operational_lessons'],
            'success_metric': 'Retrospective completed; at least one action item assigned.',
            'creates_action_type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
            'requires_approval': False,
            'linked_artifacts': [],
            'risk_reduced': 'stagnation',
        },
        {
            'id': 'mon_90_1', 'period': '61_90',
            'title': 'Decide: maintain, optimize, or grow',
            'why': 'After 90 days of monitoring, the evidence supports a confident operating mode decision.',
            'source': ['venture_state'],
            'success_metric': 'Decision made with evidence; mode updated if needed.',
            'creates_action_type': 'APPROVE_OPERATING_MODE',
            'requires_approval': True,
            'linked_artifacts': ['business_prototype_test_report'],
            'risk_reduced': 'drift_without_direction',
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
        except Exception as exc:
            logger.error(
                '[PostJourneyRoadmap] build failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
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

        # Personalise items from context signals and convert internal source
        # labels into user-facing evidence references.
        items = self._personalise(items, state or {}, phase7_report)
        items = self._inject_phase6_commitments(user_id, items, template_key)
        items = [self._enrich_strategy_item(item, template_key) for item in items]
        items = [self._assign_workstream(item) for item in items]

        days_0_30  = [i for i in items if i['period'] == '0_30']
        days_31_60 = [i for i in items if i['period'] == '31_60']
        days_61_90 = [i for i in items if i['period'] == '61_90']

        # S5-1: ensure at least 3 workstreams are covered — add cross-workstream items if needed
        all_workstreams = {i.get('workstream') for i in items}
        required_workstreams = {'Operations', 'Customers/Market', 'Finance/Funding',
                                'Product/Delivery', 'Founder Capacity', 'Compliance/Review'}
        missing = required_workstreams - all_workstreams
        if 'Customers/Market' in missing:
            items.append(self._assign_workstream(self._enrich_strategy_item({
                'id': f'{template_key}_cx_1', 'period': '0_30',
                'title': 'Conduct 3 retention or discovery conversations with real customers',
                'why': 'Direct customer voice anchors every operating decision in real evidence.',
                'source': [{'type': 'EVIDENCE_LEDGER', 'field': 'direct_count', 'summary': 'Direct evidence count from evidence ledger.'}],
                'success_metric': '3 conversations completed; patterns documented; venture state updated.',
                'creates_action_type': 'RECORD_OUTCOME',
                'requires_approval': False,
                'linked_artifacts': ['market_validity_report'],
                'risk_reduced': 'losing_customer_insight',
            }, template_key)))
            days_0_30 = [i for i in items if i['period'] == '0_30']
        if 'Finance/Funding' in missing:
            items.append(self._assign_workstream(self._enrich_strategy_item({
                'id': f'{template_key}_fin_1', 'period': '31_60',
                'title': 'Review monthly financial position and runway',
                'why': 'Financial health is the first signal the venture needs to change pace or strategy.',
                'source': [{'type': 'VENTURE_STATE', 'field': 'post_journey_decision', 'summary': 'Derived from venture state.'}],
                'success_metric': 'Monthly revenue, costs, burn rate, and runway documented and reviewed.',
                'creates_action_type': 'RECORD_OUTCOME',
                'requires_approval': False,
                'linked_artifacts': ['business_pillars_blueprint'],
                'risk_reduced': 'financial_surprise',
            }, template_key)))
            days_31_60 = [i for i in items if i['period'] == '31_60']
        if 'Compliance/Review' in missing:
            items.append(self._assign_workstream(self._enrich_strategy_item({
                'id': f'{template_key}_comp_1', 'period': '31_60',
                'title': 'Review compliance and regulatory requirements relevant to your venture',
                'why': 'Legal and regulatory obligations must be understood before entering external markets.',
                'source': [{'type': 'VENTURE_STATE', 'field': 'not_ready_for', 'summary': 'Derived from venture safety warnings.'}],
                'success_metric': 'Compliance checklist completed; known gaps identified; professional review decision made.',
                'creates_action_type': 'DOCUMENT_OPERATING_PROCEDURES',
                'requires_approval': True,
                'linked_artifacts': ['venture_environment'],
                'risk_reduced': 'regulatory_non_compliance',
            }, template_key)))
            days_31_60 = [i for i in items if i['period'] == '31_60']
        if 'Founder Capacity' in missing:
            items.append(self._assign_workstream(self._enrich_strategy_item({
                'id': f'{template_key}_fc_1', 'period': '0_30',
                'title': 'Assess founder capacity and priority focus for the next 30 days',
                'why': 'Founder time is the scarcest resource. Misalignment here multiplies all other risks.',
                'source': [{'type': 'FOUNDER_OPERATING_MATRIX', 'field': 'time_capacity', 'summary': 'Derived from founder operating matrix.'}],
                'success_metric': 'Top 3 founder focus areas for next 30 days written; 1 task delegated or dropped.',
                'creates_action_type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
                'requires_approval': False,
                'linked_artifacts': [],
                'risk_reduced': 'founder_bottleneck',
            }, template_key)))
            days_0_30 = [i for i in items if i['period'] == '0_30']

        return {
            'mode_id': mode_id,
            'generated_for': 'post_journey',
            'days_0_30':   days_0_30,
            'days_31_60':  days_31_60,
            'days_61_90':  days_61_90,
            'total_items': len(items),
            'source_version': 'post_journey_roadmap_v2',
            'workstreams': sorted({i.get('workstream') for i in items if i.get('workstream')}),
        }

    def _personalise(
        self,
        items: List[Dict[str, Any]],
        state: Dict[str, Any],
        phase7_report: Optional[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        Inject normalized venture specifics and convert source labels into
        structured evidence references. Roadmap items should explain where they
        came from, not just name an internal field.
        """
        phase7_report = phase7_report or {}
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
            entry['source'] = self._structured_sources(entry.get('source', []), state, phase7_report)
            personalised.append(entry)
        return personalised

    def _enrich_strategy_item(self, item: Dict[str, Any], mode_id: str) -> Dict[str, Any]:
        """
        Turn a roadmap checklist item into a founder-operating plan item.

        CEO direction: the roadmap should tell the user what to do next, why it
        matters, what output proves it is done, what decision follows, and what
        evidence should be collected. This keeps the 30/60/90 plan from becoming
        a shallow list of generic tasks.
        """
        entry = dict(item)
        risk = str(entry.get('risk_reduced') or '').lower()
        action_type = str(entry.get('creates_action_type') or '').upper()
        title = str(entry.get('title') or '').lower()

        strategy = self._strategy_blueprint(mode_id, risk, action_type, title)
        for key, value in strategy.items():
            if key not in entry or entry.get(key) in (None, '', []):
                entry[key] = value
        return entry

    def _strategy_blueprint(
        self,
        mode_id: str,
        risk: str,
        action_type: str,
        title: str,
    ) -> Dict[str, Any]:
        if 'pricing' in risk or 'pricing' in title:
            return {
                'strategic_objective': 'Protect the venture from margin erosion before scaling demand.',
                'concrete_output': 'A one-page pricing and margin decision with current price, delivery cost, gross margin, and next pricing experiment.',
                'action_steps': [
                    'List the current offer, price, customer segment, and delivery promise.',
                    'Calculate direct delivery cost, founder time cost, and approximate gross margin.',
                    'Compare pricing against the strongest customer evidence and the value delivered.',
                    'Choose one decision: keep price, increase price, change packaging, or run a pricing test.',
                    'Record the decision and the evidence that would make you reverse it.',
                ],
                'decision_gate': 'Do not scale acquisition until margin is known and the next pricing decision is documented.',
                'owner': 'Founder',
                'cadence': 'One review now, then weekly until pricing is stable.',
                'inputs_needed': ['Business pillars blueprint', 'Phase 7 financial reality check', 'recent customer willingness-to-pay evidence'],
                'do_not_do': ['Do not discount to create fake traction.', 'Do not buy traffic before knowing whether delivery is profitable.'],
                'evidence_to_collect': ['price paid or refused', 'delivery time per customer', 'gross margin estimate', 'customer reason for accepting or rejecting price'],
            }

        if 'operational' in risk or 'delivery' in risk or 'bottleneck' in title or 'workflow' in title:
            return {
                'strategic_objective': 'Make the venture operationally repeatable enough that growth does not break delivery.',
                'concrete_output': 'A bottleneck repair brief with root cause, owner, deadline, fix, and before/after metric.',
                'action_steps': [
                    'Map the customer journey from first contact to delivered outcome.',
                    'Name the single bottleneck that creates the most delay, rework, or founder stress.',
                    'Write the root cause and choose one small fix that can be tested within two weeks.',
                    'Assign an owner, deadline, and measurement method.',
                    'Run the fix and compare the before/after metric before moving to a larger change.',
                ],
                'decision_gate': 'Move to growth only if the bottleneck improves without creating a new delivery failure.',
                'owner': 'Founder or operations owner',
                'cadence': 'Weekly operating review.',
                'inputs_needed': ['Phase 7 what broke', 'operational lessons', 'delivery workflow notes', 'customer support/friction notes'],
                'do_not_do': ['Do not hire, automate, or scale around a workflow you have not mapped.', 'Do not treat a one-off workaround as a process.'],
                'evidence_to_collect': ['before/after cycle time', 'number of manual steps removed', 'customer complaint or satisfaction signal', 'founder time saved'],
            }

        if 'funding' in risk or 'pitch' in risk or 'FUNDING' in action_type:
            return {
                'strategic_objective': 'Prepare external funding conversations only when the venture story is clear and evidence-backed.',
                'concrete_output': 'A funding readiness pack: one-pager, evidence gaps, target source list, and outreach decision.',
                'action_steps': [
                    'Review the export package and mark what is external-ready versus internal-only.',
                    'Write the venture one-pager in plain language: problem, customer, proof, model, ask.',
                    'Identify the top three evidence gaps a funder or advisor would challenge.',
                    'Build a targeted list of relevant funders, grants, accelerators, or mentors.',
                    'Run the pack past one trusted reviewer before sending outreach.',
                ],
                'decision_gate': 'Start outreach only when the one-pager and proof gaps have been reviewed by a real advisor or mentor.',
                'owner': 'Founder',
                'cadence': 'Two focused preparation blocks per week until outreach starts.',
                'inputs_needed': ['export package', 'market validity report', 'business pillars blueprint', 'Phase 7 traction evidence'],
                'do_not_do': ['Do not send generic investor emails.', 'Do not pitch before evidence gaps are named and honestly framed.'],
                'evidence_to_collect': ['reviewer feedback', 'funder fit rationale', 'outreach response', 'questions or objections received'],
            }

        if 'growth' in risk or 'channel' in risk or 'acquisition' in title:
            return {
                'strategic_objective': 'Find one repeatable acquisition motion before spreading effort across channels.',
                'concrete_output': 'A channel experiment brief with hypothesis, audience, offer, metric, budget/time box, and learning decision.',
                'action_steps': [
                    'Select one customer segment and one acquisition channel to test first.',
                    'Write the hypothesis: if we do X for Y audience, we expect Z signal.',
                    'Define the minimum success metric before running the experiment.',
                    'Run the smallest real-world test that produces behavioral evidence.',
                    'Decide whether to double down, revise, or stop the channel.',
                ],
                'decision_gate': 'Do not double down until the channel produces measurable customer behavior, not only positive opinions.',
                'owner': 'Founder or growth owner',
                'cadence': 'Experiment review every two weeks.',
                'inputs_needed': ['market validity report', 'Phase 7 traction evidence', 'customer segment definition'],
                'do_not_do': ['Do not run three channels at once without a learning plan.', 'Do not call impressions or likes customer validation.'],
                'evidence_to_collect': ['conversion rate', 'qualified leads', 'cost per signal', 'customer objections', 'sales or signup behavior'],
            }

        if 'pivot' in risk or 'PIVOT' in action_type or 'new_venture' == mode_id:
            return {
                'strategic_objective': 'Convert Phase 7 learning into a sharper venture hypothesis instead of repeating the same pattern.',
                'concrete_output': 'A revised hypothesis with problem, customer, value proposition, kill criteria, and first validation script.',
                'action_steps': [
                    'Summarize what failed or stayed unproven in the current venture version.',
                    'Write the revised customer, problem, and value proposition in one paragraph.',
                    'Define the evidence that would validate or invalidate the pivot.',
                    'Talk to five target customers or stakeholders before rebuilding the product.',
                    'Choose whether to re-enter Phase 2, revise again, or stop.',
                ],
                'decision_gate': 'Do not rebuild product or brand until the revised hypothesis has direct customer evidence.',
                'owner': 'Founder',
                'cadence': 'Validation review after every five conversations.',
                'inputs_needed': ['Phase 7 what broke', 'what must change', 'market validity report', 'evidence ledger'],
                'do_not_do': ['Do not rename the same weak idea and call it a pivot.', 'Do not build a new prototype before testing the new hypothesis.'],
                'evidence_to_collect': ['customer interview notes', 'problem severity signal', 'willingness to try or pay', 'clear invalidation signal'],
            }

        if 'accountability' in risk or 'checkin' in title or 'blocker' in risk:
            return {
                'strategic_objective': 'Stabilize founder capacity and decision rhythm before increasing venture complexity.',
                'concrete_output': 'A weekly accountability rhythm with blocker list, owner, next action, and review date.',
                'action_steps': [
                    'List the blocker or capacity constraint that stops responsible progress.',
                    'Choose one accountable person, mentor, or check-in mechanism.',
                    'Define what must be true by the next review for the blocker to be reduced.',
                    'Schedule the first four check-ins or review points.',
                    'Record whether the rhythm changed behavior, not only whether meetings happened.',
                ],
                'decision_gate': 'Do not unlock more complex execution until the blocker has an owner and a review rhythm.',
                'owner': 'Founder plus accountability partner where possible',
                'cadence': 'Weekly check-in.',
                'inputs_needed': ['founder matrix', 'active blockers', 'phase gate status'],
                'do_not_do': ['Do not add more tasks while the blocker has no owner.', 'Do not treat motivation as a plan.'],
                'evidence_to_collect': ['check-in completion', 'blocker status change', 'missed commitments', 'capacity improvement signal'],
            }

        return {
            'strategic_objective': 'Turn the current venture state into one concrete, evidence-producing operating action.',
            'concrete_output': 'A completed action brief with reason, output, owner, metric, evidence collected, and next decision.',
            'action_steps': [
                'Review why this action is recommended and which risk it reduces.',
                'Define the smallest output that proves the action is complete.',
                'Execute the action with a clear owner and deadline.',
                'Collect evidence from the result, not from internal opinion.',
                'Record the outcome so the venture state can update the next recommendation.',
            ],
            'decision_gate': 'Continue only when the action produces an observable result or a clearly documented learning.',
            'owner': 'Founder',
            'cadence': 'Review at the end of the current roadmap period.',
            'inputs_needed': ['venture state', 'phase deliverables', 'evidence ledger'],
            'do_not_do': ['Do not treat completion as learning unless an outcome is recorded.'],
            'evidence_to_collect': ['outcome summary', 'customer or stakeholder response', 'metric movement', 'decision made'],
        }

    def _structured_sources(
        self,
        source_labels: Any,
        state: Dict[str, Any],
        phase7_report: Dict[str, Any],
    ) -> List[Dict[str, str]]:
        if isinstance(source_labels, str):
            labels = [source_labels]
        elif isinstance(source_labels, list):
            labels = source_labels
        elif isinstance(source_labels, tuple):
            labels = list(source_labels)
        else:
            labels = []

        sources = []
        for label in labels:
            label = str(label)
            source_type, field = self._source_type_and_field(label)
            sources.append({
                'type': source_type,
                'field': field,
                'summary': self._source_summary(label, state, phase7_report),
            })
        if not sources:
            sources.append({
                'type': 'VENTURE_STATE',
                'field': 'post_journey_decision',
                'summary': 'Derived from the current canonical venture state.',
            })
        return sources

    @staticmethod
    def _source_type_and_field(label: str) -> tuple[str, str]:
        if label.startswith('phase7_report.'):
            return 'PHASE_7_REPORT', label.split('.', 1)[1]
        if label.startswith('founder_matrix.'):
            return 'FOUNDER_OPERATING_MATRIX', label.split('.', 1)[1]
        if label.startswith('evidence_ledger'):
            return 'EVIDENCE_LEDGER', label.split('.', 1)[1] if '.' in label else 'summary'
        if label.startswith('deliverables.'):
            return 'DELIVERABLE', label.split('.', 1)[1]
        if label.startswith('phase_gates'):
            return 'PHASE_GATE', label.split('.', 1)[1] if '.' in label else 'summary'
        if label in ('venture_record', 'venture_state'):
            return 'VENTURE_STATE', label
        if label == 'blockers':
            return 'VENTURE_STATE', 'blockers'
        if label.endswith('blueprint') or label.endswith('report') or label.endswith('snapshot'):
            return 'DELIVERABLE', label
        return 'VENTURE_STATE', label

    def _source_summary(
        self,
        label: str,
        state: Dict[str, Any],
        phase7_report: Dict[str, Any],
    ) -> str:
        if label.startswith('phase7_report.'):
            field = label.split('.', 1)[1]
            value = phase7_report.get(field)
            if value is None and phase7_report.get('result_data'):
                value = phase7_report['result_data'].get(field)
            text = self._first_text(value)
            if text:
                return str(text)[:220]
            if field == 'scale_score':
                score = phase7_report.get('scale_score')
                return f'Phase 7 scale score is {score}/100.' if score is not None else 'Phase 7 scale score is not available.'
            if field == 'decision':
                decision = phase7_report.get('decision')
                return f'Phase 7 decision is {decision}.' if decision else 'Phase 7 decision is not available.'
            field_label = field.replace('_', ' ')
            return (
                f'Phase 7 did not capture a specific "{field_label}" note. '
                'Before marking this task complete, add the missing prototype-test detail or write your own finding.'
            )

        if label.startswith('evidence_ledger'):
            ev = state.get('evidence_summary') or {}
            total = ev.get('total', 0) or 0
            direct = ev.get('direct_count', 0) or 0
            behavioral = ev.get('behavioral_count', 0) or 0
            return f'Evidence ledger has {total} entries: {direct} direct and {behavioral} behavioral.'

        if label.startswith('founder_matrix.'):
            field = label.split('.', 1)[1]
            fm = state.get('founder_matrix') or {}
            value = fm.get(field)
            if value:
                return str(value)[:220]
            primary = fm.get('primary_overlay')
            overlay = ((fm.get('overlay_details') or {}).get(primary) or {})
            if overlay.get('label'):
                return f'Founder matrix primary overlay: {overlay["label"]}.'
            return (
                f'Founder matrix has no explicit "{field.replace("_", " ")}" note. '
                'Use this task to confirm whether founder capacity is a constraint.'
            )

        if label.startswith('deliverables.'):
            key = label.split('.', 1)[1]
            dlv = (state.get('deliverables') or {}).get(key) or {}
            status = dlv.get('effective_status') or dlv.get('status') or 'UNKNOWN'
            title = dlv.get('title') or key.replace('_', ' ')
            return f'{title} is currently {status}; use it as the source artifact for this task.'

        if label == 'blockers':
            blockers = state.get('blockers') or []
            if blockers:
                first = blockers[0]
                return f'Active blocker: {first.get("type", "UNKNOWN")} at level {first.get("level", "?")}.'
            return 'No active hard blocker is present.'

        if label.startswith('phase_gates') or label == 'phase_gates':
            gates = state.get('phase_gates') or {}
            validated = sum(1 for g in gates.values() if g.get('status') == 'VALIDATED_COMPLETE')
            return f'{validated}/7 phase gates are validated.'

        if label in ('venture_record', 'venture_state'):
            summary = state.get('venture_summary') or {}
            concept = summary.get('venture_name') or summary.get('value_proposition') or summary.get('core_problem')
            return str(concept)[:220] if concept else 'Derived from the current canonical venture state.'

        deliverables = state.get('deliverables') or {}
        status = (deliverables.get(label) or {}).get('effective_status') or (deliverables.get(label) or {}).get('status')
        if status:
            return f'Deliverable {label} status is {status}.'

        return (
            f'Source "{label}" is not richly populated yet. '
            'Treat this as a data-quality gap and add a concrete note before completing the task.'
        )

    @staticmethod
    def _first_text(value: Any) -> str:
        if value is None:
            return ''
        if isinstance(value, list):
            return str(value[0]) if value else ''
        if isinstance(value, tuple):
            return str(value[0]) if value else ''
        return str(value)

    def _inject_phase6_commitments(
        self,
        user_id: int,
        items: List[Dict[str, Any]],
        template_key: str,
    ) -> List[Dict[str, Any]]:
        """Pull founder's Phase 6 30/60/90-day roadmap entries into the post-journey plan."""
        try:
            from src.models.business_development import BusinessDevData
            from src.models.venture_record import VentureRecord
            from src.utils.phase_access import venture_scoped_first
            venture = (
                VentureRecord.query
                .filter_by(user_id=user_id, is_active=True)
                .order_by(VentureRecord.version.desc())
                .first()
            )
            bd = venture_scoped_first(BusinessDevData, user_id, venture.id if venture else None)
            responses = bd.responses if (bd and isinstance(bd.responses, dict)) else {}
        except Exception:
            return items

        commitments = [
            ('bd-s5-3', '0_30', 'Execute Phase 6 30-day milestone', 'p6_30'),
            ('bd-s5-4', '31_60', 'Execute Phase 6 60-day milestone', 'p6_60'),
            ('bd-s5-5', '61_90', 'Execute Phase 6 90-day milestone', 'p6_90'),
        ]
        result = list(items)
        for qid, period, base_title, suffix in commitments:
            text = str(responses.get(qid) or '').strip()
            if not text:
                continue
            result.insert(0 if period == '0_30' else len(result), {
                'id': f'{template_key}_{suffix}',
                'period': period,
                'title': f'{base_title}: {text[:80]}',
                'why': f'Carried directly from your Phase 6 roadmap ({qid}): "{text[:180]}".',
                'source': [{'type': 'PHASE_6_ROADMAP', 'field': qid, 'summary': text[:180]}],
                'success_metric': f'Phase 6 commitment "{text[:80]}" verified with outcome notes.',
                'creates_action_type': 'RECORD_OUTCOME',
                'requires_approval': False,
                'linked_artifacts': ['venture_environment'],
                'risk_reduced': 'execution_drift',
            })
        return result

    @staticmethod
    def _empty_roadmap(mode_id: str) -> Dict[str, Any]:
        return {
            'mode_id': mode_id,
            'generated_for': 'post_journey',
            'days_0_30': [],
            'days_31_60': [],
            'days_61_90': [],
            'total_items': 0,
            'source_version': 'post_journey_roadmap_v2',
            'workstreams': [],
            'error': 'roadmap_generation_failed',
        }

    @staticmethod
    def _assign_workstream(item: Dict[str, Any]) -> Dict[str, Any]:
        """
        S5-1: Tag each roadmap item with its operating workstream.
        Workstreams: Operations, Customers/Market, Finance/Funding,
                     Product/Delivery, Founder Capacity, Compliance/Review
        """
        if item.get('workstream'):
            return item  # already assigned
        entry = dict(item)
        item_id = str(entry.get('id', ''))
        action_type = str(entry.get('creates_action_type', '')).upper()
        risk = str(entry.get('risk_reduced', '')).lower()
        title = str(entry.get('title', '')).lower()

        # Workstream assignment by action type / risk / title heuristics
        if any(k in title for k in ('compliance', 'regulatory', 'legal', 'review required')):
            entry['workstream'] = 'Compliance/Review'
        elif any(k in title for k in ('customer', 'interview', 'acquisition', 'retention', 'outreach')):
            entry['workstream'] = 'Customers/Market'
        elif any(k in title for k in ('fund', 'financial', 'runway', 'margin', 'pricing', 'burn')):
            entry['workstream'] = 'Finance/Funding'
        elif any(k in title for k in ('product', 'prototype', 'mvp', 'feature', 'build', 'deliver')):
            entry['workstream'] = 'Product/Delivery'
        elif any(k in title for k in ('founder', 'capacity', 'wellbeing', 'delegate', 'automate',
                                      'check-in', 'accountability', 'blocker')):
            entry['workstream'] = 'Founder Capacity'
        elif any(k in risk for k in ('customer', 'channel', 'acquisition', 'market')):
            entry['workstream'] = 'Customers/Market'
        elif any(k in risk for k in ('fund', 'financial', 'pricing')):
            entry['workstream'] = 'Finance/Funding'
        elif any(k in risk for k in ('bottleneck', 'founder', 'capacity')):
            entry['workstream'] = 'Founder Capacity'
        elif 'compliance' in risk or 'regulatory' in risk:
            entry['workstream'] = 'Compliance/Review'
        elif 'cx_1' in item_id or 'customer' in item_id:
            entry['workstream'] = 'Customers/Market'
        elif 'fin_' in item_id:
            entry['workstream'] = 'Finance/Funding'
        elif 'comp_' in item_id:
            entry['workstream'] = 'Compliance/Review'
        elif 'fc_' in item_id:
            entry['workstream'] = 'Founder Capacity'
        elif 'pivot' in item_id or 'new_venture' in item_id:
            entry['workstream'] = 'Product/Delivery'
        else:
            entry['workstream'] = 'Operations'
        return entry
