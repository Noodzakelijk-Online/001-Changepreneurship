"""
SandboxReceipt — P2-2

Stores incoming deliveries at the sandbox receive endpoint.
One row per POST to /api/v1/sandbox/receive.
"""
from datetime import datetime
from src.models.assessment import db


class SandboxReceipt(db.Model):
    """Records inbound delivery at sandbox receive endpoint."""
    __tablename__ = 'sandbox_receipt'

    id          = db.Column(db.Integer, primary_key=True)
    request_id  = db.Column(db.String(64), nullable=False, index=True)
    receipt_id  = db.Column(db.String(64), nullable=False, unique=True)
    action_id   = db.Column(db.Integer, nullable=True, index=True)
    user_id     = db.Column(db.Integer, nullable=True, index=True)
    action_type = db.Column(db.String(80), nullable=True)
    payload     = db.Column(db.JSON, nullable=False)
    received_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            'id':          self.id,
            'request_id':  self.request_id,
            'receipt_id':  self.receipt_id,
            'action_id':   self.action_id,
            'user_id':     self.user_id,
            'action_type': self.action_type,
            'received_at': self.received_at.isoformat() if self.received_at else None,
        }
