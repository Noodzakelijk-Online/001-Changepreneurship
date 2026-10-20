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
  code, severity (HIGH/MEDIUM/LOW), reason, blocks (list),
  allowed_actions (list), unlock_condition
"""
import logging
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

_ALLOWED_ACTIONS_BY_CODE = {
    'DO_NOT_CONTACT_INVESTORS_YET': [
        'Continue internal planning and customer/market validation before investor outreach.',
    ],
    'DO_NOT_BUILD_PRODUCT_YET': [
        'Conduct customer discovery and low-cost manual validation.',
    ],
    'DO_NOT_SPEND_ON_BRANDING_YET': [
        'Explore positioning and customer language without committing branding spend.',
    ],
    'DO_NOT_BUILD_COMPLEX_TECH_YET': [
        'Test the workflow manually or with a low-cost/no-code prototype.',
    ],
    'DO_NOT_HIRE_TEAM_YET': [
        'Document operating needs and validate the workflow before hiring.',
    ],
    'DO_NOT_LAUNCH_YET': [
        'Continue permitted internal prototype testing and resolve test feedback.',
    ],
    'DO_NOT_TREAT_AI_AS_VALIDATION': [
        'Use AI research as a hypothesis and gather direct or behavioral customer evidence.',
    ],
    'FOUNDER_SPEND_GATE_REQUIRED': [
        'Use free or low-cost manual validation and planning before paid build work.',
    ],
    'FOUNDER_NO_CODE_FIRST': [
        'Map the workflow manually and test it with no-code methods before custom development.',
    ],
    'FOUNDER_COMPLIANCE_REVIEW_REQUIRED': [
        'Continue non-regulated internal planning and obtain professional compliance review.',
    ],
    'GET_PROFESSIONAL_ADVICE_FIRST': [
        'Continue non-regulated internal planning and obtain professional compliance review.',
    ],
}
_DEFAULT_ALLOWED_ACTIONS = [
    'No additional action is pre-approved by this warning; continue only with steps whose own phase, consent, and safety gates are satisfied.',
]
_ALLOWED_ACTIONS_NOTE = (
    'These suggestions do not bypass another phase gate, consent requirement, or safety check.'
)


class VentureSafetyGuidanceService:
    """
    P7-2: Deterministic safety guidance from venture state.
    """

    def get_warnings(self, user_id: int) -> dict:
        """
        Compute what-not-to-do-yet warnings for the user.

        Returns:
          {
            warnings: [ { code, severity, reason, blocks, allowed_actions,
                          allowed_actions_note, unlock_condition } ],
            count, computed_at,
          }
        """
        try:
            from src.services.venture_state_service import VentureStateService

            state = VentureStateService().get_or_compute(user_id)
            warnings = []
            for warning in state.get('not_ready_for', []):
                if not isinstance(warning, dict):
                    continue
                normalized = dict(warning)
                existing_actions = normalized.get('allowed_actions')
                if not isinstance(existing_actions, list) or not existing_actions:
                    normalized['allowed_actions'] = list(
                        _ALLOWED_ACTIONS_BY_CODE.get(
                            normalized.get('code'), _DEFAULT_ALLOWED_ACTIONS
                        )
                    )
                # Normalize the warning's five user-facing elements while
                # retaining the legacy fields consumed by existing clients.
                # VentureState currently calls the blocked item `activity`
                # and the unlock condition `cleared_by`.
                blocks = normalized.get('blocks')
                if not isinstance(blocks, list):
                    activity = normalized.get('activity')
                    blocks = [activity] if isinstance(activity, str) and activity else []
                normalized['blocks'] = blocks
                if not normalized.get('unlock_condition'):
                    normalized['unlock_condition'] = normalized.get('cleared_by')
                normalized['allowed_actions_note'] = _ALLOWED_ACTIONS_NOTE
                warnings.append(normalized)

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
