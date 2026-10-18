"""Owner-scoped records for consented longitudinal venture outcome tracking.

These records are inert until a separately authorized, consent-gated capture
flow and scheduler use them. They deliberately avoid free-text outcome fields
and do not infer bankruptcy, debt, health, or venture status from activity.
"""
from datetime import datetime

from sqlalchemy import text

from src.models.assessment import db


class ExitSnapshotRecord(db.Model):
    """Minimal baseline when a founder elects to start outcome follow-up."""

    __tablename__ = "exit_snapshot_record"
    __table_args__ = (
        db.CheckConstraint(
            "last_active_phase IS NULL OR last_active_phase BETWEEN 1 AND 7",
            name="ck_exit_snapshot_phase",
        ),
        db.CheckConstraint(
            "activation_level IS NULL OR activation_level BETWEEN 0 AND 8",
            name="ck_exit_snapshot_activation_level",
        ),
        db.CheckConstraint(
            "outcome_status IN ('ACTIVE', 'PAUSED', 'PIVOTED', 'STOPPED', 'NOT_STARTED', 'UNKNOWN')",
            name="ck_exit_snapshot_status",
        ),
        db.CheckConstraint(
            "source_kind IN ('SELF_REPORTED', 'PLATFORM_EVENT')",
            name="ck_exit_snapshot_source_kind",
        ),
        db.UniqueConstraint(
            "user_id", "request_key_hash", name="uq_exit_snapshot_owner_request_key"
        ),
        db.Index(
            "ix_exit_snapshot_owner_venture_recorded",
            "user_id",
            "venture_id",
            "recorded_at",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey("venture_record.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_active_phase = db.Column(db.Integer, nullable=True)
    outcome_status = db.Column(db.String(20), nullable=False, default="UNKNOWN")
    activation_level = db.Column(db.Integer, nullable=True)
    eligible_for_activation = db.Column(db.Boolean, nullable=False, default=False)
    source_kind = db.Column(db.String(20), nullable=False, default="SELF_REPORTED")
    survey_version = db.Column(db.String(40), nullable=False)
    # Hash of the opaque Idempotency-Key supplied by the owner. Nullable for
    # system-created historical snapshots; never returned from the API.
    request_key_hash = db.Column(db.String(64), nullable=True)
    request_fingerprint = db.Column(db.String(64), nullable=True)
    recorded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "venture_id": self.venture_id,
            "last_active_phase": self.last_active_phase,
            "outcome_status": self.outcome_status,
            "activation_level": self.activation_level,
            "eligible_for_activation": self.eligible_for_activation,
            "source_kind": self.source_kind,
            "survey_version": self.survey_version,
            "recorded_at": self.recorded_at.isoformat() if self.recorded_at else None,
        }


class FollowUpRecord(db.Model):
    """Idempotent in-product checkpoint schedule; never an email queue."""

    __tablename__ = "venture_outcome_follow_up"
    __table_args__ = (
        db.UniqueConstraint(
            "exit_snapshot_id", "checkpoint", name="uq_outcome_follow_up_snapshot_checkpoint"
        ),
        db.CheckConstraint(
            "checkpoint IN ('30D', '90D', '6M', '1Y', '2Y', '3Y', '5Y', '7Y', '10Y')",
            name="ck_outcome_follow_up_checkpoint",
        ),
        db.CheckConstraint(
            "status IN ('SCHEDULED', 'DUE', 'COMPLETED', 'CANCELLED', 'MISSED')",
            name="ck_outcome_follow_up_status",
        ),
        db.CheckConstraint("attempt_count >= 0", name="ck_outcome_follow_up_attempt_count"),
        db.Index("ix_outcome_follow_up_due", "status", "scheduled_for"),
        db.Index("ix_outcome_follow_up_owner_status", "user_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    exit_snapshot_id = db.Column(
        db.Integer,
        db.ForeignKey("exit_snapshot_record.id", ondelete="CASCADE"),
        nullable=False,
    )
    checkpoint = db.Column(db.String(5), nullable=False)
    scheduled_for = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(12), nullable=False, default="SCHEDULED")
    attempt_count = db.Column(db.Integer, nullable=False, default=0)
    last_error_code = db.Column(db.String(64), nullable=True)
    sent_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "exit_snapshot_id": self.exit_snapshot_id,
            "checkpoint": self.checkpoint,
            "scheduled_for": self.scheduled_for.isoformat() if self.scheduled_for else None,
            "status": self.status,
            "attempt_count": self.attempt_count,
            "sent_at": self.sent_at.isoformat() if self.sent_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class BankruptcyInsolvencyRecord(db.Model):
    """Sensitive, provenance-labelled event; only explicit evidence may verify it."""

    __tablename__ = "bankruptcy_insolvency_record"
    __table_args__ = (
        db.CheckConstraint(
            "event_kind IN ('BANKRUPTCY', 'INSOLVENCY')",
            name="ck_bankruptcy_insolvency_event_kind",
        ),
        db.CheckConstraint(
            "source_kind IN ('SELF_REPORTED', 'DOCUMENT_REVIEWED')",
            name="ck_bankruptcy_insolvency_source_kind",
        ),
        db.CheckConstraint(
            "verification_state IN ('UNVERIFIED', 'EVIDENCE_REVIEWED')",
            name="ck_bankruptcy_insolvency_verification_state",
        ),
        db.CheckConstraint(
            "(verification_state = 'UNVERIFIED' AND source_kind = 'SELF_REPORTED') OR "
            "(verification_state = 'EVIDENCE_REVIEWED' AND source_kind = 'DOCUMENT_REVIEWED' AND source_evidence_id IS NOT NULL)",
            name="ck_bankruptcy_insolvency_verification_source",
        ),
        db.Index(
            "ix_bankruptcy_insolvency_owner_venture_event",
            "user_id",
            "venture_id",
            "event_date",
        ),
        db.Index(
            "uq_bankruptcy_insolvency_single_successor",
            "supersedes_record_id",
            unique=True,
            sqlite_where=text("supersedes_record_id IS NOT NULL"),
            postgresql_where=text("supersedes_record_id IS NOT NULL"),
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey("venture_record.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_kind = db.Column(db.String(20), nullable=False)
    event_date = db.Column(db.Date, nullable=True)
    source_kind = db.Column(db.String(24), nullable=False, default="SELF_REPORTED")
    verification_state = db.Column(db.String(24), nullable=False, default="UNVERIFIED")
    source_evidence_id = db.Column(
        db.Integer,
        db.ForeignKey("evidence_ledger_entry.id", ondelete="CASCADE"),
        nullable=True,
    )
    source_version = db.Column(db.String(40), nullable=False)
    supersedes_record_id = db.Column(
        db.Integer,
        db.ForeignKey("bankruptcy_insolvency_record.id", ondelete="SET NULL"),
        nullable=True,
    )
    recorded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class OutcomeFollowUpResponse(db.Model):
    """Bounded, owner-linked response data separated from schedule state."""

    __tablename__ = "venture_outcome_follow_up_response"
    __table_args__ = (
        db.UniqueConstraint(
            "follow_up_id", name="uq_outcome_follow_up_response_follow_up"
        ),
        db.CheckConstraint(
            "source_kind IN ('SELF_REPORTED', 'PLATFORM_EVENT')",
            name="ck_outcome_response_source_kind",
        ),
        db.CheckConstraint(
            "activation_level IS NULL OR activation_level BETWEEN 0 AND 8",
            name="ck_outcome_response_activation_level",
        ),
        db.CheckConstraint(
            "venture_status IS NULL OR venture_status IN ('ACTIVE', 'PAUSED', 'PIVOTED', 'CLOSED_RESPONSIBLY', 'CLOSED_WITH_LOSS', 'SOLD_MERGED', 'UNKNOWN')",
            name="ck_outcome_response_venture_status",
        ),
        db.CheckConstraint(
            "insolvency_status IS NULL OR insolvency_status IN ('BANKRUPTCY', 'INSOLVENCY', 'NO_KNOWN_EVENT', 'UNKNOWN', 'PREFER_NOT_TO_SAY')",
            name="ck_outcome_response_insolvency_status",
        ),
        db.CheckConstraint(
            "insolvency_event_date IS NULL OR insolvency_status IN ('BANKRUPTCY', 'INSOLVENCY')",
            name="ck_outcome_response_insolvency_date_requires_event",
        ),
        db.Index("ix_outcome_response_owner_created", "user_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    follow_up_id = db.Column(
        db.Integer,
        db.ForeignKey("venture_outcome_follow_up.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_kind = db.Column(db.String(20), nullable=False, default="SELF_REPORTED")
    venture_status = db.Column(db.String(24), nullable=True)
    activation_level = db.Column(db.Integer, nullable=True)
    first_external_commitment = db.Column(db.Boolean, nullable=True)
    formal_launch = db.Column(db.Boolean, nullable=True)
    revenue_or_funding = db.Column(db.Boolean, nullable=True)
    responsible_stop = db.Column(db.Boolean, nullable=True)
    debt_increased = db.Column(db.Boolean, nullable=True)
    founder_reported_harm = db.Column(db.Boolean, nullable=True)
    insolvency_status = db.Column(db.String(24), nullable=True)
    insolvency_event_date = db.Column(db.Date, nullable=True)
    survey_version = db.Column(db.String(40), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "follow_up_id": self.follow_up_id,
            "source_kind": self.source_kind,
            "venture_status": self.venture_status,
            "activation_level": self.activation_level,
            "first_external_commitment": self.first_external_commitment,
            "formal_launch": self.formal_launch,
            "revenue_or_funding": self.revenue_or_funding,
            "responsible_stop": self.responsible_stop,
            "debt_increased": self.debt_increased,
            "founder_reported_harm": self.founder_reported_harm,
            "insolvency_status": self.insolvency_status,
            "insolvency_event_date": self.insolvency_event_date.isoformat() if self.insolvency_event_date else None,
            "survey_version": self.survey_version,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
