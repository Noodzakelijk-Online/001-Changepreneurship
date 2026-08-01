"""
ActionExecutionPolicyService — P2-1

Evaluates whether an approved action can be executed live through an existing
ExternalConnection, and returns an honest policy result.

CEO (Section 13.2): "No action on an external platform without a
connected/approved account or explicit manual mode selection."

This service does NOT execute anything. It only inspects the connection state
and returns a policy dict that the caller embeds in the execution artifact.

Policy result shape:
{
    "execution_mode":    "MANUAL_SEND_REQUIRED | CONNECTION_REQUIRED | DRAFT_ONLY | LIVE_EXTERNAL_SEND",
    "can_execute_live":  False,
    "blocked_reason":    "missing_connection | missing_outreach_consent | insufficient_permission | token_expired | no_live_executor | stale_action",
    "required_platform": "EMAIL",          # or None if no platform required
    "required_permission": "SEND",         # or None
    "connection_id":     None,             # set when a matching connection exists
    "connection_status": None,             # human-readable status of matched connection
}

Rules (checked in order):
  1. Stale action              → execution_mode = MANUAL_SEND_REQUIRED, blocked_reason = stale_action
  2. No platform required      → execution_mode = MANUAL_SEND_REQUIRED, blocked_reason = no_live_executor
  3. No active connection      → execution_mode = CONNECTION_REQUIRED,   blocked_reason = missing_connection
  4. Insufficient permission   → execution_mode = CONNECTION_REQUIRED,   blocked_reason = insufficient_permission
  5. Token expired             → execution_mode = CONNECTION_REQUIRED,   blocked_reason = token_expired
  6. No live executor wired    → execution_mode = MANUAL_SEND_REQUIRED,  blocked_reason = no_live_executor
     (connection exists but LIVE_EXECUTABLE_TYPES does not include this action type)
  7. No outreach consent       → execution_mode = DRAFT_ONLY, blocked_reason = missing_outreach_consent

Note: Rule 6 is the correct state for P2-1. Connection exists and is healthy, but we have
not yet wired a real executor. The system must still be honest — can_execute_live = False.
"""
import logging

from src.utils.operator_safety_stop import (
    EXTERNAL_ACTIONS,
    guidance_for,
    is_capability_stopped,
)

logger = logging.getLogger(__name__)

# Map action types to their required platform and minimum permission.
# Add entries as real executors become available.
_ACTION_PLATFORM_MAP: dict[str, tuple[str, str]] = {
    # (platform, minimum_permission)
    'SEND_VALIDATION_OUTREACH': ('EMAIL', 'SEND'),
    'VALIDATION_OUTREACH':      ('EMAIL', 'SEND'),
    'SEND_MESSAGE':             ('EMAIL', 'SEND'),
    'SEND_OUTREACH':            ('EMAIL', 'SEND'),
    'DRAFT_OUTREACH':           ('EMAIL', 'DRAFT'),
    'DRAFT_FOLLOWUP':           ('EMAIL', 'DRAFT'),
    'SEARCH_MENTORS':           ('MICROMENTOR', 'READ_ONLY'),
    'POST_CONTENT':             ('LINKEDIN', 'SEND'),
}


def _required_platform_and_perm(action) -> tuple[str | None, str | None]:
    """
    Return (platform, required_permission) for an action.

    Priority:
      1. action.external_platform (set at propose time if caller knew)
      2. _ACTION_PLATFORM_MAP lookup by action_type
      3. None, None (no platform required)
    """
    if getattr(action, 'external_platform', None):
        plat = action.external_platform
        # Default to SEND permission if only platform is known
        perm = _ACTION_PLATFORM_MAP.get(action.action_type, (plat, 'SEND'))[1]
        return plat, perm
    return _ACTION_PLATFORM_MAP.get(action.action_type, (None, None))


class ActionExecutionPolicyService:
    """
    Evaluates execution eligibility for an approved action.
    Does NOT mutate any DB state.
    """

    def evaluate(self, action, user_id: int) -> dict:
        """
        Return an honest policy result for the given action and user.

        Parameters
        ----------
        action : UserAction
            The action to evaluate. Must already be fetched from DB.
        user_id : int
            The user who owns the action.

        Returns
        -------
        dict with keys: execution_mode, can_execute_live, blocked_reason,
                        required_platform, required_permission,
                        connection_id, connection_status
        """
        from src.models.user_action import LIVE_EXECUTABLE_TYPES

        base = {
            'can_execute_live':    False,
            'connection_id':       None,
            'connection_status':   None,
            'required_platform':   None,
            'required_permission': None,
        }

        # Rule 1 — stale action
        if getattr(action, 'is_stale', False):
            return {**base,
                    'execution_mode': 'MANUAL_SEND_REQUIRED',
                    'blocked_reason': 'stale_action'}

        required_platform, required_perm = _required_platform_and_perm(action)
        base['required_platform'] = required_platform
        base['required_permission'] = required_perm

        # An operator stop overrides every currently live executor, including
        # the deterministic sandbox boundary, without disabling manual work.
        if (
            action.action_type in LIVE_EXECUTABLE_TYPES
            and is_capability_stopped(EXTERNAL_ACTIONS)
        ):
            return {
                **base,
                'execution_mode': 'MANUAL_SEND_REQUIRED',
                'blocked_reason': 'operator_safety_stop',
                'operator_guidance': guidance_for(EXTERNAL_ACTIONS),
                'retryable': True,
            }

        # P2-3: SANDBOX_OUTREACH is an internal executor — no ExternalConnection needed.
        # When SANDBOX_EXECUTOR_ENABLED is true, it is in LIVE_EXECUTABLE_TYPES and can
        # execute immediately without a platform connection.
        if action.action_type == 'SANDBOX_OUTREACH' and action.action_type in LIVE_EXECUTABLE_TYPES:
            return {**base,
                    'execution_mode':    'LIVE_EXTERNAL_SEND',
                    'can_execute_live':  True,
                    'blocked_reason':    None,
                    'required_platform': 'SANDBOX',
                    'required_permission': 'INTERNAL',
                    'connection_status': 'SANDBOX_INTERNAL_ENDPOINT'}

        # Rule 2 — no platform required (internal action types)
        if not required_platform:
            return {**base,
                    'execution_mode': 'MANUAL_SEND_REQUIRED',
                    'blocked_reason': 'no_live_executor'}

        # Check for a connection matching the required platform
        connection = self._find_best_connection(user_id, required_platform)

        # Rule 3 — no connection at all
        if connection is None:
            return {**base,
                    'execution_mode': 'CONNECTION_REQUIRED',
                    'blocked_reason': 'missing_connection'}

        base['connection_id'] = connection.id
        base['connection_status'] = connection.connection_status

        # Rule 4 — connection exists but is not active
        if not connection.is_active():
            reason = 'token_expired' if (
                connection.expires_at and
                connection.expires_at < _utcnow()
            ) else 'missing_connection'
            return {**base,
                    'execution_mode': 'CONNECTION_REQUIRED',
                    'blocked_reason': reason}

        # Rule 5 — insufficient permission
        if required_perm and not connection.can_perform(required_perm):
            return {**base,
                    'execution_mode': 'CONNECTION_REQUIRED',
                    'blocked_reason': 'insufficient_permission'}

        # Rule 6 — connection is healthy but no live executor wired yet
        if action.action_type not in LIVE_EXECUTABLE_TYPES:
            return {**base,
                    'execution_mode': 'MANUAL_SEND_REQUIRED',
                    'blocked_reason': 'no_live_executor'}

        # Approval and a healthy connection do not replace explicit consent to
        # contact an external party. Sandbox execution stays internal.
        if action.action_type != 'SANDBOX_OUTREACH':
            from src.models.data_consent_log import (
                CATEGORY_ACCOUNT_CONN,
                CATEGORY_OUTREACH,
                get_user_consent_status,
            )

            consent = get_user_consent_status(user_id)
            missing = [
                category
                for category in (CATEGORY_ACCOUNT_CONN, CATEGORY_OUTREACH)
                if not consent.get(category, False)
            ]
            if missing:
                blocked_reason = (
                    'missing_outreach_consent'
                    if CATEGORY_OUTREACH in missing
                    else 'missing_account_connection_consent'
                )
                return {
                    **base,
                    'execution_mode': 'DRAFT_ONLY',
                    'blocked_reason': blocked_reason,
                    'consent_required': missing,
                    'retryable': False,
                }

        # Live execution is possible
        return {**base,
                'execution_mode':  'LIVE_EXTERNAL_SEND',
                'can_execute_live': True,
                'blocked_reason':  None}

    # ------------------------------------------------------------------

    def _find_best_connection(self, user_id: int, platform: str):
        """
        Return the best matching ExternalConnection for the user+platform.

        Preference: ACTIVE first, then any other status.
        Returns None if no connection exists for this platform.
        """
        try:
            from src.models.external_connection import ExternalConnection, STATUS_ACTIVE
            connections = (
                ExternalConnection.query
                .filter_by(user_id=user_id, platform=platform)
                .all()
            )
            if not connections:
                return None
            # Prefer ACTIVE connections
            active = [c for c in connections if c.connection_status == STATUS_ACTIVE]
            return active[0] if active else connections[0]
        except Exception:
            logger.warning(
                '[ActionExecutionPolicy] Could not query connections user_id=%d platform=%s',
                user_id, platform
            )
            return None


def _utcnow():
    from datetime import datetime
    return datetime.utcnow()
