"""
Venture Safety Guidance Service — P7-2
=======================================

Generates platform-wide "What Not To Do Yet" warnings based on venture state.

These are deterministic backend warnings — never AI-generated, never overrideable by AI.

Warning codes:
  DO_NOT_BUILD_PRODUCT_YET        — Phase 3 lacks direct evidence
  DO_NOT_CONTACT_INVESTORS_YET    — Phase < 6 (not enough validated phases)
  DO_NOT_SPEND_ON_BRANDING_YET    — Phase < 5 (concept not tested)
  DO_NOT_LAUNCH_YET               — Phase < 7 (prototype not tested)
  DO_NOT_TREAT_AI_AS_VALIDATION   — AI research evidence present but no direct evidence
  DO_NOT_TREAT_NO_RESPONSE_AS_INVALID — outreach actions sent but no outcome recorded
  DO_NOT_BUILD_COMPLEX_TECH_YET   — Phase < 5 (concept not validated)
  DO_NOT_HIRE_TEAM_YET            — Phase < 6 (business environment not set)

Each warning includes:
  code, severity (HIGH/MEDIUM/LOW), reason, blocks (list), unlock_condition
"""
import logging
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)


class VentureSafetyGuidanceService:
    """
    P7-2: Deterministic safety guidance from venture state.
    """

    def get_warnings(self, user_id: int) -> dict:
        """
        Compute what-not-to-do-yet warnings for the user.

        Returns:
          {
            warnings: [ { code, severity, reason, blocks, unlock_condition } ],
            count, computed_at,
          }
        """
        try:
            from src.services.venture_state_service import VentureStateService

            state = VentureStateService().get_or_compute(user_id)
            warnings = state.get('not_ready_for', [])

            return {
                'warnings': warnings,
                'count': len(warnings),
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }

        except Exception as exc:
            logger.error(
                '[VentureSafety] get_warnings failed '
                'user_id=%d error_type=%s',
                user_id,
                type(exc).__name__,
            )
            return {
                'warnings': [],
                'count': 0,
                'error': 'safety guidance computation failed',
                'computed_at': datetime.now(timezone.utc).isoformat(),
            }
