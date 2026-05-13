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
  9. Default                → GRADUATED_READY_TO_OPERATE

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
        'mode_id': 'optimization',
        'mode_label': 'Stability Mode',
        'description': (
            'A sustainable operating state. Focus on margin, automation, '
            'delegation, and avoiding unnecessary growth pressure.'
        ),
        'primary_url': '/assessment-history',
    },
    'GRADUATED_FIX_OPERATIONS_FIRST': {
        'mode_id': 'optimization',
        'mode_label': 'Optimization Mode',
        'description': (
            'Scaling now would amplify current issues. Fix delivery, '
            'pricing, or customer segment problems before accelerating.'
        ),
        'primary_url': '/assessment-history',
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
        'primary_url': '/ai-insights',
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
        'requires_approval': False,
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
    'REJECTED_NOT_VIABLE_CURRENT_FORM': {
        'type': 'REVIEW_CLOSURE_OR_PIVOT',
        'title': 'Review learnings and decide: pivot or close',
        'why_now': 'Evidence indicates this venture is not viable in its current form.',
        'expected_effect': 'Preserves learnings and creates a structured next-step plan.',
        'url': '/ai-insights',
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

    def compute(self, user_id: int, state: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Public entry point. Never raises.
        Returns full post-journey decision dict.
        """
        try:
            return self._compute(user_id, state)
        except Exception:
            logger.exception('[PostJourneyDecision] compute failed for user_id=%d', user_id)
            return self._fallback(user_id)

    # -------------------------------------------------------------------------

    def _compute(self, user_id: int, state: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if state is None:
            from src.services.venture_state_service import VentureStateService
            state = VentureStateService().get_or_compute(user_id)

        phase_gates = state.get('phase_gates', {})
        blockers    = state.get('blockers', [])
        founder_matrix = state.get('founder_matrix', {})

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
                'message': f'Journey in progress ({validated_count}/7 phases validated).',
            }

        # Step 1: hard blocker check
        hard_blockers = [b for b in blockers if b.get('level', 0) >= 4]
        if hard_blockers:
            graduation_status = 'PAUSED_STABILIZATION_REQUIRED'
            mode_reason = (
                f"Hard blocker active: {hard_blockers[0].get('type', 'UNKNOWN')}. "
                "Resolve before continuing."
            )
            evidence_basis = [f"Blocker: {b.get('type')}" for b in hard_blockers[:3]]
            phase7_decision = None
        else:
            # Step 2: Phase 7 report decision
            phase7_report = self._get_phase7_report(user_id)
            phase7_decision = phase7_report.get('decision') if phase7_report else None

            if phase7_report is None:
                graduation_status = 'POST_JOURNEY_REVIEW_REQUIRED'
                mode_reason = (
                    'All 7 phases are validated, but the Phase 7 Business Prototype '
                    'Test Report is missing. Regenerate it to unlock your operating mode.'
                )
                evidence_basis = []
            else:
                graduation_status = _PHASE7_TO_STATUS.get(phase7_decision, 'GRADUATED_READY_TO_OPERATE')
                mode_reason = self._build_mode_reason(graduation_status, phase7_report, founder_matrix)
                evidence_basis = self._build_evidence_basis(phase7_report, state)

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

        return {
            'journey_stage':         'POST_JOURNEY',
            'graduation_status':     graduation_status,
            'graduation_label':      GRADUATION_STATUS_LABELS.get(graduation_status, graduation_status),
            'recommended_mode':      mode_info['mode_id'],
            'mode_label':            mode_info['mode_label'],
            'mode_description':      mode_info['description'],
            'mode_reason':           mode_reason,
            'primary_url':           mode_info['primary_url'],
            'phase7_decision':       phase7_decision,
            'next_responsible_action': next_action,
            'evidence_basis':        evidence_basis,
            'risk_basis':            risk_basis,
            'validated_count':       validated_count,
            'source_version': {
                'schema_version': 'post_journey_decision_v1',
            },
        }

    # -------------------------------------------------------------------------

    def _get_phase7_report(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Fetch latest Phase 7 prototype test report for the user."""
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
            return {
                'decision':           rd.get('decision') or getattr(rec, 'decision', None),
                'scale_score':        getattr(rec, 'scale_score', None),
                'scale_readiness':    getattr(rec, 'scale_readiness', None),
                'ready_to_scale':     getattr(rec, 'ready_to_scale', None),
                'insights':           rd.get('insights', []),
                'generated_at':       rec.generated_at.isoformat() if rec.generated_at else None,
                'id':                 rec.id,
            }
        except Exception:
            logger.warning('[PostJourneyDecision] phase7 report lookup failed for user_id=%d', user_id)
            return None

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
        return risks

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
            'primary_url': '/venture-profile',
            'phase7_decision': None,
            'next_responsible_action': {
                **_STATUS_TO_NEXT_ACTION['POST_JOURNEY_REVIEW_REQUIRED'],
                'priority': 0,
                'source': 'POST_JOURNEY_DECISION_ENGINE',
            },
            'evidence_basis': [],
            'risk_basis': ['Post-journey decision service error'],
            'validated_count': 7,
            'source_version': {'schema_version': 'post_journey_decision_v1'},
        }
