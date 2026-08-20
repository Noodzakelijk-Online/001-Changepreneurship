"""
TASK-04: change_impact_trigger.py
When a user re-submits a phase with materially different scores, create a
DecisionRecord (decision_type='CHANGE_IMPACT', status='OPEN') so that
ChangeImpactBanner on the frontend has something to display.

CEO §3.5: "When the user changes a key answer, surface what that change means
for existing work."

Usage:
    from src.services.change_impact_trigger import maybe_create_change_impact
    # Call BEFORE db.session.commit() in the phase submit route.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# What downstream outputs each phase affects when significantly changed.
_DOWNSTREAM: dict[int, list[str]] = {
    1: ['PHASE_2_CONCEPT', 'PHASE_3_MARKET', 'PHASE_4_PILLARS', 'PITCH_DECK', 'FINANCIAL_MODEL'],
    2: ['PHASE_3_MARKET', 'PHASE_4_PILLARS', 'PITCH_DECK'],
    3: ['PHASE_4_PILLARS', 'COMPETITIVE_POSITIONING'],
    4: ['PHASE_5_TESTING', 'PITCH_DECK', 'FINANCIAL_MODEL'],
}

# Minimum score delta to consider a re-submission "material".
_MIN_DELTA = 15


def maybe_create_change_impact(
    user_id: int,
    venture_id: int | None,
    phase: int,
    old_score: int,
    new_score: int,
    change_description: str,
) -> None:
    """
    Create a CHANGE_IMPACT DecisionRecord if |new_score - old_score| >= _MIN_DELTA.

    Non-blocking: all errors are caught and logged; the caller must NOT rely on
    this function succeeding in order to complete the phase submit.

    The caller is responsible for the final db.session.commit() — this function
    adds to the session without committing.
    """
    try:
        delta = abs((new_score or 0) - (old_score or 0))
        if delta < _MIN_DELTA:
            return

        affected = _DOWNSTREAM.get(phase, [])
        if not affected:
            return

        from src.models.vos_records import DecisionRecord
        from src.models.assessment import db

        # Deduplicate: skip if an unacknowledged CHANGE_IMPACT for this phase
        # already exists (within last 24 hours) to avoid banner spam.
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(hours=24)
        existing = (
            DecisionRecord.query
            .filter_by(user_id=user_id, decision_type='CHANGE_IMPACT', status='OPEN', phase=phase)
            .filter(DecisionRecord.created_at >= cutoff)
            .first()
        )
        if existing:
            logger.debug('[change_impact] skipping duplicate for user=%d phase=%d', user_id, phase)
            return

        severity = 4 if delta > 30 else 3
        rec = DecisionRecord(
            user_id=user_id,
            venture_id=venture_id,
            phase=phase,
            decision_text=change_description,
            decision_type='CHANGE_IMPACT',
            status='OPEN',
            rationale=json.dumps({
                'change_description': change_description,
                'score_delta': delta,
                'affected_outputs': affected,
                'severity': severity,
            }),
        )
        db.session.add(rec)
        logger.info('[change_impact] queued record user=%d phase=%d delta=%d', user_id, phase, delta)

    except Exception as exc:
        logger.error(
            '[change_impact] failed user_id=%d phase=%d '
            'error_type=%s — non-blocking',
            user_id,
            phase,
            type(exc).__name__,
        )
