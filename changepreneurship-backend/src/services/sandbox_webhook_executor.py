"""
SandboxWebhookExecutor — P2-2

First honest live/sandbox executor.

This executor proves the CEO loop end-to-end:
  APPROVED → EXECUTING → EXECUTED

It does NOT fake execution. It sends a real HTTP POST to an internal
sandbox receive endpoint (`/api/v1/sandbox/receive`), which records the
delivery and returns a receipt. This is not pretend—it is a real send
to a controlled target.

Why this qualifies as a live executor:
  1. Action transitions APPROVED → EXECUTING → EXECUTED automatically.
  2. No human confirmation step needed.
  3. Full audit trail is stored in SandboxExecutionLog.
  4. Cannot execute twice (content_hash idempotency check).
  5. Connection_id, executor_type, outbound payload, receipt ID all stored.

Configuration:
  SANDBOX_EXECUTOR_ENABLED=true — enables this executor + SANDBOX_OUTREACH action type
  SANDBOX_RECEIVE_URL — override internal URL (default: http://localhost:5000/api/v1/sandbox/receive)

Action types supported:
  SANDBOX_OUTREACH — internal sandbox outreach test action
"""
import hashlib
import json
import logging
import os
import uuid
from datetime import datetime
from typing import Optional

import requests

logger = logging.getLogger(__name__)

EXECUTOR_TYPE = 'SANDBOX_WEBHOOK'
EXECUTION_MODE = 'LIVE_EXTERNAL_SEND'

_DEFAULT_RECEIVE_URL = 'http://localhost:5000/api/v1/sandbox/receive'


class SandboxWebhookExecutor:
    """
    Sends action payload to internal sandbox receive endpoint.
    Stores full audit log in SandboxExecutionLog.
    Returns result_data with all required P2-2 fields.
    """

    def __init__(self):
        self.receive_url = os.environ.get('SANDBOX_RECEIVE_URL', _DEFAULT_RECEIVE_URL)
        self.timeout_seconds = int(os.environ.get('SANDBOX_EXECUTOR_TIMEOUT', '5'))

    def execute(self, action, user_id: int, venture_id: Optional[int] = None,
                connection_id: Optional[int] = None) -> dict:
        """
        Execute action through sandbox.

        Parameters
        ----------
        action : UserAction
        user_id : int
        venture_id : int | None
        connection_id : int | None  — ExternalConnection.id if one exists

        Returns
        -------
        result_data dict with all P2-2 required fields.

        Raises
        ------
        RuntimeError — if sandbox endpoint unreachable or returns non-2xx
        """
        from src.models.sandbox_execution_log import SandboxExecutionLog
        from src.models.assessment import db
        from src.models.user_action import UserAction

        # Serialize deliveries for the immutable action row.  The caller may
        # have transitioned this instance to EXECUTING in a separate
        # transaction, so re-load it here and hold the row lock through the
        # idempotency check and outbound send.  A retry then observes the
        # first DELIVERED log before it can send a second request.
        locked_action = (
            db.session.query(UserAction)
            .filter_by(id=action.id)
            .with_for_update()
            .one_or_none()
        )
        if locked_action is None:
            raise RuntimeError(f'Action {action.id} no longer exists')
        action = locked_action

        started_at = datetime.utcnow()
        request_id = f'action-{action.id}'

        # Build outbound payload
        payload = {
            'request_id':    request_id,
            'action_id':     action.id,
            'action_type':   action.action_type,
            'user_id':       user_id,
            'venture_id':    venture_id,
            'phase_id':      action.phase_id,
            'source_version': action.source_version,
            'action_data':   action.action_data or {},
            'sent_at':       started_at.isoformat(),
        }

        # Exclude per-attempt metadata. A fresh request_id/timestamp must not
        # turn a retry of the same approved action into a second delivery.
        content_hash = SandboxExecutionLog.payload_hash({
            'action_id': action.id,
            'action_type': action.action_type,
            'user_id': user_id,
            'venture_id': venture_id,
            'phase_id': action.phase_id,
            'source_version': action.source_version,
            'action_data': action.action_data or {},
        })

        # Idempotency is anchored to the immutable approved action.  Looking
        # up by action_id (rather than only the current hash) also recognizes
        # DELIVERED rows written by older versions that hashed the full
        # per-attempt payload, including request_id and sent_at.
        existing = SandboxExecutionLog.query.filter_by(
            action_id=action.id,
            status='DELIVERED',
        ).first()
        if existing:
            raise RuntimeError(
                f'Action {action.id} already executed via sandbox '
                f'(receipt={existing.external_receipt_id}). Cannot execute twice.'
            )

        log = SandboxExecutionLog.query.filter_by(
            action_id=action.id,
            status='PENDING',
        ).first()
        if log is None:
            # Persist a stable provider-facing id before dispatch. A retry can
            # then ask the sandbox for the same receipt without a second send.
            log = SandboxExecutionLog(
                user_id=user_id,
                venture_id=venture_id,
                action_id=action.id,
                connection_id=connection_id,
                executor_type=EXECUTOR_TYPE,
                execution_mode=EXECUTION_MODE,
                content_hash=content_hash,
                outbound_payload=payload,
                external_request_id=request_id,
                execution_started_at=started_at,
                approval_id=action.id,
                approval_status=action.approval_status,
                status='PENDING',
            )
            db.session.add(log)
            db.session.commit()
        else:
            request_id = log.external_request_id
            payload = log.outbound_payload

        # Send to sandbox receive endpoint
        receipt_id = None
        try:
            resp = requests.post(
                self.receive_url,
                json=payload,
                timeout=self.timeout_seconds,
                headers={'Content-Type': 'application/json', 'X-Sandbox-Request-Id': request_id},
            )
            if resp.status_code not in (200, 201):
                raise RuntimeError(
                    f'Sandbox receive returned {resp.status_code}: {resp.text[:200]}'
                )
            resp_body = resp.json()
            receipt_id = resp_body.get('receipt_id', str(uuid.uuid4()))
        except requests.exceptions.RequestException as exc:
            log.status = 'FAILED'
            log.result_summary = f'Sandbox unreachable: {exc}'
            log.execution_finished_at = datetime.utcnow()
            db.session.commit()
            raise RuntimeError(f'Sandbox executor failed: {exc}') from exc

        # Mark DELIVERED
        finished_at = datetime.utcnow()
        log.external_receipt_id = receipt_id
        log.execution_finished_at = finished_at
        log.status = 'DELIVERED'
        log.result_summary = (
            f'Sandbox delivery confirmed. request_id={request_id} receipt_id={receipt_id}'
        )
        db.session.commit()

        logger.info(
            '[SandboxWebhookExecutor] action_id=%s delivered request_id=%s receipt_id=%s',
            action.id, request_id, receipt_id,
        )

        return {
            'artifact_type':        'SANDBOX_WEBHOOK_DELIVERY',
            'execution_mode':       EXECUTION_MODE,
            'executor_type':        EXECUTOR_TYPE,
            'connection_id':        connection_id,
            'external_request_id':  request_id,
            'external_receipt_id':  receipt_id,
            'content_hash':         content_hash,
            'execution_started_at': started_at.isoformat(),
            'execution_finished_at': finished_at.isoformat(),
            'approval_id':          action.id,
            'approval_status_at_execution': action.approval_status,
            'result_summary':       log.result_summary,
            'sandbox_log_id':       log.id,
            'manual_confirmation_required': False,
        }
