"""
VentureGuidanceService — P4-1
==============================
Deterministic guidance layer: chooses exactly ONE primary next action from
canonical backend sources. AI may later explain it, but it does NOT decide it.

Decision priority (from next_to_do.md P4-1):
  1. Hard stop / hard blocker
  2. Stale external-ready document or stale evidence affecting current path
  3. Pending approval needed before action
  4. Waiting follow-up/outcome recording
  5. Missing direct evidence for next gate
  6. Current unlocked phase task
  7. Re-entry review

All data sourced from VentureStateService, VentureCockpitService,
VentureSafetyGuidanceService, UserAction model, and P3-2 progress summary.
"""
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Phases in progression order
_PHASE_ORDER = [
    'idea', 'self_assessment', 'market_research', 'business_pillars',
    'first_customers', 'funding_readiness',
]

# TASK-02: Language replacements per user type (CEO §2.2, §2.5)
_LANGUAGE_MAP: Dict[str, Dict[str, str]] = {
    'IMPACT_FOUNDER': {
        'customer': 'beneficiary',
        'customers': 'beneficiaries',
        'startup': 'social enterprise',
        'revenue': 'funding/donations',
    },
    'LOCAL_SERVICE': {
        'scale': 'serve more clients',
        'VC': 'business loan',
        'pitch deck': 'service portfolio',
        'startup': 'local business',
    },
    'DEEP_TECH': {
        'customer': 'user/customer',
        'launch': 'pilot',
        'growth': 'commercialization',
    },
}


class VentureGuidanceService:
    """
    Builds a deterministic guidance snapshot for a founder.
    Single public method: build(user_id) → dict.
    """

    def build(self, user_id: int) -> Dict[str, Any]:
        """
        Return the full guidance object.
        Never raises — returns error_guidance on unexpected failure.
        """
        try:
            return self._build(user_id)
        except Exception as exc:
            logger.error(
                '[VentureGuidanceService] build failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {
                'error': 'guidance_build_failed',
                'message': 'Guidance is temporarily unavailable',
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }

    # ------------------------------------------------------------------
    def _build(self, user_id: int) -> Dict[str, Any]:
        from src.services.venture_state_service import VentureStateService
        from src.models.user_action import UserAction
        from src.models.ecosystem import EvidenceLedgerEntry

        state = VentureStateService().get_or_compute(user_id)

        current_phase_id   = state.get('current_phase_id') or ''
        current_phase_num  = state.get('current_phase_num') or 0
        phase_gates        = state.get('phase_gates', {})
        blockers           = state.get('blockers', [])
        next_required      = state.get('next_required_action') or {}
        source_version     = state.get('source_version', {})
        venture_mode       = state.get('venture_mode', 'CONTINUE')

        current_gate = phase_gates.get(current_phase_id, {})
        phase_status = current_gate.get('status', 'NOT_STARTED')

        # ── Current position ──────────────────────────────────────────
        current_position = {
            'phase_id':      current_phase_id,
            'phase_number':  current_phase_num,
            'phase_status':  phase_status,
            'venture_mode':  venture_mode,
        }

        # ── What changed (last 5 state changes if available) ──────────
        what_changed = self._get_recent_changes(user_id, state)

        # ── Safety warnings (do_not_do_yet) ───────────────────────────
        # QF: Venture State owns do-not-do truth. Guidance only renders it.
        do_not_do_yet = state.get('not_ready_for', [])[:3]

        # ── Pending approvals ─────────────────────────────────────────
        pending_approvals_raw = UserAction.query.filter(
            UserAction.user_id == user_id,
            UserAction.approval_status == 'PROPOSED',
        ).order_by(UserAction.proposed_at.desc()).limit(5).all()
        pending_approvals = [
            {'id': a.id, 'title': a.title, 'action_type': a.action_type,
             'phase_id': a.phase_id, 'proposed_at': a.proposed_at.isoformat() if a.proposed_at else None}
            for a in pending_approvals_raw
        ]

        # ── Waiting items (EXECUTED + MANUAL_SEND_REQUIRED awaiting outcome) ──
        waiting_raw = UserAction.query.filter(
            UserAction.user_id == user_id,
            UserAction.approval_status.in_(['MANUAL_SEND_REQUIRED', 'EXECUTED']),
        ).order_by(UserAction.executed_at.desc().nullslast()).limit(5).all()
        waiting_items = [
            {'id': a.id, 'title': a.title, 'action_type': a.action_type,
             'status': a.approval_status,
             'next_follow_up_at': (a.outcome_data or {}).get('next_follow_up_at')}
            for a in waiting_raw
        ]

        # ── Stale items ───────────────────────────────────────────────
        stale_items = self._get_stale_items(state)

        # ── Outcome summary (from P3-2 data) ──────────────────────────
        outcome_summary = self._get_outcome_summary(user_id)

        # ── Direct evidence check ─────────────────────────────────────
        has_direct_evidence = EvidenceLedgerEntry.query.filter(
            EvidenceLedgerEntry.user_id == user_id,
            EvidenceLedgerEntry.strength.in_(['DIRECT', 'BEHAVIORAL']),
        ).first() is not None

        # ── Choose next responsible action (priority 1-7) ─────────────
        next_action = self._choose_next_action(
            user_id=user_id,
            state=state,
            blockers=blockers,
            stale_items=stale_items,
            pending_approvals=pending_approvals,
            waiting_items=waiting_items,
            has_direct_evidence=has_direct_evidence,
            next_required=next_required,
            phase_status=phase_status,
            current_phase_id=current_phase_id,
        )

        # TASK-02: Adapt language for user type (CEO §2.2, §2.5)
        user_type = state.get('user_type', 'STANDARD') or 'STANDARD'
        next_action = self._adapt_for_user_type(next_action, user_type)

        return {
            'current_position':       current_position,
            'what_changed':           what_changed,
            'next_responsible_action': next_action,
            'do_not_do_yet':          do_not_do_yet,
            'pending_approvals':      pending_approvals,
            'waiting_items':          waiting_items,
            'stale_items':            stale_items,
            'outcome_summary':        outcome_summary,
            'source_state_version':   source_version.get('inputs_hash') if isinstance(source_version, dict) else str(source_version or ''),
            'computed_at':            datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------
    def _choose_next_action(
        self,
        user_id: int,
        state: dict,
        blockers: list,
        stale_items: list,
        pending_approvals: list,
        waiting_items: list,
        has_direct_evidence: bool,
        next_required: dict,
        phase_status: str,
        current_phase_id: str,
    ) -> Dict[str, Any]:
        """
        Priority 1–7 selection of next responsible action.
        Returns a single dict with type, title, why_now, expected_effect,
        unlocks, blocked_by, and risk_reduced.
        """

        # Priority 0: Graduation — all 7 phases VALIDATED_COMPLETE
        # P0: Delegate to PostJourneyDecisionService for deterministic mode selection.
        # CEO §2.4: graduation is a transition into an operating mode, not a dead end.
        phase_gates = state.get('phase_gates', {})
        validated_count = sum(1 for g in phase_gates.values() if g.get('status') == 'VALIDATED_COMPLETE')
        if validated_count >= 7:
            try:
                from src.services.post_journey_decision_service import PostJourneyDecisionService
                pj = PostJourneyDecisionService().compute(user_id, state=state)
                nra = pj.get('next_responsible_action', {})
                return {
                    'type':             'CHOOSE_GRADUATION_MODE',
                    'title':            'All 7 phases validated — you have graduated the core journey',
                    'why_now':          pj.get('mode_reason') or (
                        'You have completed and validated all phases. '
                        'The question is no longer "should this venture exist?" — '
                        'it is "how do we operate, grow, and sustain it responsibly?"'
                    ),
                    'expected_effect':  f"Moves you into {pj.get('mode_label', 'your chosen operating mode')}.",
                    'unlocks':          ['post_journey_cockpit'],
                    'blocked_by':       [],
                    'risk_reduced':     'post_graduation_drift',
                    'priority':         0,
                    'journey_stage':    'POST_JOURNEY',
                    'graduation_status': pj.get('graduation_status'),
                    'graduation_label':  pj.get('graduation_label'),
                    'recommended_mode':  pj.get('recommended_mode'),
                    'mode_label':        pj.get('mode_label'),
                    'mode_description':  pj.get('mode_description'),
                    'phase7_decision':   pj.get('phase7_decision'),
                    'evidence_basis':    pj.get('evidence_basis', []),
                    'risk_basis':        pj.get('risk_basis', []),
                    'next_responsible_action': nra,
                    'graduation_modes': [
                        {'id': 'operations',    'label': 'Operations Mode',    'description': 'Run the venture — maintain processes, track tasks, update documents and delivery systems.', 'url': '/post-journey'},
                        {'id': 'growth',        'label': 'Growth Mode',        'description': 'Customer acquisition, partnerships, sales experiments, and scaling decisions.',              'url': '/evidence-ledger'},
                        {'id': 'funding',       'label': 'Funding Mode',       'description': 'Prepare investor, bank, grant, or donor materials. Check readiness before any outreach.',  'url': '/post-journey'},
                        {'id': 'optimization',  'label': 'Optimization Mode',  'description': 'Improve pricing, margin, delivery, automation, and operational efficiency.',               'url': '/post-journey'},
                        {'id': 'accountability','label': 'Accountability Mode', 'description': 'Weekly tasks, milestones, check-ins, and risk monitoring to stay on track.',              'url': '/action-center'},
                        {'id': 'monitoring',    'label': 'Monitoring Mode',    'description': 'Re-check market conditions, financial runway, compliance risks, and stale assumptions.',   'url': '/post-journey'},
                        {'id': 'new_venture',   'label': 'New Venture Mode',   'description': 'Start a new idea while reusing your founder profile and previous learning.',              'url': '/mode/new_venture'},
                    ],
                }
            except Exception:
                import logging as _logging
                _logging.getLogger(__name__).exception(
                    '[VentureGuidance] PostJourneyDecisionService failed, using static graduation'
                )
                return {
                    'type':             'CHOOSE_GRADUATION_MODE',
                    'title':            'All 7 phases validated — you have graduated the core journey',
                    'why_now':          (
                        'You have completed and validated all phases. '
                        'Choose the operating mode that fits your current priority.'
                    ),
                    'expected_effect':  'Moves you from the formation phase into your chosen operating mode.',
                    'unlocks':          ['operations_mode'],
                    'blocked_by':       [],
                    'risk_reduced':     'post_graduation_drift',
                    'priority':         0,
                    'graduation_modes': [
                        {'id': 'operations',    'label': 'Operations Mode',    'description': 'Run the venture.',                     'url': '/post-journey'},
                        {'id': 'growth',        'label': 'Growth Mode',        'description': 'Grow customers and revenue.',           'url': '/evidence-ledger'},
                        {'id': 'funding',       'label': 'Funding Mode',       'description': 'Seek funding.',                         'url': '/post-journey'},
                        {'id': 'optimization',  'label': 'Optimization Mode',  'description': 'Fix operations and efficiency.',        'url': '/post-journey'},
                        {'id': 'accountability','label': 'Accountability Mode', 'description': 'Stay on track with check-ins.',        'url': '/action-center'},
                        {'id': 'new_venture',   'label': 'New Venture Mode',   'description': 'Start a new venture.',                  'url': '/mode/new_venture'},
                    ],
                }

        # Priority 1: Hard stop / hard blocker
        hard_blockers = [b for b in blockers if b.get('level', 0) >= 3 or b.get('is_hard_stop')]
        if hard_blockers:
            b = hard_blockers[0]
            return {
                'type':            'RESOLVE_BLOCKER',
                'title':           b.get('description') or b.get('reason') or 'Resolve hard blocker',
                'why_now':         'A hard blocker is preventing all progress on this phase.',
                'expected_effect': 'Unblocks current phase and allows next steps.',
                'unlocks':         [current_phase_id],
                'blocked_by':      [b.get('reason', 'hard_blocker')],
                'risk_reduced':    'phase_stall',
                'priority':        1,
            }

        # Priority 2: Stale external-ready or stale evidence items
        critical_stale = [s for s in stale_items if s.get('is_critical')]
        if critical_stale:
            s = critical_stale[0]
            return {
                'type':            'REFRESH_STALE_ITEM',
                'title':           f'Refresh stale: {s.get("title", "document")}',
                'why_now':         'A stale document or evidence item is affecting your current path.',
                'expected_effect': 'Restores current knowledge to a fresh, trustworthy state.',
                'unlocks':         [],
                'blocked_by':      [],
                'risk_reduced':    'decision_staleness',
                'priority':        2,
            }

        # Priority 3: Pending approval
        if pending_approvals:
            a = pending_approvals[0]
            return {
                'type':            'APPROVE_PENDING_ACTION',
                'title':           f'Approve: {a["title"] or a["action_type"]}',
                'why_now':         'An action is waiting for your approval before it can proceed.',
                'expected_effect': 'Enables the action to be executed.',
                'unlocks':         [a['action_type']],
                'blocked_by':      [],
                'risk_reduced':    'approval_queue',
                'priority':        3,
                'action_id':       a['id'],
            }

        # Priority 4: Waiting follow-up/outcome recording
        if waiting_items:
            w = waiting_items[0]
            return {
                'type':            'RECORD_OUTCOME',
                'title':           f'Record outcome: {w["title"] or w["action_type"]}',
                'why_now':         'You have an executed action waiting for an outcome. Recording it improves guidance.',
                'expected_effect': 'Updates your venture learning and feeds back into state.',
                'unlocks':         ['evidence', 'next_action'],
                'blocked_by':      [],
                'risk_reduced':    'missing_feedback_loop',
                'priority':        4,
                'action_id':       w['id'],
            }

        # Priority 5: Missing direct evidence for next gate
        if not has_direct_evidence and current_phase_id in ('market_research', 'business_pillars'):
            return {
                'type':            'ADD_DIRECT_EVIDENCE',
                'title':           'Add real-world evidence to support your assumptions',
                'why_now':         'You have no direct or behavioral evidence. Phase gates require it.',
                'expected_effect': 'Unlocks phase validation and reduces market risk.',
                'unlocks':         ['phase_validation', 'next_phase'],
                'blocked_by':      ['missing_direct_evidence'],
                'risk_reduced':    'market_validity',
                'priority':        5,
            }

        # Priority 6: Current unlocked phase task (from VentureState.next_required_action)
        if next_required:
            return {
                'type':            next_required.get('type', 'NEXT_PHASE_TASK'),
                'title':           next_required.get('title', 'Continue current phase task'),
                'why_now':         next_required.get('reason') or 'This is the next required step for your current phase.',
                'expected_effect': next_required.get('expected_effect', 'Advances current phase.'),
                'unlocks':         next_required.get('unlocks', []),
                'blocked_by':      next_required.get('blockers', []),
                'risk_reduced':    next_required.get('risk_reduced', ''),
                'priority':        6,
            }

        # Priority 7: Re-entry review
        return {
            'type':            'REVIEW_CURRENT_PHASE',
            'title':           f'Review current phase: {current_phase_id or "current"}',
            'why_now':         'No specific next step detected. Review current phase for completeness.',
            'expected_effect': 'Ensures nothing is missed before advancing.',
            'unlocks':         [],
            'blocked_by':      [],
            'risk_reduced':    'oversight',
            'priority':        7,
        }

    # ------------------------------------------------------------------
    def _adapt_for_user_type(self, action: Dict[str, Any], user_type: str) -> Dict[str, Any]:
        """
        TASK-02: Replace generic startup language with user-type-specific language.
        Only mutates string fields: title, why_now, expected_effect.
        Returns action with user_type_adapted flag set.
        """
        replacements = _LANGUAGE_MAP.get(user_type, {})
        if not replacements:
            action['user_type_adapted'] = False
            return action
        for field in ('title', 'why_now', 'expected_effect'):
            if isinstance(action.get(field), str):
                for old, new in replacements.items():
                    action[field] = action[field].replace(old, new)
        action['user_type_adapted'] = True
        return action

    # ------------------------------------------------------------------
    def _get_stale_items(self, state: dict) -> List[Dict[str, Any]]:
        """Collect stale deliverables and stale evidence from state."""
        stale = []
        deliverables_raw = state.get('deliverables', {})
        if isinstance(deliverables_raw, dict):
            deliverables = list(deliverables_raw.values())
        else:
            deliverables = deliverables_raw if isinstance(deliverables_raw, list) else []

        for d in deliverables:
            if (
                d.get('status') == 'STALE'
                or d.get('effective_status') in ('STALE', 'OUTDATED')
                or bool(d.get('stale_reasons'))
                or d.get('is_stale')
                or d.get('stale')
            ):
                stale.append({
                    'item_type':   'deliverable',
                    'id':          d.get('id'),
                    'title':       d.get('title') or d.get('name') or 'Deliverable',
                    'phase':       d.get('phase'),
                    'stale_reason': d.get('stale_reason') or (d.get('stale_reasons')[0] if d.get('stale_reasons') else None),
                    'is_critical': bool(d.get('is_external_ready') or d.get('external_ready')),
                })

        return stale

    # ------------------------------------------------------------------
    def _get_recent_changes(self, user_id: int, state: dict) -> List[Dict[str, Any]]:
        """
        Return recent meaningful changes. Currently reads from VOS MetricRecords
        (most recent 5) as a proxy for what changed.
        """
        changes = []
        try:
            from src.models.vos_records import MetricRecord
            records = MetricRecord.query.filter_by(user_id=user_id).order_by(
                MetricRecord.recorded_at.desc().nullslast()
            ).limit(5).all()
            for r in records:
                changes.append({
                    'type':        r.metric_type,
                    'source':      r.event_source,
                    'recorded_at': r.recorded_at.isoformat() if r.recorded_at else None,
                })
        except Exception:
            pass
        return changes

    # ------------------------------------------------------------------
    def _get_outcome_summary(self, user_id: int) -> Dict[str, Any]:
        """Minimal outcome summary (reuses P3-2 logic directly)."""
        try:
            from src.models.user_action import UserAction
            actions_taken = UserAction.query.filter(
                UserAction.user_id == user_id,
                UserAction.approval_status.in_(['EXECUTED', 'OUTCOME_RECORDED']),
            ).count()
            outcomes_recorded = UserAction.query.filter(
                UserAction.user_id == user_id,
                UserAction.approval_status == 'OUTCOME_RECORDED',
            ).count()
            return {
                'actions_taken':     actions_taken,
                'outcomes_recorded': outcomes_recorded,
            }
        except Exception:
            return {}
