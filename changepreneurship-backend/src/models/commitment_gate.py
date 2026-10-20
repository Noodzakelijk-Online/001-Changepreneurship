"""Durable owner confirmation for high-consequence founder decisions."""
from datetime import datetime

from sqlalchemy import UniqueConstraint

from src.models.assessment import db


class CommitmentConfirmation(db.Model):
    """Append-only acknowledgement tied to one exact action payload."""

    __tablename__ = 'commitment_confirmation'
    __table_args__ = (
        UniqueConstraint(
            'user_id', 'action_id', 'commitment_type', 'action_fingerprint',
            'disclosure_version',
            name='uq_commitment_confirmation_action_fingerprint',
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    action_id = db.Column(
        db.Integer,
        db.ForeignKey('user_action.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    commitment_type = db.Column(db.String(40), nullable=False)
    action_fingerprint = db.Column(db.String(64), nullable=False)
    disclosure_version = db.Column(db.String(80), nullable=False)
    confirmed_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'action_id': self.action_id,
            'commitment_type': self.commitment_type,
            'disclosure_version': self.disclosure_version,
            'confirmed_at': self.confirmed_at.isoformat() if self.confirmed_at else None,
        }
