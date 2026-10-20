"""
VOS (Venture Operating System) record models — S4-1
=====================================================
Minimal canonical records that move the platform from
"phase forms and JSON blobs" to structured operating records.

Every record:
  - links to user_id (owner)
  - links to venture_id (active venture)
  - links to phase where relevant
  - has status lifecycle
  - has source_version for staleness detection
  - links to EvidenceLedgerEntry or UserAction where applicable

Records: AssumptionRecord, ContactRecord, OutreachRecord, RiskRecord, DecisionRecord,
RelationshipRecord, TaskRecord, DocumentRecord, MetricRecord, IntegrationRecord,
ApprovalRecord, VersionRecord, OpportunityRecord, OpportunityStageRecord,
FinancialRecord, IdeaRecord, AutomationJobRecord
"""
from datetime import datetime

from sqlalchemy import DDL, event, text

from src.models.assessment import db


class AssumptionRecord(db.Model):
    """
    A specific belief or hypothesis about the venture that must be tested.

    Status lifecycle:
      UNTESTED → TESTED → VALIDATED | INVALIDATED
    """
    __tablename__ = 'assumption_record'
    __table_args__ = (
        db.Index('ix_assumption_record_user_venture_updated_at', 'user_id', 'venture_id', 'updated_at'),
        db.Index('ix_assumption_record_user_updated_at', 'user_id', 'updated_at'),
        db.CheckConstraint(
            "assumption_type IN ('HYPOTHESIS', 'USER_BELIEF', "
            "'AI_RESEARCH', 'DESK_RESEARCH', 'PROFESSIONAL_OPINION', "
            "'WEAK_SIGNAL', 'PARTIAL_VALIDATION', 'STRONG_VALIDATION', "
            "'BEHAVIORAL_EVIDENCE', 'VERIFIED_FACT')",
            name='ck_assumption_record_type',
        ),
        db.CheckConstraint(
            "status IN ('UNTESTED', 'TESTED', 'VALIDATED', 'INVALIDATED')",
            name='ck_assumption_record_status',
        ),
        db.CheckConstraint(
            "provenance IN ('USER', 'TEMPLATE', 'SYSTEM_RULE', "
            "'ACTION_OUTCOME', 'EVIDENCE', 'AI_PROVIDER', "
            "'LEGACY_UNKNOWN')",
            name='ck_assumption_record_provenance',
        ),
        db.CheckConstraint(
            "assumption_type <> 'AI_RESEARCH' OR provenance = 'AI_PROVIDER'",
            name='ck_assumption_record_ai_provenance',
        ),
        db.CheckConstraint(
            "(json_array_length(evidence_ids) = 0 "
            "AND provenance <> 'EVIDENCE' "
            "AND assumption_type NOT IN ('DESK_RESEARCH', "
            "'PROFESSIONAL_OPINION', 'WEAK_SIGNAL', 'PARTIAL_VALIDATION', "
            "'STRONG_VALIDATION', 'BEHAVIORAL_EVIDENCE', 'VERIFIED_FACT') "
            "AND status <> 'VALIDATED') OR "
            "(json_array_length(evidence_ids) > 0 "
            "AND provenance = 'EVIDENCE')",
            name='ck_assumption_record_evidence_truth',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    assumption_text = db.Column(db.Text, nullable=False)
    assumption_type = db.Column(db.String(50), nullable=False, default='HYPOTHESIS')
    status = db.Column(db.String(30), nullable=False, default='UNTESTED')
    evidence_ids = db.Column(db.JSON, nullable=False, default=list)
    # Truthful origin of the claim. AI_RESEARCH is valid only with AI_PROVIDER.
    provenance = db.Column(
        db.String(30),
        nullable=False,
        default='LEGACY_UNKNOWN',
    )
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)

    # Absorbed from the now-retired src.models.mvp_logic.AssumptionRecord (the two
    # modules independently created a table of the same name; this is the one the
    # live app and frontend AssumptionTrackerPage actually use). Free-form, unlike
    # the assumption_type lifecycle above.
    category = db.Column(db.String(80), nullable=True, default='general')
    risk_level = db.Column(db.String(40), nullable=True, default='medium')

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'assumption_text': self.assumption_text,
            'assumption_type': self.assumption_type,
            'status': self.status,
            'evidence_ids': self.evidence_ids or [],
            'provenance': self.provenance,
            'source_action_id': self.source_action_id,
            'source_version': self.source_version,
            'category': self.category,
            'risk_level': self.risk_level,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<AssumptionRecord user={self.user_id} status={self.status}>'


class ContactRecord(db.Model):
    """A person relevant to the venture (customer, mentor, investor, partner)."""
    __tablename__ = 'contact_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)

    name = db.Column(db.String(200), nullable=False)
    contact_type = db.Column(db.String(50), nullable=True)  # CUSTOMER | MENTOR | INVESTOR | PARTNER | OTHER
    email = db.Column(db.String(200), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(30), nullable=False, default='ACTIVE')
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'name': self.name,
            'contact_type': self.contact_type,
            'email': self.email,
            'notes': self.notes,
            'status': self.status,
            'source_action_id': self.source_action_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<ContactRecord user={self.user_id} name={self.name}>'


class OutreachRecord(db.Model):
    """
    A sent (or drafted) communication for validation outreach.
    Created automatically when a VALIDATION_OUTREACH action is executed.

    Status: DRAFTED → SENT → REPLIED_POSITIVE | REPLIED_NEGATIVE | NO_RESPONSE | MEETING_BOOKED
    Links to ContactRecord (recipient) and EvidenceLedgerEntry (if outcome produced evidence).
    """
    __tablename__ = 'outreach_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)
    contact_record_id = db.Column(
        db.Integer, db.ForeignKey('contact_record.id', ondelete='SET NULL'), nullable=True
    )
    channel = db.Column(db.String(50), nullable=True)          # EMAIL | LINKEDIN | PHONE | IN_PERSON
    message_type = db.Column(db.String(50), nullable=True)     # VALIDATION_INTERVIEW | COLD_OUTREACH | ...
    status = db.Column(db.String(30), nullable=False, default='DRAFTED')
    sent_at = db.Column(db.DateTime, nullable=True)
    replied_at = db.Column(db.DateTime, nullable=True)
    outcome_type = db.Column(db.String(50), nullable=True)     # canonical outcome_type from record_outcome
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'contact_record_id': self.contact_record_id,
            'channel': self.channel,
            'message_type': self.message_type,
            'status': self.status,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'replied_at': self.replied_at.isoformat() if self.replied_at else None,
            'outcome_type': self.outcome_type,
            'source_action_id': self.source_action_id,
            'evidence_id': self.evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<OutreachRecord user={self.user_id} status={self.status}>'


class RiskRecord(db.Model):
    """
    A specific risk identified during the venture journey.
    Status: OPEN → MITIGATED | RESOLVED | ACCEPTED
    """
    __tablename__ = 'risk_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    risk_text = db.Column(db.Text, nullable=False)
    risk_type = db.Column(db.String(50), nullable=True)  # MARKET | FOUNDER | RUNWAY | TECH | EXECUTION
    severity = db.Column(db.Integer, nullable=False, default=3)   # 1=low … 5=critical
    status = db.Column(db.String(30), nullable=False, default='OPEN')
    mitigation = db.Column(db.Text, nullable=True)
    source_version = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'risk_text': self.risk_text,
            'risk_type': self.risk_type,
            'severity': self.severity,
            'status': self.status,
            'mitigation': self.mitigation,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<RiskRecord user={self.user_id} severity={self.severity} status={self.status}>'


class DecisionRecord(db.Model):
    """
    A documented decision made during the venture journey.
    Status: OPEN → MADE | DEFERRED | REVERSED
    """
    __tablename__ = 'decision_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    decision_text = db.Column(db.Text, nullable=False)
    decision_type = db.Column(db.String(50), nullable=True)
    # PIVOT | CONTINUE | STOP | VALIDATE | INVALIDATE | APPROVE | REJECT
    status = db.Column(db.String(30), nullable=False, default='OPEN')
    rationale = db.Column(db.Text, nullable=True)
    evidence_ids = db.Column(db.JSON, nullable=False, default=list)
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'decision_text': self.decision_text,
            'decision_type': self.decision_type,
            'status': self.status,
            'rationale': self.rationale,
            'evidence_ids': self.evidence_ids or [],
            'source_action_id': self.source_action_id,
            'source_version': self.source_version,
            'decided_at': self.decided_at.isoformat() if self.decided_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<DecisionRecord user={self.user_id} type={self.decision_type} status={self.status}>'


class RelationshipRecord(db.Model):
    """
    A tracked relationship between the founder and a contact.
    Lifecycle tracks how strong and active the relationship is.

    Status: ACTIVE → COLD | DORMANT | CLOSED
    """
    __tablename__ = 'relationship_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    contact_record_id = db.Column(
        db.Integer, db.ForeignKey('contact_record.id', ondelete='SET NULL'), nullable=True
    )
    relationship_type = db.Column(db.String(50), nullable=True)   # CUSTOMER | MENTOR | INVESTOR | PARTNER | CHAMPION
    strength = db.Column(db.Integer, nullable=False, default=3)   # 1=weak … 5=strong
    status = db.Column(db.String(30), nullable=False, default='ACTIVE')
    last_interaction_at = db.Column(db.DateTime, nullable=True)
    next_follow_up_at = db.Column(db.DateTime, nullable=True)
    notes = db.Column(db.Text, nullable=True)
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'contact_record_id': self.contact_record_id,
            'relationship_type': self.relationship_type,
            'strength': self.strength,
            'status': self.status,
            'last_interaction_at': self.last_interaction_at.isoformat() if self.last_interaction_at else None,
            'next_follow_up_at': self.next_follow_up_at.isoformat() if self.next_follow_up_at else None,
            'notes': self.notes,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<RelationshipRecord user={self.user_id} type={self.relationship_type} status={self.status}>'


class TaskRecord(db.Model):
    """
    A tracked task derived from a proposed or in-flight action.
    Created when an action is proposed or manually being executed.

    Status: PROPOSED → APPROVED → IN_PROGRESS → COMPLETED | BLOCKED | CANCELLED
    """
    __tablename__ = 'task_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    task_type = db.Column(db.String(50), nullable=True)   # ACTION | MANUAL_EXECUTION | FOLLOW_UP | REVIEW
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text, nullable=True)
    priority = db.Column(db.Integer, nullable=False, default=3)   # 1=low … 5=critical
    status = db.Column(db.String(30), nullable=False, default='PROPOSED')
    due_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    blocked_reason = db.Column(db.Text, nullable=True)
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'task_type': self.task_type,
            'title': self.title,
            'description': self.description,
            'priority': self.priority,
            'status': self.status,
            'due_at': self.due_at.isoformat() if self.due_at else None,
            'completed_at': self.completed_at.isoformat() if self.completed_at else None,
            'blocked_reason': self.blocked_reason,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<TaskRecord user={self.user_id} type={self.task_type} status={self.status}>'


class DocumentRecord(db.Model):
    """
    A generated or approved deliverable document.
    Created when a deliverable is generated/exported or approved.

    Status: DRAFT → GENERATED → APPROVED | STALE | REJECTED
    """
    __tablename__ = 'document_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    document_type = db.Column(db.String(50), nullable=True)   # DELIVERABLE | EXPORT | REPORT | TEMPLATE
    title = db.Column(db.String(300), nullable=False)
    status = db.Column(db.String(30), nullable=False, default='DRAFT')
    source_ids = db.Column(db.JSON, nullable=False, default=list)     # action/deliverable ids that generated this
    evidence_ids = db.Column(db.JSON, nullable=False, default=list)   # evidence that underpins this document
    approved_at = db.Column(db.DateTime, nullable=True)
    external_ready = db.Column(db.Boolean, nullable=False, default=False)
    stale_reason = db.Column(db.Text, nullable=True)
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)
    # Optional generated body. The paginated metadata endpoint stays compact;
    # the Phase 6 detail endpoint returns this field only for owned records.
    document_content = db.Column(db.JSON, nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'document_type': self.document_type,
            'title': self.title,
            'status': self.status,
            'source_ids': self.source_ids or [],
            'evidence_ids': self.evidence_ids or [],
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'external_ready': self.external_ready,
            'stale_reason': self.stale_reason,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def to_detail_dict(self):
        return {**self.to_dict(), 'document_content': self.document_content or {}}

    def __repr__(self):
        return f'<DocumentRecord user={self.user_id} type={self.document_type} status={self.status}>'


class MetricRecord(db.Model):
    """
    A single measured data point for venture activity or outcome.
    Created when meaningful product events occur (action completed, evidence added, etc.).
    """
    __tablename__ = 'metric_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    metric_type = db.Column(db.String(100), nullable=False)    # ACTIONS_COMPLETED | EVIDENCE_ADDED | PHASE_DURATION | ...
    metric_value = db.Column(db.Float, nullable=False, default=0.0)
    cohort_key = db.Column(db.String(100), nullable=True)      # e.g. 'phase_1_week_2'
    event_source = db.Column(db.String(100), nullable=True)    # action_type or endpoint that triggered this
    recorded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    status = db.Column(db.String(30), nullable=False, default='RECORDED')
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'metric_type': self.metric_type,
            'metric_value': self.metric_value,
            'cohort_key': self.cohort_key,
            'event_source': self.event_source,
            'recorded_at': self.recorded_at.isoformat() if self.recorded_at else None,
            'status': self.status,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<MetricRecord user={self.user_id} type={self.metric_type} value={self.metric_value}>'


class IntegrationRecord(db.Model):
    """
    A tracked external platform connection used by the venture.
    Created/updated when an ExternalConnection is created, activated, or used.

    Status: CONNECTED → ACTIVE | INACTIVE | REVOKED | ERROR
    """
    __tablename__ = 'integration_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    platform = db.Column(db.String(100), nullable=False)         # GMAIL | LINKEDIN | NOTION | SLACK | ...
    connection_id = db.Column(db.Integer, nullable=True)         # ExternalConnection.id if linked
    capability = db.Column(db.String(100), nullable=True)        # SEND_EMAIL | POST | READ | WRITE
    permission_level = db.Column(db.String(50), nullable=True)   # READ_ONLY | READ_WRITE | FULL
    connection_status = db.Column(db.String(30), nullable=False, default='CONNECTED')
    status = db.Column(db.String(30), nullable=False, default='ACTIVE')
    last_used_at = db.Column(db.DateTime, nullable=True)
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'platform': self.platform,
            'connection_id': self.connection_id,
            'capability': self.capability,
            'permission_level': self.permission_level,
            'connection_status': self.connection_status,
            'status': self.status,
            'last_used_at': self.last_used_at.isoformat() if self.last_used_at else None,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<IntegrationRecord user={self.user_id} platform={self.platform} status={self.status}>'


class ApprovalRecord(db.Model):
    """
    A formal approval or revocation of an action, deliverable, or other target.
    Created when a user approves an action or deliverable.

    Status: PENDING → APPROVED | REJECTED | REVOKED
    """
    __tablename__ = 'approval_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    approval_type = db.Column(db.String(50), nullable=True)       # ACTION | DELIVERABLE | PHASE_UNLOCK | EXTERNAL
    target_type = db.Column(db.String(50), nullable=True)         # user_action | document_record | phase
    target_id = db.Column(db.Integer, nullable=True)
    approved_by_user_id = db.Column(
        db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True
    )
    status = db.Column(db.String(30), nullable=False, default='PENDING')
    approval_note = db.Column(db.Text, nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'approval_type': self.approval_type,
            'target_type': self.target_type,
            'target_id': self.target_id,
            'approved_by_user_id': self.approved_by_user_id,
            'status': self.status,
            'approval_note': self.approval_note,
            'approved_at': self.approved_at.isoformat() if self.approved_at else None,
            'revoked_at': self.revoked_at.isoformat() if self.revoked_at else None,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<ApprovalRecord user={self.user_id} type={self.approval_type} status={self.status}>'


class VersionRecord(db.Model):
    """
    A recorded state transition — tracks when source_version changes and what becomes stale.
    Created when venture state source_version changes or a deliverable/action becomes stale.

    Status: RECORDED → ACKNOWLEDGED | SUPERSEDED
    """
    __tablename__ = 'version_record'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    target_type = db.Column(db.String(50), nullable=True)              # venture_state | action | deliverable | document
    target_id = db.Column(db.Integer, nullable=True)
    source_version = db.Column(db.String(100), nullable=False)         # the new version
    previous_source_version = db.Column(db.String(100), nullable=True) # what it replaced
    change_reason = db.Column(db.Text, nullable=True)
    stale_targets = db.Column(db.JSON, nullable=False, default=list)   # list of {type, id} that became stale
    status = db.Column(db.String(30), nullable=False, default='RECORDED')
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
    )
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True
    )

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'phase': self.phase,
            'target_type': self.target_type,
            'target_id': self.target_id,
            'source_version': self.source_version,
            'previous_source_version': self.previous_source_version,
            'change_reason': self.change_reason,
            'stale_targets': self.stale_targets or [],
            'status': self.status,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self):
        return f'<VersionRecord user={self.user_id} target={self.target_type} version={self.source_version}>'


class OpportunityRecord(db.Model):
    """A potential customer, pilot, grant, mentor, co-founder, funder, partner, or sale."""
    __tablename__ = 'opportunity_record'
    __table_args__ = (
        db.CheckConstraint(
            "opportunity_type IN ('CUSTOMER', 'PILOT', 'GRANT', 'MENTOR', "
            "'COFOUNDER', 'FUNDER', 'PARTNER', 'SALE', 'OTHER')",
            name='ck_opportunity_record_type',
        ),
        db.CheckConstraint(
            "stage IN ('DISCOVERED', 'QUALIFIED', 'ENGAGED', 'COMMITTED', "
            "'WON', 'LOST', 'PAUSED')",
            name='ck_opportunity_record_stage',
        ),
        db.Index('ix_opportunity_record_owner_venture_updated', 'user_id', 'venture_id', 'updated_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    contact_record_id = db.Column(db.Integer, db.ForeignKey('contact_record.id', ondelete='SET NULL'), nullable=True)
    opportunity_type = db.Column(db.String(30), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=True)
    stage = db.Column(db.String(30), nullable=False, default='DISCOVERED')
    estimated_value = db.Column(db.Numeric(12, 2), nullable=True)
    currency = db.Column(db.String(3), nullable=True)
    expected_decision_at = db.Column(db.Date, nullable=True)
    source_action_id = db.Column(db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True)
    source_evidence_id = db.Column(db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True)
    source_version = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'contact_record_id': self.contact_record_id,
            'opportunity_type': self.opportunity_type,
            'title': self.title,
            'description': self.description,
            'stage': self.stage,
            'estimated_value': str(self.estimated_value) if self.estimated_value is not None else None,
            'currency': self.currency,
            'expected_decision_at': self.expected_decision_at.isoformat() if self.expected_decision_at else None,
            'source_action_id': self.source_action_id,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class OpportunityStageRecord(db.Model):
    """Append-only audit event for an opportunity pipeline-stage transition."""
    __tablename__ = 'opportunity_stage_record'
    __table_args__ = (
        db.Index('ix_opportunity_stage_record_owner_opportunity_created', 'user_id', 'opportunity_id', 'created_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    opportunity_id = db.Column(db.Integer, db.ForeignKey('opportunity_record.id', ondelete='CASCADE'), nullable=False)
    from_stage = db.Column(db.String(30), nullable=True)
    to_stage = db.Column(db.String(30), nullable=False)
    change_reason = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'opportunity_id': self.opportunity_id,
            'from_stage': self.from_stage,
            'to_stage': self.to_stage,
            'change_reason': self.change_reason,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class FinancialRecord(db.Model):
    """Append-only, source-labelled venture financial fact or planning input.

    This is deliberately separate from platform credit ledger entries and
    Phase 4's structured projection. A correction creates a successor record;
    it does not rewrite the original financial assertion. ACTUAL means a
    reported realized item, not independently verified accounting evidence;
    source_label and optional evidence keep that provenance visible.
    """
    __tablename__ = 'financial_record'
    __table_args__ = (
        db.CheckConstraint(
            "record_kind IN ('COST', 'REVENUE', 'RUNWAY', 'BUDGET', "
            "'FUNDING_NEED', 'SPENDING_LIMIT', 'CASH_OBSERVATION')",
            name='ck_financial_record_kind',
        ),
        db.CheckConstraint(
            "record_basis IN ('ACTUAL', 'OBSERVED', 'FORECAST', 'BUDGET', 'TARGET')",
            name='ck_financial_record_basis',
        ),
        db.CheckConstraint('amount >= 0', name='ck_financial_record_nonnegative_amount'),
        db.CheckConstraint(
            "(record_kind = 'RUNWAY' AND unit = 'MONTHS' AND currency IS NULL) OR "
            "(record_kind <> 'RUNWAY' AND unit IS NULL AND currency IS NOT NULL)",
            name='ck_financial_record_measure',
        ),
        db.CheckConstraint(
            "currency IS NULL OR (length(currency) = 3 AND currency = upper(currency))",
            name='ck_financial_record_currency_code',
        ),
        db.CheckConstraint(
            'period_start IS NULL OR period_end IS NULL OR period_start <= period_end',
            name='ck_financial_record_period_order',
        ),
        db.Index(
            'ix_financial_record_owner_venture_created',
            'user_id', 'venture_id', 'created_at',
        ),
        db.Index(
            'uq_financial_record_single_successor',
            'supersedes_record_id',
            unique=True,
            sqlite_where=text('supersedes_record_id IS NOT NULL'),
            postgresql_where=text('supersedes_record_id IS NOT NULL'),
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    # Do not let deletion silently rewrite an immutable record's venture scope.
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='RESTRICT'), nullable=True)
    record_kind = db.Column(db.String(30), nullable=False)
    record_basis = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    currency = db.Column(db.String(3), nullable=True)
    unit = db.Column(db.String(20), nullable=True)
    period_start = db.Column(db.Date, nullable=False)
    period_end = db.Column(db.Date, nullable=True)
    source_label = db.Column(db.String(120), nullable=False)
    source_note = db.Column(db.String(1000), nullable=True)
    source_evidence_id = db.Column(
        db.Integer, db.ForeignKey('evidence_ledger_entry.id', ondelete='RESTRICT'), nullable=True
    )
    source_version = db.Column(db.String(100), nullable=True)
    supersedes_record_id = db.Column(
        db.Integer,
        db.ForeignKey(
            'financial_record.id',
            ondelete='CASCADE',
        ),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'record_kind': self.record_kind,
            'record_basis': self.record_basis,
            'amount': str(self.amount),
            'currency': self.currency,
            'unit': self.unit,
            'period_start': self.period_start.isoformat() if self.period_start else None,
            'period_end': self.period_end.isoformat() if self.period_end else None,
            'source_label': self.source_label,
            'source_note': self.source_note,
            'source_evidence_id': self.source_evidence_id,
            'source_version': self.source_version,
            'supersedes_record_id': self.supersedes_record_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


# Existing rows are assertions of what was recorded at the time. Corrections
# must be appended as successors; only account erasure may remove the source.
_FINANCIAL_RECORD_APPEND_ONLY_DDL = DDL(
    """
    CREATE OR REPLACE FUNCTION enforce_financial_record_append_only()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION
                'financial_record is append-only; truncation is forbidden'
                USING ERRCODE = '55000';
        END IF;

        IF TG_OP = 'UPDATE' THEN
            RAISE EXCEPTION
                'financial_record is append-only; updates are forbidden'
                USING ERRCODE = '55000';
        END IF;

        IF current_setting(
            'app.financial_record_erasure_user_id',
            true
        ) IS DISTINCT FROM OLD.user_id::text THEN
            RAISE EXCEPTION
                'financial_record deletion requires matching account erasure context'
                USING ERRCODE = '55000';
        END IF;

        RETURN OLD;
    END;
    $$;

    DROP TRIGGER IF EXISTS financial_record_append_only_guard
        ON financial_record;
    CREATE TRIGGER financial_record_append_only_guard
        BEFORE UPDATE OR DELETE ON financial_record
        FOR EACH ROW
        EXECUTE FUNCTION enforce_financial_record_append_only();

    DROP TRIGGER IF EXISTS financial_record_truncate_guard
        ON financial_record;
    CREATE TRIGGER financial_record_truncate_guard
        BEFORE TRUNCATE ON financial_record
        FOR EACH STATEMENT
        EXECUTE FUNCTION enforce_financial_record_append_only();
    """
).execute_if(dialect='postgresql')

event.listen(
    FinancialRecord.__table__,
    'after_create',
    _FINANCIAL_RECORD_APPEND_ONLY_DDL,
)


@event.listens_for(FinancialRecord, 'before_update')
def _reject_financial_record_update(_mapper, _connection, _target):
    raise RuntimeError('Financial records are append-only; corrections create successors')


@event.listens_for(FinancialRecord, 'before_delete')
def _reject_financial_record_delete(_mapper, _connection, _target):
    raise RuntimeError('Financial records are deleted only during account erasure')


class IdeaRecord(db.Model):
    """Immutable, owner-scoped snapshot of a venture's evolving idea."""
    __tablename__ = 'idea_record'
    __table_args__ = (
        db.CheckConstraint('version > 0', name='ck_idea_record_positive_version'),
        db.CheckConstraint(
            "source_label IN ('PHASE2_ASSESSMENT', 'FOUNDER_EDIT', 'NEW_VENTURE')",
            name='ck_idea_record_source_label',
        ),
        db.CheckConstraint('length(source_version) = 64', name='ck_idea_record_source_version_sha256'),
        db.UniqueConstraint('venture_id', 'version', name='uq_idea_record_venture_version'),
        db.Index('ix_idea_record_owner_venture_created', 'user_id', 'venture_id', 'created_at'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='RESTRICT'), nullable=False)
    version = db.Column(db.Integer, nullable=False)
    snapshot = db.Column(db.JSON, nullable=False)
    source_label = db.Column(db.String(32), nullable=False)
    source_version = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'venture_id': self.venture_id,
            'version': self.version,
            'snapshot': self.snapshot,
            'source_label': self.source_label,
            'source_version': self.source_version,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


_IDEA_RECORD_APPEND_ONLY_DDL = DDL(
    """
    CREATE OR REPLACE FUNCTION enforce_idea_record_append_only()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION 'idea_record is append-only; truncation is forbidden'
                USING ERRCODE = '55000';
        END IF;
        IF TG_OP = 'UPDATE' THEN
            RAISE EXCEPTION 'idea_record is append-only; updates are forbidden'
                USING ERRCODE = '55000';
        END IF;
        IF current_setting('app.idea_record_erasure_user_id', true)
            IS DISTINCT FROM OLD.user_id::text THEN
            RAISE EXCEPTION 'idea_record deletion requires matching account erasure context'
                USING ERRCODE = '55000';
        END IF;
        RETURN OLD;
    END;
    $$;

    DROP TRIGGER IF EXISTS idea_record_append_only_guard ON idea_record;
    CREATE TRIGGER idea_record_append_only_guard
        BEFORE UPDATE OR DELETE ON idea_record
        FOR EACH ROW EXECUTE FUNCTION enforce_idea_record_append_only();

    DROP TRIGGER IF EXISTS idea_record_truncate_guard ON idea_record;
    CREATE TRIGGER idea_record_truncate_guard
        BEFORE TRUNCATE ON idea_record
        FOR EACH STATEMENT EXECUTE FUNCTION enforce_idea_record_append_only();
    """
).execute_if(dialect='postgresql')

event.listen(IdeaRecord.__table__, 'after_create', _IDEA_RECORD_APPEND_ONLY_DDL)


@event.listens_for(IdeaRecord, 'before_update')
def _reject_idea_record_update(_mapper, _connection, _target):
    raise RuntimeError('Idea records are append-only; changes create a new snapshot')


@event.listens_for(IdeaRecord, 'before_delete')
def _reject_idea_record_delete(_mapper, _connection, _target):
    raise RuntimeError('Idea records are deleted only during account erasure')


class AutomationJobRecord(db.Model):
    """Append-only lifecycle event for a canonical UserAction job."""
    __tablename__ = 'automation_job_record'
    __table_args__ = (
        db.CheckConstraint('event_sequence > 0', name='ck_automation_job_event_sequence'),
        db.UniqueConstraint('action_id', 'event_sequence', name='uq_automation_job_action_sequence'),
        db.Index('ix_automation_job_owner_action_sequence', 'user_id', 'action_id', 'event_sequence'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    action_id = db.Column(db.Integer, db.ForeignKey('user_action.id', ondelete='CASCADE'), nullable=False)
    event_sequence = db.Column(db.Integer, nullable=False)
    event_type = db.Column(db.String(80), nullable=False)
    event_status = db.Column(db.String(30), nullable=False)
    actor_label = db.Column(db.String(80), nullable=True)
    source_label = db.Column(db.String(40), nullable=False, default='USER_ACTION_LIFECYCLE')
    occurred_at = db.Column(db.DateTime, nullable=False)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        server_default=text('CURRENT_TIMESTAMP'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'action_id': self.action_id,
            'event_sequence': self.event_sequence,
            'event_type': self.event_type,
            'event_status': self.event_status,
            'actor_label': self.actor_label,
            'source_label': self.source_label,
            'occurred_at': self.occurred_at.isoformat() if self.occurred_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


_AUTOMATION_JOB_POSTGRES_DDL = DDL(
    """
    CREATE OR REPLACE FUNCTION capture_automation_job_lifecycle()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    DECLARE
        old_length integer := 0;
        new_length integer := 0;
        item jsonb;
        item_index integer;
        item_event text;
        item_status text;
        actor_value text;
        item_actor text;
        item_time timestamp without time zone;
        next_sequence integer;
    BEGIN
        IF TG_OP = 'UPDATE' THEN
            old_length := COALESCE(jsonb_array_length(COALESCE(OLD.audit_trail::jsonb, '[]'::jsonb)), 0);
            new_length := COALESCE(jsonb_array_length(COALESCE(NEW.audit_trail::jsonb, '[]'::jsonb)), 0);
        ELSE
            new_length := COALESCE(jsonb_array_length(COALESCE(NEW.audit_trail::jsonb, '[]'::jsonb)), 0);
        END IF;

        IF TG_OP = 'INSERT' THEN
            INSERT INTO automation_job_record (
                user_id, action_id, event_sequence, event_type, event_status,
                actor_label, source_label, occurred_at
            ) VALUES (
                NEW.user_id, NEW.id, 1, 'CREATED', NEW.approval_status,
                'system', 'USER_ACTION_LIFECYCLE', NEW.proposed_at
            );
            SELECT COALESCE(MAX(event_sequence), 0) + 1 INTO next_sequence
            FROM automation_job_record WHERE action_id = NEW.id;
            old_length := 0;
        END IF;

        IF new_length > old_length THEN
            FOR item_index IN old_length..new_length - 1 LOOP
                item := (NEW.audit_trail::jsonb -> item_index);
                item_event := COALESCE(NULLIF(item ->> 'event', ''), 'UNKNOWN');
                item_status := CASE
                    WHEN item_event = 'REJECTED' THEN 'CANCELLED'
                    WHEN item_event IN (
                        'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
                        'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
                        'EXECUTED', 'OUTCOME_RECORDED', 'CANCELLED', 'STALE',
                        'FAILED', 'EXPIRED'
                    ) THEN item_event
                    ELSE NEW.approval_status
                END;
                actor_value := lower(COALESCE(item ->> 'by', ''));
                item_actor := CASE
                    WHEN actor_value = 'system' THEN 'system'
                    WHEN actor_value = 'user' OR actor_value LIKE 'user:%%' THEN 'user'
                    WHEN actor_value IN ('action_queue_worker', 'worker') THEN 'worker'
                    WHEN actor_value IN ('workspace_reviewer', 'reviewer') THEN 'reviewer'
                    ELSE 'other'
                END;
                item_time := COALESCE(
                    NULLIF(item ->> 'at', '')::timestamptz AT TIME ZONE 'UTC',
                    NEW.proposed_at
                );
                INSERT INTO automation_job_record (
                    user_id, action_id, event_sequence, event_type, event_status,
                    actor_label, source_label, occurred_at
                ) VALUES (
                    NEW.user_id, NEW.id, next_sequence,
                    LEFT(item_event, 80), LEFT(item_status, 30), item_actor,
                    'USER_ACTION_LIFECYCLE', item_time
                );
                next_sequence := next_sequence + 1;
            END LOOP;
        END IF;
        RETURN NEW;
    END;
    $$;

    CREATE OR REPLACE FUNCTION enforce_automation_job_record_immutable()
    RETURNS trigger
    LANGUAGE plpgsql
    AS $$
    BEGIN
        IF TG_OP = 'TRUNCATE' THEN
            RAISE EXCEPTION 'automation_job_record is append-only; truncation is forbidden'
                USING ERRCODE = '55000';
        END IF;
        IF TG_OP = 'UPDATE' THEN
            RAISE EXCEPTION 'automation_job_record is append-only; updates are forbidden'
                USING ERRCODE = '55000';
        END IF;
        IF current_setting('app.automation_job_erasure_user_id', true)
            IS DISTINCT FROM OLD.user_id::text THEN
            RAISE EXCEPTION 'automation_job_record deletion requires matching account erasure context'
                USING ERRCODE = '55000';
        END IF;
        RETURN OLD;
    END;
    $$;

    DROP TRIGGER IF EXISTS user_action_automation_job_insert ON user_action;
    CREATE TRIGGER user_action_automation_job_insert
        AFTER INSERT ON user_action
        FOR EACH ROW EXECUTE FUNCTION capture_automation_job_lifecycle();
    DROP TRIGGER IF EXISTS user_action_automation_job_update ON user_action;
    CREATE TRIGGER user_action_automation_job_update
        AFTER UPDATE OF audit_trail ON user_action
        FOR EACH ROW EXECUTE FUNCTION capture_automation_job_lifecycle();
    DROP TRIGGER IF EXISTS automation_job_record_append_only_guard ON automation_job_record;
    CREATE TRIGGER automation_job_record_append_only_guard
        BEFORE UPDATE OR DELETE ON automation_job_record
        FOR EACH ROW EXECUTE FUNCTION enforce_automation_job_record_immutable();
    DROP TRIGGER IF EXISTS automation_job_record_truncate_guard ON automation_job_record;
    CREATE TRIGGER automation_job_record_truncate_guard
        BEFORE TRUNCATE ON automation_job_record
        FOR EACH STATEMENT EXECUTE FUNCTION enforce_automation_job_record_immutable();
    """
).execute_if(dialect='postgresql')

event.listen(
    AutomationJobRecord.__table__,
    'after_create',
    _AUTOMATION_JOB_POSTGRES_DDL,
)

_AUTOMATION_JOB_SQLITE_DDL = (
    DDL(
        """
        CREATE TRIGGER IF NOT EXISTS user_action_automation_job_insert
        AFTER INSERT ON user_action
        BEGIN
            INSERT INTO automation_job_record (
                user_id, action_id, event_sequence, event_type, event_status,
                actor_label, source_label, occurred_at, created_at
            ) VALUES (
                NEW.user_id, NEW.id, 1, 'CREATED', NEW.approval_status,
                'system', 'USER_ACTION_LIFECYCLE', COALESCE(NEW.proposed_at, CURRENT_TIMESTAMP), CURRENT_TIMESTAMP
            );
            INSERT INTO automation_job_record (
                user_id, action_id, event_sequence, event_type, event_status,
                actor_label, source_label, occurred_at, created_at
            )
            SELECT NEW.user_id, NEW.id,
                (SELECT COALESCE(MAX(event_sequence), 0) FROM automation_job_record WHERE action_id = NEW.id)
                    + ROW_NUMBER() OVER (ORDER BY CAST(event.key AS INTEGER)),
                COALESCE(json_extract(event.value, '$.event'), 'UNKNOWN'),
                CASE
                    WHEN json_extract(event.value, '$.event') = 'REJECTED' THEN 'CANCELLED'
                    WHEN json_extract(event.value, '$.event') IN (
                        'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
                        'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
                        'EXECUTED', 'OUTCOME_RECORDED', 'CANCELLED', 'STALE',
                        'FAILED', 'EXPIRED'
                    ) THEN json_extract(event.value, '$.event')
                    ELSE NEW.approval_status
                END,
                CASE
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'system' THEN 'system'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'user'
                      OR lower(COALESCE(json_extract(event.value, '$.by'), '')) LIKE 'user:%%' THEN 'user'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('action_queue_worker', 'worker') THEN 'worker'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('workspace_reviewer', 'reviewer') THEN 'reviewer'
                    ELSE 'other'
                END,
                'USER_ACTION_LIFECYCLE',
                COALESCE(json_extract(event.value, '$.at'), NEW.proposed_at, CURRENT_TIMESTAMP),
                CURRENT_TIMESTAMP
            FROM json_each(COALESCE(NEW.audit_trail, '[]')) AS event;
        END
        """
    ).execute_if(dialect='sqlite'),
    DDL(
        """
        CREATE TRIGGER IF NOT EXISTS user_action_automation_job_delete
        AFTER DELETE ON user_action
        BEGIN
            DELETE FROM automation_job_record WHERE action_id = OLD.id;
        END
        """
    ).execute_if(dialect='sqlite'),
    DDL(
        """
        CREATE TRIGGER IF NOT EXISTS user_action_automation_job_update
        AFTER UPDATE OF audit_trail ON user_action
        WHEN json_array_length(COALESCE(NEW.audit_trail, '[]')) > json_array_length(COALESCE(OLD.audit_trail, '[]'))
        BEGIN
            INSERT INTO automation_job_record (
                user_id, action_id, event_sequence, event_type, event_status,
                actor_label, source_label, occurred_at, created_at
            )
            SELECT NEW.user_id, NEW.id,
                (SELECT COALESCE(MAX(event_sequence), 0) FROM automation_job_record WHERE action_id = NEW.id)
                    + ROW_NUMBER() OVER (ORDER BY CAST(event.key AS INTEGER)),
                COALESCE(json_extract(event.value, '$.event'), 'UNKNOWN'),
                CASE
                    WHEN json_extract(event.value, '$.event') = 'REJECTED' THEN 'CANCELLED'
                    WHEN json_extract(event.value, '$.event') IN (
                        'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
                        'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
                        'EXECUTED', 'OUTCOME_RECORDED', 'CANCELLED', 'STALE',
                        'FAILED', 'EXPIRED'
                    ) THEN json_extract(event.value, '$.event')
                    ELSE NEW.approval_status
                END,
                CASE
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'system' THEN 'system'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'user'
                      OR lower(COALESCE(json_extract(event.value, '$.by'), '')) LIKE 'user:%%' THEN 'user'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('action_queue_worker', 'worker') THEN 'worker'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('workspace_reviewer', 'reviewer') THEN 'reviewer'
                    ELSE 'other'
                END,
                'USER_ACTION_LIFECYCLE',
                COALESCE(json_extract(event.value, '$.at'), CURRENT_TIMESTAMP),
                CURRENT_TIMESTAMP
            FROM json_each(COALESCE(NEW.audit_trail, '[]')) AS event
            WHERE CAST(event.key AS INTEGER) >= json_array_length(COALESCE(OLD.audit_trail, '[]'));
        END
        """
    ).execute_if(dialect='sqlite'),
    DDL(
        """
        CREATE TRIGGER IF NOT EXISTS automation_job_record_update_guard
        BEFORE UPDATE ON automation_job_record
        BEGIN
            SELECT RAISE(ABORT, 'automation_job_record is append-only');
        END
        """
    ).execute_if(dialect='sqlite'),
)
for _automation_job_trigger in _AUTOMATION_JOB_SQLITE_DDL:
    event.listen(AutomationJobRecord.__table__, 'after_create', _automation_job_trigger)


@event.listens_for(AutomationJobRecord, 'before_update')
def _reject_automation_job_record_update(_mapper, _connection, _target):
    raise RuntimeError('Automation job records are append-only')


@event.listens_for(AutomationJobRecord, 'before_delete')
def _reject_automation_job_record_delete(_mapper, _connection, _target):
    raise RuntimeError('Automation job records are deleted only during account erasure')
