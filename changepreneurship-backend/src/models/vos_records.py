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

Records: AssumptionRecord, ContactRecord, OutreachRecord, RiskRecord, DecisionRecord
"""
from datetime import datetime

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
