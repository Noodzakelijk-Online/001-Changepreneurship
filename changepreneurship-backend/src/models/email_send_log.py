"""
EmailSendLog — Sprint 3 real live executor audit trail.

Mirrors sandbox_execution_log.py's fields but for the real (non-sandbox)
SMTP executor: every attempted send — success or failure — gets a row.
CEO §7.2 "never silently delete/overwrite history": this table is append-only.
"""
import hashlib
from datetime import datetime

from src.models.assessment import db

STATUS_PENDING = 'PENDING'
STATUS_SENT = 'SENT'
STATUS_FAILED = 'FAILED'


class EmailSendLog(db.Model):
    __tablename__ = 'email_send_log'

    id              = db.Column(db.Integer, primary_key=True)
    user_id         = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='CASCADE'), nullable=False, index=True)
    venture_id      = db.Column(db.Integer, nullable=True)
    action_id       = db.Column(db.Integer, db.ForeignKey('user_action.id', ondelete='CASCADE'), nullable=False, index=True)
    connection_id   = db.Column(db.Integer, db.ForeignKey('external_connection.id', ondelete='SET NULL'), nullable=True)
    recipient_email = db.Column(db.String(255), nullable=False)
    subject         = db.Column(db.String(255), nullable=True)
    content_hash    = db.Column(db.String(64), nullable=False)
    status          = db.Column(db.String(20), nullable=False, default=STATUS_PENDING)
    smtp_response   = db.Column(db.String(500), nullable=True)
    sent_at         = db.Column(db.DateTime, nullable=True)
    created_at      = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    @staticmethod
    def payload_hash(recipient_email: str, subject: str, body: str) -> str:
        raw = f'{recipient_email}|{subject}|{body}'.encode('utf-8')
        return hashlib.sha256(raw).hexdigest()

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'action_id': self.action_id,
            'connection_id': self.connection_id,
            'recipient_email': self.recipient_email,
            'subject': self.subject,
            'status': self.status,
            'smtp_response': self.smtp_response,
            'sent_at': self.sent_at.isoformat() if self.sent_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }
