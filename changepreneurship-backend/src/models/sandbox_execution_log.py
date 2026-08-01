"""
SandboxExecutionLog — P2-2

Immutable audit record for every sandbox executor run.

CEO doctrine: live execution must be traceable.
Sandbox execution IS real execution — it just targets an internal endpoint
instead of an external provider. Every field required by P2-2 is stored here.

Fields:
  connection_id       — ExternalConnection used for the execution
  executor_type       — 'SANDBOX_WEBHOOK'
  execution_mode      — 'LIVE_EXTERNAL_SEND' (sandbox counts as live)
  content_hash        — SHA-256 of the outbound payload
  outbound_payload    — full JSON payload sent to sandbox endpoint
  external_request_id — UUID generated for outbound request
  external_receipt_id — receipt UUID returned by sandbox endpoint
  execution_started_at / execution_finished_at
  approval_id         — action.id that was approved
  approval_status     — approval_status at time of execution (must be APPROVED)
  result_summary      — human-readable summary of outcome
  status              — DELIVERED | FAILED

IMMUTABLE: rows are never updated after creation.
"""
import hashlib
import json
from datetime import datetime

from src.models.assessment import db


class SandboxExecutionLog(db.Model):
    """Immutable record of a sandbox executor run."""
    __tablename__ = 'sandbox_execution_log'

    id = db.Column(db.Integer, primary_key=True)

    # Provenance
    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id', ondelete='CASCADE'),
        nullable=False,
        index=True,
    )
    venture_id = db.Column(
        db.Integer,
        db.ForeignKey('venture_record.id', ondelete='SET NULL'),
        nullable=True,
    )
    action_id = db.Column(
        db.Integer,
        db.ForeignKey('user_action.id', ondelete='SET NULL'),
        nullable=True,
        index=True,
    )

    # Connection used
    connection_id = db.Column(db.Integer, nullable=True)   # ExternalConnection.id (no FK — may be null for sandbox-only)

    # Executor identity
    executor_type   = db.Column(db.String(50), nullable=False, default='SANDBOX_WEBHOOK')
    execution_mode  = db.Column(db.String(40), nullable=False, default='LIVE_EXTERNAL_SEND')

    # Payload integrity
    content_hash      = db.Column(db.String(64), nullable=False)   # SHA-256 of outbound_payload
    outbound_payload  = db.Column(db.JSON, nullable=False)

    # External IDs (sandbox-generated)
    external_request_id = db.Column(db.String(64), nullable=False)
    external_receipt_id = db.Column(db.String(64), nullable=True)   # set on delivery

    # Timestamps
    execution_started_at  = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    execution_finished_at = db.Column(db.DateTime, nullable=True)

    # Approval provenance
    approval_id     = db.Column(db.Integer, nullable=True)   # same as action_id normally
    approval_status = db.Column(db.String(30), nullable=True)

    # Result
    result_summary = db.Column(db.Text, nullable=True)
    status         = db.Column(db.String(20), nullable=False, default='PENDING')
    # PENDING (contact may have occurred) | DELIVERED | FAILED (definitely unsent)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    @staticmethod
    def payload_hash(payload: dict) -> str:
        """SHA-256 of canonically sorted JSON payload."""
        return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

    def to_dict(self) -> dict:
        return {
            'id':                   self.id,
            'user_id':              self.user_id,
            'venture_id':           self.venture_id,
            'action_id':            self.action_id,
            'connection_id':        self.connection_id,
            'executor_type':        self.executor_type,
            'execution_mode':       self.execution_mode,
            'content_hash':         self.content_hash,
            'external_request_id':  self.external_request_id,
            'external_receipt_id':  self.external_receipt_id,
            'execution_started_at': self.execution_started_at.isoformat() if self.execution_started_at else None,
            'execution_finished_at': self.execution_finished_at.isoformat() if self.execution_finished_at else None,
            'approval_id':          self.approval_id,
            'approval_status':      self.approval_status,
            'result_summary':       self.result_summary,
            'status':               self.status,
            'created_at':           self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self):
        return f'<SandboxExecutionLog id={self.id} action_id={self.action_id} status={self.status}>'
