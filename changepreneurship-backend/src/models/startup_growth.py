"""Models for auth tokens, validation micro-surveys, deliverable share links, and aggregate funnel telemetry."""
from __future__ import annotations

from datetime import datetime

from src.models.assessment import db


class UserAuthToken(db.Model):
    """Hashed, single-use token for email verification and password recovery."""

    __tablename__ = 'user_auth_token'
    __table_args__ = (
        db.CheckConstraint(
            "purpose IN ('email_verification', 'password_reset')",
            name='ck_user_auth_token_purpose',
        ),
        db.UniqueConstraint('token_hash', name='uq_user_auth_token_hash'),
        db.Index('ix_user_auth_token_user_id', 'user_id'),
        db.Index('ix_user_auth_token_user_purpose', 'user_id', 'purpose'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    purpose = db.Column(db.String(32), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)
    consumed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class ValidationSurveyLink(db.Model):
    """Public micro-survey link bound to a founder venture/assumption for real customer signals."""

    __tablename__ = 'validation_survey_link'
    __table_args__ = (
        db.UniqueConstraint('slug', name='uq_validation_survey_link_slug'),
        db.Index('ix_validation_survey_link_user_id', 'user_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey('venture_record.id', ondelete='SET NULL'),
        nullable=True,
    )
    assumption_id = db.Column(
        db.Integer,
        db.ForeignKey('assumption_record.id', ondelete='SET NULL'),
        nullable=True,
    )
    slug = db.Column(db.String(48), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    problem_prompt = db.Column(db.Text, nullable=False)
    target_segment = db.Column(db.String(160), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    response_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'venture_id': self.venture_id,
            'assumption_id': self.assumption_id,
            'slug': self.slug,
            'share_path': f'/v/{self.slug}',
            'title': self.title,
            'problem_prompt': self.problem_prompt,
            'target_segment': self.target_segment,
            'is_active': bool(self.is_active),
            'response_count': self.response_count,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class ValidationSurveyResponse(db.Model):
    """Customer validation response submitted via a public survey link."""

    __tablename__ = 'validation_survey_response'
    __table_args__ = (
        db.CheckConstraint(
            'pain_severity >= 1 AND pain_severity <= 5',
            name='ck_validation_survey_pain_severity',
        ),
        db.Index('ix_validation_survey_response_survey_link_id', 'survey_link_id'),
        db.Index('ix_validation_survey_response_user_id', 'user_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    survey_link_id = db.Column(
        db.Integer,
        db.ForeignKey('validation_survey_link.id', ondelete='CASCADE'),
        nullable=False,
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    pain_severity = db.Column(db.Integer, nullable=False)
    problem_frequency = db.Column(db.String(40), nullable=False)
    current_workaround = db.Column(db.String(500), nullable=True)
    open_feedback = db.Column(db.Text, nullable=False)
    would_try_solution = db.Column(db.Boolean, nullable=False, default=False)
    evidence_entry_id = db.Column(
        db.Integer,
        db.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'),
        nullable=True,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'survey_link_id': self.survey_link_id,
            'pain_severity': self.pain_severity,
            'problem_frequency': self.problem_frequency,
            'current_workaround': self.current_workaround,
            'open_feedback': self.open_feedback,
            'would_try_solution': bool(self.would_try_solution),
            'evidence_entry_id': self.evidence_entry_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class DeliverableShareLink(db.Model):
    """Revocable, time-bounded read-only snapshot share link for a founder deliverable."""

    __tablename__ = 'deliverable_share_link'
    __table_args__ = (
        db.UniqueConstraint('token_hash', name='uq_deliverable_share_link_token_hash'),
        db.Index('ix_deliverable_share_link_user_id', 'user_id'),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey('venture_record.id', ondelete='SET NULL'),
        nullable=True,
    )
    phase_key = db.Column(db.String(32), nullable=False)
    token_hash = db.Column(db.String(64), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    snapshot_json = db.Column(db.Text, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=True)
    revoked_at = db.Column(db.DateTime, nullable=True)
    view_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def is_accessible(self, now: datetime | None = None) -> bool:
        now = now or datetime.utcnow()
        if self.revoked_at is not None:
            return False
        if self.expires_at is not None and self.expires_at <= now:
            return False
        return True

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'venture_id': self.venture_id,
            'phase_key': self.phase_key,
            'title': self.title,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'revoked_at': self.revoked_at.isoformat() if self.revoked_at else None,
            'is_active': self.is_accessible(),
            'view_count': self.view_count,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }


class FunnelDailyMetric(db.Model):
    """Privacy-first aggregate daily funnel event counter (no user_id, IP, or PII)."""

    __tablename__ = 'funnel_daily_metric'
    __table_args__ = (
        db.UniqueConstraint(
            'metric_date',
            'event_name',
            'locale',
            name='uq_funnel_daily_metric_date_event_locale',
        ),
        db.Index('ix_funnel_daily_metric_date', 'metric_date'),
    )

    id = db.Column(db.Integer, primary_key=True)
    metric_date = db.Column(db.Date, nullable=False)
    event_name = db.Column(db.String(64), nullable=False)
    locale = db.Column(db.String(8), nullable=False, default='en')
    event_count = db.Column(db.Integer, nullable=False, default=0)
