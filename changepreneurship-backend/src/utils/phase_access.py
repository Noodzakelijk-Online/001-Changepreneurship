"""
phase_access.py — Backend phase write guard.

Provides a reusable helper that checks whether a user may write to a given phase.
All phase POST/PUT routes for phases 2-7 must call require_phase_unlocked() before
persisting any data.

Rule: Only VentureState phase_gates is the authority. Never use assessment progress,
frontend state, or hardcoded assumptions.
"""
from __future__ import annotations

import logging
from typing import Any

from flask import jsonify

logger = logging.getLogger(__name__)

# Phase 1 is always accessible — no gate check needed.
ALWAYS_ACCESSIBLE_PHASE = 'self_discovery'

# Human-readable phase names for error messages.
PHASE_NAMES: dict[str, str] = {
    'self_discovery':            'Self Discovery',
    'idea_discovery':            'Idea Discovery',
    'market_research':           'Market Research',
    'business_pillars':          'Business Pillars',
    'product_concept_testing':   'Product Concept Testing',
    'business_development':      'Business Development',
    'business_prototype_testing':'Business Prototype Testing',
}

ALLOWED_GATE_STATUSES = frozenset({
    'NOT_STARTED',
    'IN_PROGRESS',
    'DRAFT_COMPLETE',
    'VALIDATED_COMPLETE',
})


def _unavailable_access() -> dict[str, Any]:
    """Return one sanitized fail-closed verdict for invalid state."""
    return {
        'allowed': False,
        'gate': {
            'status': 'BLOCKED',
            'lock_reason': 'Phase access check unavailable. Please try again.',
            'unlock_conditions': [],
        },
    }


def get_phase_access(user_id: int, phase_id: str) -> dict[str, Any]:
    """
    Return access verdict for (user, phase_id) based on live VentureState.

    Returns:
        {
            'allowed': bool,
            'gate': dict,   # validated phase gate or sanitized denial gate
        }

    Transaction contract:
        This helper acquires the stable owner-row lock, then performs a fresh,
        non-committing gate computation. The caller must keep this transaction
        open through its mutation and final commit or rollback.
    """
    if phase_id not in PHASE_NAMES:
        return _unavailable_access()

    try:
        from src.models.assessment import lock_user_rows_for_update
        from src.services.venture_state_service import VentureStateService

        locked_users = lock_user_rows_for_update({user_id})
        if len(locked_users) != 1:
            return _unavailable_access()

        # Phase 1 has no prerequisite, but its writes still hold the owner fence
        # because its state is a prerequisite for Phase 2 authorization.
        if phase_id == ALWAYS_ACCESSIBLE_PHASE:
            return {'allowed': True, 'gate': {}}

        # A write decision must reflect current prerequisites while the shared
        # owner fence prevents concurrent prerequisite revocation.
        state = VentureStateService().compute_phase_gates_for_authorization(
            user_id
        )
        if not isinstance(state, dict) or '_error' in state:
            return _unavailable_access()

        phase_gates = state.get('phase_gates')
        if not isinstance(phase_gates, dict):
            return _unavailable_access()

        gate = phase_gates.get(phase_id)
        if not isinstance(gate, dict):
            return _unavailable_access()

        locked = gate.get('locked')
        blocked = gate.get('blocked')
        status = gate.get('status')
        if (
            locked is False
            and blocked is False
            and status in ALLOWED_GATE_STATUSES
        ):
            return {'allowed': True, 'gate': gate}
        if locked is True and blocked is True and status == 'BLOCKED':
            return {'allowed': False, 'gate': gate}
        return _unavailable_access()
    except Exception as exc:
        logger.error(
            '[PhaseAccess] get_phase_access failed '
            'user_id=%d phase_id=%s error_type=%s — denying (fail safe)',
            user_id,
            phase_id,
            type(exc).__name__,
        )
        # Fail safe: deny if we cannot determine the gate status.
        return _unavailable_access()


def require_phase_unlocked(user_id: int, phase_id: str):
    """
    Returns a (response, status_code) tuple if the phase is locked,
    or None if the phase is accessible.

    Usage in a route:
        locked = require_phase_unlocked(user.id, 'idea_discovery')
        if locked:
            return locked

    Returns:
        None if allowed.
        (jsonify response, 403) if locked.
    """
    access = get_phase_access(user_id, phase_id)
    if access['allowed']:
        return None

    gate = access['gate']
    phase_name = PHASE_NAMES.get(phase_id, phase_id)
    lock_reason = gate.get('lock_reason')
    if not isinstance(lock_reason, str) or not lock_reason.strip():
        lock_reason = (
            f'{phase_name} is locked. Complete the previous phase first.'
        )
    unlock_conditions = gate.get('unlock_conditions')
    if not (
        isinstance(unlock_conditions, list)
        and all(isinstance(item, str) for item in unlock_conditions)
    ):
        unlock_conditions = []
    return jsonify({
        'error': 'PHASE_LOCKED',
        'phase_id': phase_id,
        'phase_name': phase_name,
        'status': 'BLOCKED',
        'lock_reason': lock_reason,
        'unlock_conditions': unlock_conditions,
    }), 403


def venture_scoped_first(model, user_id: int, venture_id: int | None, order_col=None):
    """Query a phase record scoped to the active venture with unscoped fallback."""
    def _fetch(query):
        if order_col is not None:
            query = query.order_by(order_col)
        return query.first()

    if venture_id is not None:
        scoped = _fetch(model.query.filter_by(user_id=user_id, venture_id=venture_id))
        if scoped is not None:
            return scoped
        legacy = _fetch(model.query.filter_by(user_id=user_id, venture_id=None))
        if legacy is not None:
            return legacy
    return _fetch(model.query.filter_by(user_id=user_id))
