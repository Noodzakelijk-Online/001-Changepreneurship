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
from typing import Any, Dict, Optional, Tuple

from flask import jsonify

logger = logging.getLogger(__name__)

# Phase 1 is always accessible — no gate check needed.
ALWAYS_ACCESSIBLE_PHASE = 'self_discovery'

# Human-readable phase names for error messages.
PHASE_NAMES: Dict[str, str] = {
    'self_discovery':            'Self Discovery',
    'idea_discovery':            'Idea Discovery',
    'market_research':           'Market Research',
    'business_pillars':          'Business Pillars',
    'product_concept_testing':   'Product Concept Testing',
    'business_development':      'Business Development',
    'business_prototype_testing':'Business Prototype Testing',
}


def get_phase_access(user_id: int, phase_id: str) -> Dict[str, Any]:
    """
    Return access verdict for (user, phase_id) based on live VentureState.

    Returns:
        {
            'allowed': bool,
            'gate': dict,   # the phase gate from VentureState (may be empty)
        }
    """
    if phase_id == ALWAYS_ACCESSIBLE_PHASE:
        return {'allowed': True, 'gate': {}}

    try:
        from src.services.venture_state_service import VentureStateService
        state = VentureStateService().get_or_compute(user_id)
        gate = state.get('phase_gates', {}).get(phase_id, {})
        locked = bool(gate.get('locked')) or gate.get('status') == 'BLOCKED'
        return {
            'allowed': not locked,
            'gate': gate,
        }
    except Exception as exc:
        logger.error(
            '[PhaseAccess] get_phase_access failed '
            'user_id=%d phase_id=%s error_type=%s — denying (fail safe)',
            user_id,
            phase_id,
            type(exc).__name__,
        )
        # Fail safe: deny if we cannot determine the gate status.
        return {
            'allowed': False,
            'gate': {'lock_reason': 'Phase access check unavailable. Please try again.'},
        }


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
    return jsonify({
        'error': 'PHASE_LOCKED',
        'phase_id': phase_id,
        'phase_name': phase_name,
        'status': gate.get('status', 'BLOCKED'),
        'lock_reason': gate.get('lock_reason', f'{phase_name} is locked. Complete the previous phase first.'),
        'unlock_conditions': gate.get('unlock_conditions', []),
    }), 403
