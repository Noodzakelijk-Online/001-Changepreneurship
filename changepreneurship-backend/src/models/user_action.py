"""
UserAction and BlockerEvent models ΓÇö Sprint 2.

UserAction: Trusted Action System state machine (CEO Section 13.2).
  PROPOSED ΓåÆ REVIEWED ΓåÆ APPROVED ΓåÆ QUEUED ΓåÆ EXECUTED ΓåÆ OUTCOME_RECORDED
  OR:                   ΓåÆ REJECTED
  OR:                   ΓåÆ EXPIRED / FAILED / CANCELLED

BlockerEvent: Immutable audit record of every blocker activation.
  Written by Layer 1 (Rule Engine / PathDecisionEngine).
  Never deleted ΓÇö resolved_at is set when blocker is cleared.
"""
import hashlib
import json
from datetime import datetime

from src.models.assessment import db


# ---------------------------------------------------------------------------
# UserAction
# ---------------------------------------------------------------------------
# Valid state transitions ΓÇö enforced in service layer
VALID_TRANSITIONS = {
    'PROPOSED':          {'REVIEWED', 'REJECTED', 'EXPIRED', 'CANCELLED', 'STALE'},
    'REVIEWED':          {'APPROVED', 'REJECTED', 'EXPIRED', 'STALE'},
    'APPROVED':          {'EXECUTING', 'QUEUED', 'CANCELLED', 'STALE'},
    'EXECUTING':         {'EXECUTED', 'FAILED'},
    'QUEUED':            {'EXECUTING', 'EXECUTED', 'FAILED', 'CANCELLED'},
    'EXECUTED':          {'OUTCOME_RECORDED', 'FAILED'},
    'STALE':             {'CANCELLED'},      # must refresh venture state first
    'OUTCOME_RECORDED':  set(),   # terminal
    'REJECTED':          set(),   # terminal
    'EXPIRED':           set(),   # terminal
    'FAILED':            set(),   # terminal
    'CANCELLED':         set(),   # terminal
}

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
    'SYNC_CANONICAL_ARTIFACT',
    'GENERATE_MISSING_DELIVERABLE',
    'REVIEW_STALE_DELIVERABLE',
    'RECORD_EXTERNAL_OUTCOME',
}

# Sprint 1: action types that have a real executor
EXECUTABLE_TYPES = {
    'SEND_VALIDATION_OUTREACH',
    'VALIDATE_PHASE',
    'DRAFT_OUTREACH',
}


class UserAction(db.Model):
    __tablename__ = 'user_action'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)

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
            'REVIEWED':  'reviewed_at',
            'APPROVED':  'approved_at',
            'EXECUTING': 'execution_started_at',
            'QUEUED':    'queued_at',
            'EXECUTED':  'executed_at',
            'OUTCOME_RECORDED': 'outcome_recorded_at',
            'REJECTED':  'rejected_at',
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
        # S2-3: compute explicit execution_mode label so frontend can display honest status
        execution_mode = None
        if self.executed_at:
            if self.execution_is_mock:
                execution_mode = 'MOCK_EXECUTION'
            elif self.executor_type == 'GENERIC':
                execution_mode = 'DRAFT_ONLY'
            elif self.external_platform:
                execution_mode = 'LIVE_EXTERNAL_SEND'
            else:
                execution_mode = 'DRAFT_ONLY'
        elif self.approval_status == 'APPROVED' and self.action_type in REQUIRES_APPROVAL:
            execution_mode = 'MANUAL_SEND_REQUIRED'
        elif not self.external_platform:
            execution_mode = 'DRAFT_ONLY'

        return {
            'id': self.id,
            'user_id': self.user_id,
            'action_type': self.action_type,
            'approval_status': self.approval_status,
            'title': self.title,
            'phase_id': self.phase_id,
            'source': self.source,
            'source_version': self.source_version,
            'is_stale': self.is_stale,
            'rationale': self.rationale,
            'external_platform': self.external_platform,
            'proposed_at': self.proposed_at.isoformat() if self.proposed_at else None,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'executed_at': self.executed_at.isoformat() if self.executed_at else None,
            'outcome_recorded_at': self.outcome_recorded_at.isoformat() if self.outcome_recorded_at else None,
            'execution_started_at': self.execution_started_at.isoformat() if self.execution_started_at else None,
            'execution_finished_at': self.execution_finished_at.isoformat() if self.execution_finished_at else None,
            'executor_type': self.executor_type,
            'execution_is_mock': self.execution_is_mock,
            'execution_mode': execution_mode,  # S2-3: MOCK_EXECUTION|DRAFT_ONLY|LIVE_EXTERNAL_SEND|MANUAL_SEND_REQUIRED
            'result_data': self.result_data,
            'outcome_data': self.outcome_data,
            'outcome_type': self.outcome_type,
            'outcome_summary': self.outcome_summary,
            'venture_state_impact': self.venture_state_impact,
            'requires_approval': self.requires_approval(),
            'audit_trail': self.audit_trail,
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
