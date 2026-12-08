"""
VentureCockpitService — P3-1 shared snapshot helper
==============================
Builds the CEO-grade cockpit snapshot from canonical backend sources.

Used by deliverable readiness checks; no public cockpit HTTP route is registered.

Returns a structured view designed for 30-second situational awareness:
  - current state (phase, mode)
  - validated vs draft count
  - top blockers (max 3)
  - next responsible action
  - evidence quality summary
  - stale deliverables
  - external-ready deliverables
  - do-not-do-yet warnings

All data comes from VentureStateService, EvidenceLedgerEntry, UserAction.
No frontend-only truth is used.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Evidence strengths that count for the "proven" category
_DRAFT_STRENGTHS = {'BELIEF', 'OPINION', 'DESK_RESEARCH', 'AI_RESEARCH', 'INDIRECT'}

# Max items per cockpit list section
_MAX_BLOCKERS = 3
_MAX_STALE = 5
_MAX_EXTERNAL_READY = 5
_MAX_DO_NOT_DO = 3
_MAX_ACTIONS = 1   # CEO wants ONE next action, not a list


class VentureCockpitService:
    """
    Assembles the CEO cockpit view from canonical sources.

    Usage:
        svc = VentureCockpitService()
        cockpit = svc.build(user_id)
    """

    def build(self, user_id: int) -> Dict[str, Any]:
        """
        Build the cockpit snapshot for user_id.
        Returns a structured dict suitable for JSON serialisation.
        """
        from src.services.venture_state_service import VentureStateService
        from src.models.ecosystem import EvidenceLedgerEntry
        from src.models.user_action import UserAction

        state = VentureStateService().get_or_compute(user_id)

        current_phase_id = state.get('current_phase_id')
        current_phase = state.get('current_phase')
        venture_mode = state.get('venture_mode', 'CONTINUE')
        phase_gates = state.get('phase_gates', {})
        blockers = state.get('blockers', [])
        evidence_summary = state.get('evidence_summary', {})
        deliverables_raw = state.get('deliverables', {})
        # deliverables is a dict keyed by phase_key (e.g. 'phase_1', 'phase_2')
        # Normalise to a flat list of dicts
        if isinstance(deliverables_raw, dict):
            deliverables = list(deliverables_raw.values())
        else:
            deliverables = deliverables_raw if isinstance(deliverables_raw, list) else []
        next_action = state.get('next_required_action')
        venture_id = state.get('venture_id')

        # ── Evidence quality ──────────────────────────────────────────
        evidence_entries = EvidenceLedgerEntry.query.filter_by(user_id=user_id).all()
        validated_count = sum(
            1 for e in evidence_entries if e.counts_for_direct_gate
        )
        draft_count = sum(
            1 for e in evidence_entries if e.strength in _DRAFT_STRENGTHS
        )
        stale_evidence = [
            e for e in evidence_entries if e.is_stale
        ]

        # ── Phase counts ─────────────────────────────────────────────
        validated_phases = state.get('validated_complete_phases', [])
        draft_phases = state.get('draft_complete_phases', [])

        # ── Top blockers (max 3, sorted by level desc) ────────────────
        sorted_blockers = sorted(blockers, key=lambda b: b.get('level', 0), reverse=True)
        top_blockers = sorted_blockers[:_MAX_BLOCKERS]

        # ── Stale deliverables ────────────────────────────────────────
        stale_deliverables = [
            {
                'id': d.get('id'),
                'title': d.get('title') or d.get('name') or 'Deliverable',
                'phase': d.get('phase'),
                'stale_reason': d.get('stale_reason') or (d.get('stale_reasons')[0] if d.get('stale_reasons') else None),
                'stale_since': d.get('stale_since'),
            }
            for d in deliverables
            if (
                d.get('status') == 'STALE'
                or d.get('effective_status') in ('STALE', 'OUTDATED')
                or bool(d.get('stale_reasons'))
                or d.get('is_stale')
                or d.get('stale')
            )
        ][:_MAX_STALE]

        # ── External-ready deliverables ───────────────────────────────
        external_ready = [
            {
                'id': d.get('id'),
                'title': d.get('title') or d.get('name') or 'Deliverable',
                'phase': d.get('phase'),
                'external_ready_at': d.get('external_ready_at'),
            }
            for d in deliverables
            if d.get('is_external_ready') or d.get('external_ready')
        ][:_MAX_EXTERNAL_READY]

        # ── Next responsible action ───────────────────────────────────
        next_action_summary = None
        if next_action:
            next_action_summary = {
                'action_id': next_action.get('action_id') or next_action.get('id'),
                'action_type': next_action.get('action_type') or next_action.get('type'),
                'title': next_action.get('title') or next_action.get('label'),
                'phase_id': next_action.get('phase_id') or current_phase_id,
                'rationale': next_action.get('rationale') or next_action.get('reason'),
                'approval_status': next_action.get('approval_status') or 'PROPOSED',
                'urgency': next_action.get('urgency') or 'NORMAL',
            }
        else:
            # Fall back: find the oldest open PROPOSED or APPROVED action
            open_action = (
                UserAction.query
                .filter(
                    UserAction.user_id == user_id,
                    UserAction.approval_status.in_(['PROPOSED', 'APPROVED']),
                    UserAction.is_stale.is_(False),
                )
                .order_by(UserAction.proposed_at.asc())
                .first()
            )
            if open_action:
                next_action_summary = {
                    'action_id': open_action.id,
                    'action_type': open_action.action_type,
                    'title': open_action.title,
                    'phase_id': open_action.phase_id,
                    'rationale': open_action.rationale,
                    'approval_status': open_action.approval_status,
                    'urgency': 'HIGH' if open_action.approval_status == 'APPROVED' else 'NORMAL',
                }

        # ── Do-not-do-yet warnings ────────────────────────────────────
        # QF: Venture State owns not-ready/do-not-do truth. Cockpit must not
        # compute a competing warning list.
        do_not_do = (state.get('not_ready_for') or [])[:_MAX_DO_NOT_DO]

        # ── Evidence quality summary ──────────────────────────────────
        evidence_quality = {
            'total': len(evidence_entries),
            'validated_count': validated_count,
            'draft_count': draft_count,
            'stale_count': len(stale_evidence),
            'strength_breakdown': _strength_breakdown(evidence_entries),
        }

        return {
            'user_id': user_id,
            'venture_id': venture_id,
            'current_phase': current_phase,
            'current_phase_id': current_phase_id,
            'venture_mode': venture_mode,
            'validated_phase_count': len(validated_phases),
            'draft_phase_count': len(draft_phases),
            'validated_phases': validated_phases,
            'draft_phases': draft_phases,
            'top_blockers': top_blockers,
            'next_action': next_action_summary,
            'evidence_quality': evidence_quality,
            'stale_deliverables': stale_deliverables,
            'external_ready_deliverables': external_ready,
            'do_not_do_warnings': do_not_do,
            'computed_at': datetime.utcnow().isoformat(),
        }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _strength_breakdown(entries) -> Dict[str, int]:
    """Returns {strength: count} for all evidence entries."""
    breakdown: Dict[str, int] = {}
    for e in entries:
        s = e.strength or 'UNKNOWN'
        breakdown[s] = breakdown.get(s, 0) + 1
    return breakdown


def _build_do_not_do_warnings(
    current_phase: Optional[int],
    phase_gates: Dict[str, Any],
    validated_phases: List[int],
    evidence_summary: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    CEO-doc doctrine: these are the most common premature actions founders take.
    Returns a list of warnings for things the user should NOT do yet.
    """
    warnings: List[Dict[str, Any]] = []

    if current_phase is None:
        return warnings

    # Do not pitch investors before Phase 5 (Business Development) is validated
    if current_phase < 6:
        warnings.append({
            'warning_type': 'PREMATURE_INVESTOR_PITCH',
            'title': 'Do not pitch investors yet',
            'reason': (
                'Phase 5 (Business Development) must be validated before seeking investment. '
                'You are in Phase ' + str(current_phase) + '.'
            ),
            'blocking_phase': 5,
        })

    # Do not build a prototype before Phase 4 is validated
    if current_phase < 5 and 4 not in validated_phases:
        warnings.append({
            'warning_type': 'PREMATURE_PROTOTYPE',
            'title': 'Do not build the full product yet',
            'reason': (
                'Phase 4 (Business Pillars) must be validated before product development. '
                'Build assumptions, not products, at this stage.'
            ),
            'blocking_phase': 4,
        })

    # Do not skip market validation if Phase 3 is not validated
    if current_phase >= 3 and 3 not in validated_phases:
        direct_or_behavioral = evidence_summary.get('direct_or_behavioral_count', 0)
        if direct_or_behavioral == 0:
            warnings.append({
                'warning_type': 'MISSING_DIRECT_EVIDENCE',
                'title': 'Do not advance without direct market evidence',
                'reason': (
                    'Phase 3 (Market Research) requires at least one DIRECT or BEHAVIORAL '
                    'evidence entry. You have zero qualifying evidence.'
                ),
                'blocking_phase': 3,
            })

    return warnings
