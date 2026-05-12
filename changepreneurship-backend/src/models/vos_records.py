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

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False)
    venture_id = db.Column(db.Integer, db.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True)
    phase = db.Column(db.Integer, nullable=True)

    assumption_text = db.Column(db.Text, nullable=False)
    assumption_type = db.Column(db.String(50), nullable=False, default='BELIEF')
    # BELIEF | HYPOTHESIS | TESTED | VALIDATED | INVALIDATED
    status = db.Column(db.String(30), nullable=False, default='UNTESTED')
    evidence_ids = db.Column(db.JSON, nullable=False, default=list)
    source_action_id = db.Column(
        db.Integer, db.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True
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
            'assumption_text': self.assumption_text,
            'assumption_type': self.assumption_type,
            'status': self.status,
            'evidence_ids': self.evidence_ids or [],
            'source_action_id': self.source_action_id,
            'source_version': self.source_version,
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
