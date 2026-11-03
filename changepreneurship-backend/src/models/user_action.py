"""
UserAction and BlockerEvent models ΓÇö Sprint 2.

UserAction: Trusted Action System state machine (CEO Section 13.2).

MVP canonical lifecycle (P0-1):
  PROPOSED → APPROVED → EXECUTING → EXECUTED → OUTCOME_RECORDED
  PROPOSED → APPROVED → MANUAL_SEND_REQUIRED → EXECUTED → OUTCOME_RECORDED
  PROPOSED → APPROVED → CONNECTION_REQUIRED
  PROPOSED → APPROVED → DRAFT_ONLY
  Any open state → CANCELLED / STALE
  Any open state → FAILED

Legacy compat (not created in new code, but existing DB rows drain through):
  REVIEWED → APPROVED / STALE / CANCELLED
  QUEUED   → EXECUTING / EXECUTED / STALE / CANCELLED / FAILED
  EXPIRED, REJECTED — terminal

BlockerEvent: Immutable audit record of every blocker activation.
  Written by Layer 1 (Rule Engine / PathDecisionEngine).
  Never deleted ΓÇö resolved_at is set when blocker is cleared.
"""
import hashlib
import json
import os as _os
from datetime import UTC, datetime

from src.models.assessment import db


# ---------------------------------------------------------------------------
# UserAction
# ---------------------------------------------------------------------------
# Valid state transitions ΓÇö enforced in service layer
# P0-1: MVP canonical lifecycle — no REVIEWED or QUEUED in new code paths.
VALID_TRANSITIONS = {
    # ── MVP canonical lifecycle ─────────────────────────────────────────────
    'PROPOSED':              {'APPROVED', 'CANCELLED', 'STALE', 'FAILED'},
    'APPROVED':              {
        'EXECUTING',
        'MANUAL_SEND_REQUIRED',   # P0-2: no real executor — user must confirm
        'CONNECTION_REQUIRED',    # needs Gmail/LinkedIn/etc. connection first
        'DRAFT_ONLY',             # system can prepare a draft, but not send
        'CANCELLED',
        'STALE',
        'FAILED',
    },
    'EXECUTING':             {'EXECUTED', 'FAILED'},
    'MANUAL_SEND_REQUIRED':  {'EXECUTED', 'CANCELLED', 'STALE', 'FAILED'},
    'CONNECTION_REQUIRED':   {'CANCELLED', 'STALE', 'FAILED'},
    'DRAFT_ONLY':            {'CANCELLED', 'STALE', 'FAILED'},
    'EXECUTED':              {'OUTCOME_RECORDED', 'FAILED'},
    'OUTCOME_RECORDED':      set(),   # terminal
    'FAILED':                set(),   # terminal
    'CANCELLED':             set(),   # terminal
    'STALE':                 {'CANCELLED'},
    # ── Legacy compat: not created in new code, but existing DB rows must drain ──
    'REVIEWED':              {'APPROVED', 'STALE', 'CANCELLED'},
    'QUEUED':                {'EXECUTING', 'EXECUTED', 'STALE', 'CANCELLED', 'FAILED'},
    'EXPIRED':               set(),   # terminal
    'REJECTED':              set(),   # terminal
}

# P0-4: Legacy statuses — may be read/drained but NEVER created in new code paths.
# No service/route may call action.transition('REVIEWED'), transition('QUEUED'), etc.
LEGACY_STATUSES: set[str] = {'REVIEWED', 'QUEUED', 'EXPIRED', 'REJECTED'}

# Actions that require explicit user approval (CEO Section 13.2)
REQUIRES_APPROVAL = {
    'SEND_MESSAGE',
    'SUBMIT_APPLICATION',
    'CHANGE_PROFILE',
    'SEND_OUTREACH',
    'POST_CONTENT',
    'HIGH_IMPACT_ACTION',
    # Sprint 1: execution spine actions
    'SEND_VALIDATION_OUTREACH',
    'VALIDATE_PHASE',
    'RESOLVE_BLOCKER',
    # S2-2: canonical CEO-doc action types that involve customer/external contact
    'VALIDATION_OUTREACH',
    # User-facing review actions — founder must explicitly acknowledge before platform executes
    'SYNC_CANONICAL_ARTIFACT',
    # P0 post-journey actions that require explicit founder approval
    'CREATE_90_DAY_OPERATING_PLAN',
    'APPROVE_OPERATING_MODE',
    'DOCUMENT_OPERATING_PROCEDURES',
    'REVIEW_FUNDING_READINESS',
    'DEFINE_PIVOT_HYPOTHESIS',
    'REVIEW_CLOSURE_OR_PIVOT',
}

# Actions that are always automatic (drafts, reads, searches)
AUTO_APPROVE = {
    'DRAFT_DOCUMENT',
    'SEARCH_MENTORS',
    'DRAFT_OUTREACH',
    'DRAFT_FOLLOWUP',
    'IMPROVE_PROFILE_SUGGESTION',
    # Sprint 1: generated content (no external sending)
    'CONTINUE_PHASE',
    'START_PHASE',
    'ADD_EVIDENCE',
    'ADD_DIRECT_EVIDENCE',
    # S2-2: canonical CEO-doc types that are internal / non-sending
    'ADD_REQUIRED_EVIDENCE',
    'RESOLVE_BLOCKER',
    # SYNC_CANONICAL_ARTIFACT moved to REQUIRES_APPROVAL (user-facing review action)
    'GENERATE_MISSING_DELIVERABLE',
    'REVIEW_STALE_DELIVERABLE',
    'RECORD_EXTERNAL_OUTCOME',
    # P0 post-journey automated actions
    'SCHEDULE_ACCOUNTABILITY_CHECKIN',
    'GENERATE_EXPORT_PACKAGE',
    'PREPARE_MENTOR_OUTREACH',
    'RECORD_OUTCOME',
    'REGENERATE_PHASE7_REPORT',
}

# P0-2: Action types with real live executors (external integration, real send).
# Only types in this set may transition APPROVED → EXECUTING → EXECUTED automatically —
# and even then, only if ActionExecutionPolicyService.evaluate() also confirms
# can_execute_live=True (i.e. the specific user has a healthy connection).
# P2-2: SANDBOX_OUTREACH added when SANDBOX_EXECUTOR_ENABLED=true.
# Sprint 3: real EMAIL_SMTP outreach types added when EMAIL_EXECUTOR_ENABLED=true.
EMAIL_EXECUTION_TYPES = frozenset({
    'SEND_VALIDATION_OUTREACH',
    'VALIDATION_OUTREACH',
    'SEND_MESSAGE',
    'SEND_OUTREACH',
})

LIVE_EXECUTABLE_TYPES: set[str] = set()
if _os.getenv('SANDBOX_EXECUTOR_ENABLED', 'false').lower() in ('1', 'true', 'yes') or \
        _os.getenv('ENABLE_TEST_HELPERS', 'false').lower() in ('1', 'true', 'yes'):
    LIVE_EXECUTABLE_TYPES = LIVE_EXECUTABLE_TYPES | {'SANDBOX_OUTREACH'}
if _os.getenv('EMAIL_EXECUTOR_ENABLED', 'false').lower() in ('1', 'true', 'yes'):
    LIVE_EXECUTABLE_TYPES = LIVE_EXECUTABLE_TYPES | EMAIL_EXECUTION_TYPES

# P0-2: Action types the user must execute manually.
# System generates a draft/instructions artifact then waits for explicit confirmation.
# Goes: APPROVED → MANUAL_SEND_REQUIRED → (user confirms) → EXECUTED
MANUAL_EXECUTION_TYPES = {
    'SEND_VALIDATION_OUTREACH',
    'VALIDATE_PHASE',
    'VALIDATION_OUTREACH',
    'DRAFT_OUTREACH',
}

# Legacy alias — kept so any remaining callers don't crash.
# Nothing should be in EXECUTABLE_TYPES in the MVP; use LIVE_EXECUTABLE_TYPES.
EXECUTABLE_TYPES: set[str] = LIVE_EXECUTABLE_TYPES


def _public_failure_reason(reason):
    """Redact the legacy worker's ``ExceptionType: detail`` persistence format."""
    if not isinstance(reason, str):
        return reason
    error_class, separator, _detail = reason.partition(': ')
    if separator and error_class.isidentifier():
        return f'ACTION_EXECUTION_FAILED ({error_class})'
    return reason


def _public_audit_trail(audit_trail):
    public_trail = []
    for entry in audit_trail or []:
        if not isinstance(entry, dict) or not isinstance(entry.get('data'), dict):
            public_trail.append(entry)
            continue
        data = dict(entry['data'])
        data.pop('claim_token', None)
        if 'reason' in data:
            data['reason'] = _public_failure_reason(data['reason'])
        public_trail.append({**entry, 'data': data})
    return public_trail


class UserAction(db.Model):
    __tablename__ = 'user_action'
    __table_args__ = (
        db.Index('ix_user_action_user_proposed_at', 'user_id', 'proposed_at'),
        db.Index('ix_user_action_user_status_proposed', 'user_id', 'approval_status', 'proposed_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    # Set only when its owner explicitly submits the action for workspace review.
    # Unscoped actions remain personal and are never exposed in a workspace queue.
    workspace_id = db.Column(
        db.Integer,
        db.ForeignKey('workspace.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )

    # What / why / where
    action_type = db.Column(db.String(80), nullable=False)
    action_data = db.Column(db.JSON, nullable=True)
    rationale = db.Column(db.Text, nullable=True)
    external_platform = db.Column(db.String(80), nullable=True)
    external_account_id = db.Column(db.String(255), nullable=True)
    content_hash = db.Column(db.String(64), nullable=True)  # SHA-256 for dedup

    # Sprint 1: canonical venture-state provenance
    title = db.Column(db.String(200), nullable=True)          # human label
    phase_id = db.Column(db.String(80), nullable=True)        # e.g. 'market_research'
    source = db.Column(db.String(40), nullable=False, default='venture_state')
    source_version = db.Column(db.String(64), nullable=True)  # VentureState inputs_hash
    is_stale = db.Column(db.Boolean, nullable=False, default=False)  # source_version changed

    # State machine
    approval_status = db.Column(db.String(30), nullable=False, default='PROPOSED')

    # Timestamps
    proposed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    queued_at = db.Column(db.DateTime, nullable=True)
    executed_at = db.Column(db.DateTime, nullable=True)
    outcome_recorded_at = db.Column(db.DateTime, nullable=True)

    # Sprint E1: outcome capture — flows back into venture state
    outcome_data = db.Column(db.JSON, nullable=True)
    outcome_summary = db.Column(db.Text, nullable=True)
    outcome_type = db.Column(db.String(60), nullable=True)   # Sprint 1: SENT/REPLIED_POSITIVE/etc.
    venture_state_impact = db.Column(db.String(100), nullable=True)
    rejected_at = db.Column(db.DateTime, nullable=True)
    expires_at = db.Column(db.DateTime, nullable=True)

    # Execution audit
    execution_started_at = db.Column(db.DateTime, nullable=True)
    execution_finished_at = db.Column(db.DateTime, nullable=True)
    executor_type = db.Column(db.String(80), nullable=True)   # e.g. 'VALIDATION_INTERVIEW'
    execution_is_mock = db.Column(db.Boolean, nullable=False, default=False)

    # Outputs
    result_data = db.Column(db.JSON, nullable=True)
    failure_reason = db.Column(db.Text, nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)
    cost_credits = db.Column(db.Integer, nullable=False, default=0)

    # Immutable audit trail (append-only list of {event, at, data})
    audit_trail = db.Column(db.JSON, nullable=False, default=list)

    # ----------------------------------------------------------------
    # Business logic helpers
    # ----------------------------------------------------------------

    @staticmethod
    def compute_content_hash(action_type: str, action_data: dict) -> str:
        """SHA-256 hash for duplicate detection."""
        payload = json.dumps({'type': action_type, 'data': action_data}, sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()

    def can_transition_to(self, new_status: str) -> bool:
        return new_status in VALID_TRANSITIONS.get(self.approval_status, set())

    def transition(self, new_status: str, actor: str = 'system', data: dict = None) -> bool:
        """
        Attempt a state transition. Returns True on success, False if invalid.
        CEO Section 13.2: NEVER possible to reach EXECUTED without APPROVED.
        """
        if not self.can_transition_to(new_status):
            return False
        self.approval_status = new_status
        ts = datetime.utcnow()

        # Set individual timestamp columns
        ts_map = {
            'APPROVED':              'approved_at',
            'EXECUTING':             'execution_started_at',
            'MANUAL_SEND_REQUIRED':  'execution_started_at',  # marks when system handed off to user
            'EXECUTED':              'executed_at',
            'OUTCOME_RECORDED':      'outcome_recorded_at',
            # Legacy compat
            'REVIEWED':              'reviewed_at',
            'QUEUED':                'queued_at',
            'REJECTED':              'rejected_at',
        }
        col = ts_map.get(new_status)
        if col:
            setattr(self, col, ts)

        # Append to audit trail (never overwrite)
        trail = list(self.audit_trail or [])
        trail.append({
            'event': new_status,
            'at': ts.isoformat(),
            'by': actor,
            'data': data or {},
        })
        self.audit_trail = trail
        return True

    def requires_approval(self) -> bool:
        return self.action_type in REQUIRES_APPROVAL

    def to_dict(self) -> dict:
        # P0-2: compute honest execution_mode — reflects current approval_status, not just executed_at
        execution_mode = None
        recorded_mode = (
            self.result_data.get('execution_mode')
            if isinstance(self.result_data, dict)
            else None
        )
        if self.approval_status == 'MANUAL_SEND_REQUIRED':
            execution_mode = 'MANUAL_SEND_REQUIRED'
        elif self.approval_status == 'CONNECTION_REQUIRED':
            execution_mode = 'CONNECTION_REQUIRED'
        elif self.approval_status == 'DRAFT_ONLY':
            execution_mode = 'DRAFT_ONLY'
        elif self.executed_at or self.approval_status in ('EXECUTED', 'OUTCOME_RECORDED'):
            if recorded_mode in {
                'LIVE_EXTERNAL_SEND', 'MOCK_EXECUTION', 'DRAFT_ONLY',
                'MANUAL_SEND_REQUIRED', 'MANUAL',
            }:
                execution_mode = recorded_mode
            elif self.execution_is_mock:
                execution_mode = 'MOCK_EXECUTION'
            elif self.executor_type == 'MANUAL':
                execution_mode = 'MANUAL_SEND_REQUIRED'
            elif self.external_platform:
                execution_mode = 'LIVE_EXTERNAL_SEND'
            else:
                execution_mode = 'DRAFT_ONLY'
        elif self.approval_status == 'APPROVED':
            # Not yet executed — hint at what mode will be used
            if self.action_type in REQUIRES_APPROVAL and self.action_type not in EXECUTABLE_TYPES:
                execution_mode = 'MANUAL_SEND_REQUIRED'
            elif self.external_platform:
                execution_mode = 'LIVE_EXTERNAL_SEND'
            else:
                execution_mode = 'DRAFT_ONLY'

        review_deadline = self.expires_at
        if review_deadline is not None:
            review_deadline = (review_deadline.replace(tzinfo=UTC) if review_deadline.tzinfo is None
                else review_deadline.astimezone(UTC))

        return {
            'id': self.id,
            'user_id': self.user_id,
            'workspace_id': self.workspace_id,
            'action_type': self.action_type,
            'approval_status': self.approval_status,
            'title': self.title,
            'phase_id': self.phase_id,
            'source': self.source,
            'source_version': self.source_version,
            'is_stale': self.is_stale,
            'expires_at': review_deadline.isoformat() if review_deadline is not None else None,
            'action_data': self.action_data,
            'rationale': self.rationale,
            'external_platform': self.external_platform,
            # Recompute from the current payload so every review screen and
            # mutation request acknowledges exactly what would be executed.
            'content_hash': self.compute_content_hash(
                self.action_type,
                self.action_data or {},
            ),
            'proposed_at': self.proposed_at.isoformat() if self.proposed_at else None,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'queued_at': self.queued_at.isoformat() if self.queued_at else None,
            'executed_at': self.executed_at.isoformat() if self.executed_at else None,
            'outcome_recorded_at': self.outcome_recorded_at.isoformat() if self.outcome_recorded_at else None,
            'execution_started_at': self.execution_started_at.isoformat() if self.execution_started_at else None,
            'execution_finished_at': self.execution_finished_at.isoformat() if self.execution_finished_at else None,
            'executor_type': self.executor_type,
            'execution_is_mock': self.execution_is_mock,
            'execution_mode': execution_mode,  # S2-3: MOCK_EXECUTION|DRAFT_ONLY|LIVE_EXTERNAL_SEND|MANUAL_SEND_REQUIRED
            'result_data': self.result_data,
            'failure_reason': _public_failure_reason(self.failure_reason),
            'rejection_reason': self.rejection_reason,
            'outcome_data': self.outcome_data,
            'outcome_type': self.outcome_type,
            'outcome_summary': self.outcome_summary,
            'venture_state_impact': self.venture_state_impact,
            'requires_approval': self.requires_approval(),
            'audit_trail': _public_audit_trail(self.audit_trail),
        }


# ---------------------------------------------------------------------------
# BlockerEvent
# ---------------------------------------------------------------------------
class BlockerEvent(db.Model):
    __tablename__ = 'blocker_event'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)

    # Classification
    blocker_type = db.Column(db.String(80), nullable=False)
    dimension = db.Column(db.String(80), nullable=True)
    severity_level = db.Column(db.Integer, nullable=False)  # 0-5
    source_service = db.Column(db.String(80), nullable=True)

    # Trigger context
    trigger_signal = db.Column(db.JSON, nullable=True)
    what_is_blocked = db.Column(db.JSON, nullable=True)
    what_is_allowed = db.Column(db.JSON, nullable=True)
    unlock_condition = db.Column(db.Text, nullable=True)

    # Lifecycle
    triggered_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    resolved_at = db.Column(db.DateTime, nullable=True)
    resolution_type = db.Column(db.String(50), nullable=True)
    # RESOLVED / OVERRIDDEN_BY_ADMIN / EXPIRED / SUPERSEDED

    # Optional FK to the assessment that triggered it
    founder_readiness_profile_id = db.Column(db.Integer, nullable=True)

    # ----------------------------------------------------------------
    def is_active(self) -> bool:
        return self.resolved_at is None

    def resolve(self, resolution_type: str = 'RESOLVED'):
        self.resolved_at = datetime.utcnow()
        self.resolution_type = resolution_type

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'blocker_type': self.blocker_type,
            'dimension': self.dimension,
            'severity_level': self.severity_level,
            'what_is_blocked': self.what_is_blocked,
            'what_is_allowed': self.what_is_allowed,
            'unlock_condition': self.unlock_condition,
            'triggered_at': self.triggered_at.isoformat() if self.triggered_at else None,
            'resolved_at': self.resolved_at.isoformat() if self.resolved_at else None,
            'is_active': self.is_active(),
        }
