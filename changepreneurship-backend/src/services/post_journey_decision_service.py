"""
PostJourneyDecisionService — P0
================================
Deterministic post-journey decision layer.
Runs when all 7 phases are VALIDATED_COMPLETE.

Decision priority:
  1. Active hard blocker → PAUSED_STABILIZATION_REQUIRED
  2. Phase 7 decision STOP        → REJECTED_NOT_VIABLE_CURRENT_FORM
  3. Phase 7 decision PIVOT       → PIVOT_REQUIRED
  4. Phase 7 decision FIX_OPERATIONS → GRADUATED_FIX_OPERATIONS_FIRST
  5. Phase 7 decision SEEK_FUNDING   → GRADUATED_READY_TO_SEEK_FUNDING
  6. Phase 7 decision SCALE_CAREFULLY → GRADUATED_READY_TO_OPERATE
  7. Phase 7 decision REMAIN_STABLE   → GRADUATED_STABLE_SMALL_VENTURE
  8. Phase 7 report missing → POST_JOURNEY_REVIEW_REQUIRED
  9. Unknown decision       → POST_JOURNEY_REVIEW_REQUIRED

CEO doc §2.4: completion is not a final goodbye — it is a graduation into a mode.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# ── Graduation status → human label ──────────────────────────────────────────
GRADUATION_STATUS_LABELS: Dict[str, str] = {
    'GRADUATED_READY_TO_OPERATE':         'Graduated — Ready to Operate',
    'GRADUATED_READY_TO_SEEK_FUNDING':    'Graduated — Ready to Seek Funding',
    'GRADUATED_FUNDING_PREP_REQUIRED':    'Graduated — Funding Prep Required',
    'GRADUATED_READY_TO_PILOT':           'Graduated — Ready to Pilot',
    'GRADUATED_STABLE_SMALL_VENTURE':     'Graduated — Stable Small Venture',
    'GRADUATED_FIX_OPERATIONS_FIRST':     'Graduated — Fix Operations First',
    'PAUSED_STABILIZATION_REQUIRED':      'Paused — Stabilisation Required',
    'PAUSED_EVIDENCE_INSUFFICIENT':       'Paused — Evidence Insufficient',
    'PIVOT_REQUIRED':                     'Strategic Pivot Required',
    'REJECTED_NOT_VIABLE_CURRENT_FORM':   'Not Viable in Current Form',
    'ARCHIVED_USER_CHOSE_STOP':           'Archived — User Chose to Stop',
    'POST_JOURNEY_REVIEW_REQUIRED':       'Post-Journey Review Required',
}

# ── Phase 7 decision → graduation status ─────────────────────────────────────
_PHASE7_TO_STATUS: Dict[str, str] = {
    'STOP':              'REJECTED_NOT_VIABLE_CURRENT_FORM',
    'PIVOT':             'PIVOT_REQUIRED',
    'FIX_OPERATIONS':    'GRADUATED_FIX_OPERATIONS_FIRST',
    'REVISE_PRICING':    'GRADUATED_FIX_OPERATIONS_FIRST',
    'REVISE_CUSTOMER':   'GRADUATED_FIX_OPERATIONS_FIRST',
    'REVISE_PRODUCT':    'GRADUATED_FIX_OPERATIONS_FIRST',
    'SEEK_FUNDING':      'GRADUATED_READY_TO_SEEK_FUNDING',
    'SCALE_CAREFULLY':   'GRADUATED_READY_TO_OPERATE',
    'REMAIN_STABLE':     'GRADUATED_STABLE_SMALL_VENTURE',
    'PAUSE':             'PAUSED_STABILIZATION_REQUIRED',
}

# ── Mode mapping ──────────────────────────────────────────────────────────────
_STATUS_TO_MODE: Dict[str, Dict[str, str]] = {
    'GRADUATED_READY_TO_OPERATE': {
        'mode_id': 'operations',
        'mode_label': 'Operations Mode',
        'description': (
            'Your venture is validated. Build repeatable systems, '
            'document processes, and create delivery workflows before scaling.'
        ),
        'primary_url': '/venture-profile',
    },
    'GRADUATED_READY_TO_SEEK_FUNDING': {
        'mode_id': 'funding',
        'mode_label': 'Funding Mode',
        'description': (
            'Evidence and structure support approaching investors, banks, '
            'grant bodies, or partners. Prepare materials and readiness checks first.'
        ),
        'primary_url': '/venture-profile',
    },
    'GRADUATED_FUNDING_PREP_REQUIRED': {
        'mode_id': 'funding',
        'mode_label': 'Funding Prep Mode',
        'description': (
            'The venture may be moving toward funding, but readiness checks and '
            'artifact review are required before any external outreach.'
        ),
        'primary_url': '/post-journey',
    },
    'GRADUATED_READY_TO_PILOT': {
        'mode_id': 'growth',
        'mode_label': 'Pilot Mode',
        'description': (
            'The venture is structured but needs a controlled real-world pilot '
            'before full operations begin.'
        ),
        'primary_url': '/evidence-ledger',
    },
    'GRADUATED_STABLE_SMALL_VENTURE': {
        'mode_id': 'monitoring',
        'mode_label': 'Monitoring Mode',
        'description': (
            'A sustainable operating state. Track KPIs, review runway, '
            'and monitor venture health without growth pressure.'
        ),
        'primary_url': '/post-journey',
    },
    'GRADUATED_FIX_OPERATIONS_FIRST': {
        'mode_id': 'optimization',
        'mode_label': 'Optimization Mode',
        'description': (
            'Scaling now would amplify current issues. Fix delivery, '
            'pricing, or customer segment problems before accelerating.'
        ),
        'primary_url': '/post-journey',
    },
    'PAUSED_STABILIZATION_REQUIRED': {
        'mode_id': 'accountability',
        'mode_label': 'Stabilisation Mode',
        'description': (
            'A blocker or hard-stop condition requires resolution before '
            'continuing. Protect the venture by addressing the root cause.'
        ),
        'primary_url': '/action-center',
    },
    'PIVOT_REQUIRED': {
        'mode_id': 'new_venture',
        'mode_label': 'Pivot Mode',
        'description': (
            'Current direction has a fundamental obstacle. Use accumulated '
            'learning as a foundation — you are not starting from zero.'
        ),
        'primary_url': '/assessment/idea-discovery',
    },
    'REJECTED_NOT_VIABLE_CURRENT_FORM': {
        'mode_id': 'new_venture',
        'mode_label': 'Closure / Pivot Review',
        'description': (
            'Evidence indicates the venture is not viable in its current form. '
            'Preserve learnings and evaluate whether to pivot or close.'
        ),
        'primary_url': '/post-journey',
    },
    'POST_JOURNEY_REVIEW_REQUIRED': {
        'mode_id': 'accountability',
        'mode_label': 'Review Required',
        'description': (
            'Phase 7 report is missing or incomplete. '
            'The platform cannot determine a confident operating mode until it is generated.'
        ),
        'primary_url': '/assessment/business-prototype-testing',
    },
}

# ── Next action per status ────────────────────────────────────────────────────
_STATUS_TO_NEXT_ACTION: Dict[str, Dict[str, Any]] = {
    'GRADUATED_READY_TO_OPERATE': {
        'type': 'CREATE_90_DAY_OPERATING_PLAN',
        'title': 'Approve your 90-day operating plan',
        'why_now': (
            'Your core venture is validated. The next risk is execution drift '
            'and operational inconsistency without a concrete plan.'
        ),
        'expected_effect': (
            'Turns validated strategy into a concrete operating plan with '
            'measurable weekly milestones.'
        ),
        'url': '/post-journey',
        'requires_approval': True,
    },
    'GRADUATED_READY_TO_SEEK_FUNDING': {
        'type': 'REVIEW_FUNDING_READINESS',
        'title': 'Review your funding readiness before outreach',
        'why_now': (
            'External outreach without a readiness check increases rejection risk '
            'and can damage credibility with key funders.'
        ),
        'expected_effect': 'Identifies gaps before approaching investors, banks, or grant bodies.',
        'url': '/post-journey',
        'requires_approval': True,
    },
    'GRADUATED_FIX_OPERATIONS_FIRST': {
        'type': 'DOCUMENT_OPERATING_PROCEDURES',
        'title': 'Audit and fix operational issues before scaling',
        'why_now': (
            'Phase 7 identified operational weaknesses. '
            'Scaling before fixing these risks amplifying the problems.'
        ),
        'expected_effect': 'Reduces delivery failure risk and operational chaos before growth.',
        'url': '/post-journey',
        'requires_approval': True,
    },
    'GRADUATED_STABLE_SMALL_VENTURE': {
        'type': 'SCHEDULE_ACCOUNTABILITY_CHECKIN',
        'title': 'Set up a monthly monitoring check-in',
        'why_now': (
            'Stable ventures can stagnate or drift without periodic self-assessment.'
        ),
        'expected_effect': 'Maintains venture health and catches early signs of stagnation.',
        'url': '/post-journey',
        'requires_approval': False,
    },
    'PIVOT_REQUIRED': {
        'type': 'DEFINE_PIVOT_HYPOTHESIS',
        'title': 'Define your pivot hypothesis before re-entering Phase 2',
        'why_now': (
            'Pivoting without a clear revised hypothesis repeats the same failure pattern.'
        ),
        'expected_effect': 'Creates a focused, evidence-backed pivot direction.',
        'url': '/assessment/idea-discovery',
        'requires_approval': False,
    },
    'GRADUATED_FUNDING_PREP_REQUIRED': {
        'type': 'REVIEW_FUNDING_READINESS',
        'title': 'Complete funding readiness review before outreach',
        'why_now': (
            'Phase 7 points toward funding, but the platform still needs to verify '
            'evidence strength and export readiness before external claims.'
        ),
        'expected_effect': 'Prevents premature funding outreach and identifies missing investor-readiness material.',
        'url': '/post-journey',
        'requires_approval': True,
    },
    'REJECTED_NOT_VIABLE_CURRENT_FORM': {
        'type': 'REVIEW_CLOSURE_OR_PIVOT',
        'title': 'Review learnings and decide: pivot or close',
        'why_now': 'Evidence indicates this venture is not viable in its current form.',
        'expected_effect': 'Preserves learnings and creates a structured next-step plan.',
        'url': '/post-journey',
        'requires_approval': False,
    },
    'PAUSED_STABILIZATION_REQUIRED': {
        'type': 'RESOLVE_BLOCKER',
        'title': 'Resolve the active blocker to continue',
        'why_now': 'A hard blocker is preventing safe venture continuation.',
        'expected_effect': 'Removes the constraint and allows resuming operating mode.',
        'url': '/action-center',
        'requires_approval': False,
    },
    'POST_JOURNEY_REVIEW_REQUIRED': {
        'type': 'REGENERATE_PHASE7_REPORT',
        'title': 'Regenerate Phase 7 report to unlock operating mode',
        'why_now': (
            'The platform cannot determine your operating mode without a '
            'complete Phase 7 Business Prototype Test Report.'
        ),
        'expected_effect': 'Unlocks the post-journey decision and operating plan.',
        'url': '/assessment/business-prototype-testing',
        'requires_approval': False,
    },
}


class PostJourneyDecisionService:
    """
    Computes the post-journey graduation verdict and recommended mode
    from canonical venture state and Phase 7 report.
    """

    def compute(
        self,
        user_id: int,
        state: Optional[Dict[str, Any]] = None,
        phase7_report_override: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Public entry point. Never raises.
        Returns full post-journey decision dict.
        """
        try:
            return self._compute(user_id, state, phase7_report_override)
        except Exception as exc:
            logger.error(
                '[PostJourneyDecision] compute failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return self._fallback(user_id)

    # -------------------------------------------------------------------------

    def _compute(
        self,
        user_id: int,
        state: Optional[Dict[str, Any]],
        phase7_report_override: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if state is None:
            from src.services.venture_state_service import VentureStateService
            state = VentureStateService().get_or_compute(user_id)

        phase_gates = state.get('phase_gates', {})
        blockers    = state.get('blockers', [])
        founder_matrix = state.get('founder_matrix', {})
        reality_checks = state.get('reality_checks') or {}
        reality_blocked = bool(
            isinstance(reality_checks, dict)
            and (
                reality_checks.get('launch_ready_blocked')
                or int(reality_checks.get('blocking_count') or 0) > 0
            )
        )

        # Guard: only run if all 7 phases are VALIDATED_COMPLETE
        validated_count = sum(
            1 for g in phase_gates.values()
            if g.get('status') == 'VALIDATED_COMPLETE'
        )
        if validated_count < 7:
            return {
                'journey_stage': 'IN_PROGRESS',
                'graduation_status': None,
                'validated_count': validated_count,
                'reality_checks': {
                    'status': reality_checks.get('status', 'insufficient_inputs'),
                    'blocking_count': int(reality_checks.get('blocking_count') or 0),
                    'warning_count': int(reality_checks.get('warning_count') or 0),
                    'launch_ready_blocked': reality_blocked,
                },
                'message': f'Journey in progress ({validated_count}/7 phases validated).',
            }

        # Step 1: hard blocker check
        hard_blockers = [b for b in blockers if b.get('level', 0) >= 4]
        phase7_report: Optional[Dict[str, Any]] = None
        phase7_decision: Optional[str] = None

        if hard_blockers:
            graduation_status = 'PAUSED_STABILIZATION_REQUIRED'
            mode_reason = (
                f"Hard blocker active: {hard_blockers[0].get('type', 'UNKNOWN')}. "
                "Resolve before continuing."
            )
            evidence_basis = [f"Blocker: {b.get('type')}" for b in hard_blockers[:3]]
        else:
            # Step 2: Phase 7 report decision
            phase7_report = (
                phase7_report_override
                if phase7_report_override is not None
                else self.get_phase7_report(user_id)
            )
            phase7_decision = phase7_report.get('decision') if isinstance(phase7_report, dict) else None

            if not isinstance(phase7_decision, str) or phase7_decision not in _PHASE7_TO_STATUS:
                graduation_status = 'POST_JOURNEY_REVIEW_REQUIRED'
                mode_reason = (
                    'All 7 phases are validated, but the Phase 7 Business Prototype '
                    'Test Report is missing or has no recognized decision. '
                    'Review or regenerate it before choosing an operating mode.'
                )
                evidence_basis = []
            else:
                graduation_status = _PHASE7_TO_STATUS[phase7_decision]
                mode_reason = self._build_mode_reason(graduation_status, phase7_report, founder_matrix)
                evidence_basis = self._build_evidence_basis(phase7_report, state)

                if graduation_status == 'GRADUATED_READY_TO_SEEK_FUNDING':
                    ev = state.get('evidence_summary') or {}
                    direct_behavioral = (ev.get('direct_count') or 0) + (ev.get('behavioral_count') or 0)
                    scale_score = phase7_report.get('scale_score') or 0
                    if direct_behavioral < 3 or scale_score < 70 or reality_blocked:
                        graduation_status = 'GRADUATED_FUNDING_PREP_REQUIRED'
                        mode_reason = (
                            'Critical math/assumption reality checks must be resolved before external funding outreach.'
                            if reality_blocked
                            else 'Phase 7 points toward funding, but evidence strength or scale readiness '
                            'is not yet sufficient for responsible external outreach.'
                        )
                elif reality_blocked and graduation_status in (
                    'GRADUATED_READY_TO_OPERATE',
                    'GRADUATED_STABLE_SMALL_VENTURE',
                ):
                    graduation_status = 'GRADUATED_FIX_OPERATIONS_FIRST'
                    blocking_cnt = int(reality_checks.get('blocking_count') or 0)
                    mode_reason = (
                        f'{blocking_cnt} critical reality-check blocker(s) detected across unit economics, '
                        'runway, market sizing, or stichting/ANBI rules. Resolve these before launch handover.'
                    )

        mode_info = _STATUS_TO_MODE.get(graduation_status, _STATUS_TO_MODE['GRADUATED_READY_TO_OPERATE'])
        next_action_template = _STATUS_TO_NEXT_ACTION.get(
            graduation_status,
            _STATUS_TO_NEXT_ACTION['GRADUATED_READY_TO_OPERATE']
        )

        # Build next responsible action
        next_action = {
            **next_action_template,
            'priority': 0,
            'source': 'POST_JOURNEY_DECISION_ENGINE',
            'graduation_status': graduation_status,
            'phase7_decision': phase7_decision,
        }

        # Risk basis
        risk_basis = self._build_risk_basis(graduation_status, state, founder_matrix)
        deliverable_basis = self._build_deliverable_basis(state)
        readiness = self._build_readiness(graduation_status, state, phase7_report, hard_blockers)
        roadmap = self._build_roadmap(user_id, mode_info['mode_id'], state, phase7_report)
        launch_readiness = self._evaluate_launch_readiness(user_id, state, reality_checks)

        return {
            'journey_stage':         'POST_JOURNEY',
            'graduation_status':     graduation_status,
            'graduation_label':      GRADUATION_STATUS_LABELS.get(graduation_status, graduation_status),
            'recommended_mode':      mode_info['mode_id'],
            'mode_label':            mode_info['mode_label'],
            'mode_description':      mode_info['description'],
            'mode_reason':           mode_reason,
            'confidence':            self._confidence(phase7_report, evidence_basis, risk_basis),
            'what_this_means':       self._what_this_means(graduation_status, mode_info['mode_label']),
            'what_this_does_not_mean': self._what_this_does_not_mean(graduation_status),
            'primary_url':           mode_info['primary_url'],
            'phase7_decision':       phase7_decision,
            'business_prototype_test_report': phase7_report,
            'next_responsible_action': next_action,
            'next_30_60_90':         roadmap,
            'evidence_basis':        evidence_basis,
            'risk_basis':            risk_basis,
            'deliverable_basis':     deliverable_basis,
            'readiness':             readiness,
            'launch_readiness':      launch_readiness,
            'reality_checks':        launch_readiness.get('reality_checks_summary') or {
                'status': reality_checks.get('status', 'insufficient_inputs'),
                'blocking_count': int(reality_checks.get('blocking_count') or 0),
                'warning_count': int(reality_checks.get('warning_count') or 0),
                'launch_ready_blocked': reality_blocked,
            },
            'validated_count':       validated_count,
            'source_version': {
                'schema_version': 'post_journey_decision_v1',
            },
        }

    # -------------------------------------------------------------------------

    def get_phase7_report(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Fetch and normalize the latest Phase 7 prototype test report for the user."""
        try:
            from src.models.prototype_testing import PrototypeTestResult
            rec = (
                PrototypeTestResult.query
                .filter_by(user_id=user_id)
                .order_by(PrototypeTestResult.generated_at.desc())
                .first()
            )
            if rec is None:
                return None
            rd = getattr(rec, 'result_data', None) or {}
            prototype = (
                rd.get('prototype_summary')
                or rd.get('prototype_or_pilot_summary')
                or {}
            )
            return {
                'artifact_type':      'BUSINESS_PROTOTYPE_TEST_REPORT',
                'title':              rd.get('title') or 'Business Prototype Test Report',
                'decision':           rd.get('decision') or getattr(rec, 'decision', None),
                'scale_score':        getattr(rec, 'scale_score', None),
                'scale_readiness':    getattr(rec, 'scale_readiness', None) or rd.get('scale_readiness'),
                'ready_to_scale':     getattr(rec, 'ready_to_scale', None),
                'prototype_or_pilot_summary': prototype,
                'traction_evidence':  self._as_list(
                    rd.get('traction_evidence')
                    or prototype.get('traction_evidence')
                    or prototype.get('traction_type')
                    or rd.get('insights')
                ),
                'sales_or_customer_response': self._as_list(
                    rd.get('sales_or_customer_response')
                    or prototype.get('sales_or_customer_response')
                    or prototype.get('revenue_status')
                ),
                'operational_lessons': self._as_list(rd.get('operational_lessons')),
                'financial_reality_check': rd.get('financial_reality_check') or rd.get('financial_reality') or '',
                'founder_execution_analysis': (
                    rd.get('founder_execution_analysis')
                    or rd.get('founder_analysis')
                    or ''
                ),
                'what_worked':        self._as_list(rd.get('what_worked')),
                'what_broke':         self._as_list(rd.get('what_broke')),
                'what_must_change':   self._as_list(rd.get('what_must_change')),
                'recommended_next_mode': rd.get('recommended_mode'),
                'next_90_day_plan':   self._as_list(rd.get('next_90_day_plan')),
                'evidence_basis':     self._as_list(rd.get('evidence_basis')),
                'blockers':           self._as_list(prototype.get('blockers') or rd.get('blockers')),
                'confidence':         rd.get('confidence') or 'MEDIUM',
                'insights':           rd.get('insights', []),
                'generated_at':       rec.generated_at.isoformat() if rec.generated_at else None,
                'id':                 rec.id,
                'result_data':        rd,
            }
        except Exception:
            logger.warning('[PostJourneyDecision] phase7 report lookup failed for user_id=%d', user_id)
            return None

    # Backwards-compatible private alias for older callers/tests.
    def _get_phase7_report(self, user_id: int) -> Optional[Dict[str, Any]]:
        return self.get_phase7_report(user_id)

    def _build_mode_reason(
        self,
        graduation_status: str,
        phase7_report: Dict[str, Any],
        founder_matrix: Dict[str, Any],
    ) -> str:
        decision = phase7_report.get('decision', '')
        scale_score = phase7_report.get('scale_score')
        overlay = (founder_matrix.get('overlay_details', {}) or {})
        primary = founder_matrix.get('primary_overlay', '')
        overlay_label = (overlay.get(primary, {}) or {}).get('label', '')

        base_reasons = {
            'SCALE_CAREFULLY': (
                f"Phase 7 scale score is {scale_score}/100 with decision SCALE_CAREFULLY. "
                "The venture has validated traction but needs repeatable delivery systems before aggressive growth."
            ),
            'SEEK_FUNDING':    (
                f"Phase 7 decision indicates readiness to approach external capital "
                f"(scale score: {scale_score}/100). Evidence structure supports funding conversations."
            ),
            'FIX_OPERATIONS':  (
                "Phase 7 identified operational weaknesses that must be addressed before scaling. "
                "Scaling now would amplify current problems."
            ),
            'REVISE_PRICING':  "Phase 7 identified pricing as a conversion barrier.",
            'REVISE_CUSTOMER': "Phase 7 identified customer segment misalignment.",
            'REVISE_PRODUCT':  "Phase 7 identified product-market fit gaps.",
            'REMAIN_STABLE':   (
                "The venture is sustainable at its current scale. "
                "Focus on margin, efficiency, and organic growth rather than aggressive expansion."
            ),
            'PIVOT':           (
                "Phase 7 evidence indicates the current direction has a fundamental obstacle. "
                "A strategic pivot preserves learning while changing direction."
            ),
            'STOP':            (
                "Phase 7 evidence indicates the venture is not viable in its current form. "
                "Structured closure protects the founder from further avoidable loss."
            ),
        }
        reason = base_reasons.get(decision, f"Phase 7 decision: {decision}.")
        if overlay_label:
            reason += f" Your founder profile ({overlay_label}) informs the recommended pace."
        return reason

    def _build_evidence_basis(
        self,
        phase7_report: Dict[str, Any],
        state: Dict[str, Any],
    ) -> list:
        basis = []
        if phase7_report.get('scale_score') is not None:
            basis.append(f"Phase 7 scale score: {phase7_report['scale_score']}/100")
        for item in phase7_report.get('what_worked') or []:
            basis.append(f"Worked: {item}")
        for item in phase7_report.get('what_broke') or []:
            basis.append(f"Needs attention: {item}")
        for insight in (phase7_report.get('insights') or [])[:3]:
            basis.append(f"Phase 7 insight: {insight}")
        ev = state.get('evidence_summary', {})
        if ev.get('total'):
            basis.append(
                f"Evidence ledger: {ev['total']} entries "
                f"({ev.get('direct_count', 0)} direct, {ev.get('behavioral_count', 0)} behavioral)"
            )
        return basis

    def _build_risk_basis(
        self,
        graduation_status: str,
        state: Dict[str, Any],
        founder_matrix: Dict[str, Any],
    ) -> list:
        risks = []
        stale = state.get('stale_evidence', [])
        if stale:
            risks.append(f"{len(stale)} evidence items are stale — may not reflect current market reality")
        safety = founder_matrix.get('safety_modifiers', [])
        if 'check_employment_constraints' in safety:
            risks.append("Employment constraints detected — verify non-compete and IP ownership before external commitments")
        if graduation_status == 'GRADUATED_FIX_OPERATIONS_FIRST':
            risks.append("Operational weaknesses detected — scaling now risks delivery failure")
        if graduation_status == 'GRADUATED_READY_TO_SEEK_FUNDING':
            risks.append("Funding readiness must be verified — do not approach investors without a readiness check")
        rc = state.get('reality_checks') or {}
        if isinstance(rc, dict) and (rc.get('launch_ready_blocked') or int(rc.get('blocking_count') or 0) > 0):
            risks.append(
                f"{int(rc.get('blocking_count') or 0)} critical reality-check error(s) block launch readiness and external sharing"
            )
        return risks

    def _build_deliverable_basis(self, state: Dict[str, Any]) -> list:
        deliverables = state.get('deliverables') or {}
        basis = []
        for key, value in deliverables.items():
            status = value.get('effective_status') or value.get('status') or 'UNKNOWN'
            exists = bool(value.get('exists'))
            basis.append({
                'artifact': key,
                'exists': exists,
                'status': status,
                'confidence_score': value.get('confidence_score'),
            })
        return basis

    def _build_readiness(
        self,
        graduation_status: str,
        state: Dict[str, Any],
        phase7_report: Optional[Dict[str, Any]],
        hard_blockers: list,
    ) -> Dict[str, str]:
        evidence = state.get('evidence_summary') or {}
        direct = evidence.get('direct_count', 0) or 0
        behavioral = evidence.get('behavioral_count', 0) or 0
        stale = state.get('stale_evidence') or []
        scale_score = (phase7_report or {}).get('scale_score') or 0
        rc = state.get('reality_checks') or {}
        reality_blocked = bool(
            isinstance(rc, dict)
            and (rc.get('launch_ready_blocked') or int(rc.get('blocking_count') or 0) > 0)
        )

        operations = 'BLOCKED' if (hard_blockers or reality_blocked) else ('READY' if scale_score >= 60 else 'WATCH')
        growth = 'READY' if scale_score >= 75 and not stale and not reality_blocked else ('WATCH' if scale_score >= 55 else 'NEEDS_REVIEW')
        funding = 'READY' if (
            graduation_status == 'GRADUATED_READY_TO_SEEK_FUNDING'
            and direct + behavioral >= 3
            and scale_score >= 70
            and not hard_blockers
            and not reality_blocked
        ) else 'NEEDS_REVIEW'
        export = 'EXTERNAL_READY' if (
            direct + behavioral >= 3
            and not stale
            and not hard_blockers
            and not reality_blocked
        ) else 'INTERNAL_ONLY'

        return {
            'operations': operations,
            'growth': growth,
            'funding': funding,
            'export': export,
        }

    @staticmethod
    def _evaluate_launch_readiness(
        user_id: int,
        state: Dict[str, Any],
        reality_checks: Dict[str, Any],
    ) -> Dict[str, Any]:
        try:
            from src.services.launch_handover_service import LaunchHandoverService
            return LaunchHandoverService().evaluate_launch_readiness(
                user_id,
                state=state,
                reality_checks=reality_checks if reality_checks else None,
            )
        except Exception as exc:
            logger.warning(
                '[PostJourneyDecision] launch readiness check failed user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {
                'status': 'BLOCKED',
                'launch_ready': False,
                'missing_requirements': [],
                'credit_cost': 0,
            }

    def _build_roadmap(
        self,
        user_id: int,
        mode_id: str,
        state: Dict[str, Any],
        phase7_report: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        try:
            from src.services.post_journey_roadmap_service import PostJourneyRoadmapService
            return PostJourneyRoadmapService().build(user_id, mode_id, state=state, phase7_report=phase7_report)
        except Exception:
            logger.warning('[PostJourneyDecision] roadmap build failed for user_id=%d', user_id)
            return {'days_0_30': [], 'days_31_60': [], 'days_61_90': [], 'total_items': 0}

    @staticmethod
    def _confidence(phase7_report: Optional[Dict[str, Any]], evidence_basis: list, risk_basis: list) -> str:
        if not phase7_report:
            return 'LOW'
        if len(evidence_basis) >= 4 and len(risk_basis) <= 1:
            return 'HIGH'
        if len(evidence_basis) >= 2:
            return 'MEDIUM'
        return 'LOW'

    @staticmethod
    def _what_this_means(graduation_status: str, mode_label: str) -> str:
        if graduation_status.startswith('GRADUATED'):
            return f'The venture has completed the core journey and should now operate in {mode_label} with a concrete operating plan.'
        if graduation_status.startswith('PAUSED'):
            return 'The venture should not progress into higher-risk work until the blocking condition is addressed.'
        if graduation_status == 'PIVOT_REQUIRED':
            return 'The current evidence points to a strategic change of direction before more execution spend.'
        if graduation_status == 'REJECTED_NOT_VIABLE_CURRENT_FORM':
            return 'The current venture form should be closed or substantially reworked before further investment.'
        return 'The platform needs a post-journey review before it can select a reliable operating mode.'

    @staticmethod
    def _what_this_does_not_mean(graduation_status: str) -> str:
        if graduation_status == 'GRADUATED_READY_TO_SEEK_FUNDING':
            return 'This does not mean outreach should be sent automatically; funding materials still require user approval.'
        if graduation_status.startswith('GRADUATED'):
            return 'This does not mean every artifact is investor-ready or that scaling is risk-free.'
        if graduation_status in ('PIVOT_REQUIRED', 'REJECTED_NOT_VIABLE_CURRENT_FORM'):
            return 'This does not erase the learning gathered so far; it preserves it for a better next move.'
        return 'This does not mean the journey failed; it means the next decision needs stronger evidence or review.'

    @staticmethod
    def _as_list(value: Any) -> list:
        if value is None or value == '':
            return []
        if isinstance(value, list):
            return value
        if isinstance(value, tuple):
            return list(value)
        return [str(value)]

    @staticmethod
    def _fallback(user_id: int) -> Dict[str, Any]:
        return {
            'journey_stage': 'POST_JOURNEY',
            'graduation_status': 'POST_JOURNEY_REVIEW_REQUIRED',
            'graduation_label': GRADUATION_STATUS_LABELS['POST_JOURNEY_REVIEW_REQUIRED'],
            'recommended_mode': 'accountability',
            'mode_label': 'Review Required',
            'mode_description': 'Post-journey decision service encountered an error. Please refresh.',
            'mode_reason': 'System error during post-journey computation.',
            'confidence': 'LOW',
            'what_this_means': 'The system needs a review before selecting a reliable operating mode.',
            'what_this_does_not_mean': 'This does not mean the venture is complete or ready for external claims.',
            'primary_url': '/post-journey',
            'phase7_decision': None,
            'business_prototype_test_report': None,
            'next_responsible_action': {
                **_STATUS_TO_NEXT_ACTION['POST_JOURNEY_REVIEW_REQUIRED'],
                'priority': 0,
                'source': 'POST_JOURNEY_DECISION_ENGINE',
            },
            'next_30_60_90': {'days_0_30': [], 'days_31_60': [], 'days_61_90': [], 'total_items': 0},
            'evidence_basis': [],
            'risk_basis': ['Post-journey decision service error'],
            'deliverable_basis': [],
            'readiness': {
                'operations': 'NEEDS_REVIEW',
                'growth': 'NEEDS_REVIEW',
                'funding': 'NEEDS_REVIEW',
                'export': 'INTERNAL_ONLY',
            },
            'launch_readiness': {
                'status': 'BLOCKED',
                'launch_ready': False,
                'missing_requirements': [],
                'credit_cost': 0,
            },
            'validated_count': 7,
            'source_version': {'schema_version': 'post_journey_decision_v1'},
        }
