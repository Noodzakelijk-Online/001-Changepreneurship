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
  SANDBOX_WEBHOOK_SECRET — dedicated callback HMAC secret (minimum 32 bytes)
  SANDBOX_RECEIVE_URL — override internal URL (default: http://localhost:5000/api/v1/sandbox/receive)

Action types supported:
  SANDBOX_OUTREACH — internal sandbox outreach test action
"""
import json
import logging
import os
import uuid
from datetime import datetime
from typing import Optional

import requests

from src.utils.operator_safety_stop import (
    EXTERNAL_ACTIONS,
    OperatorSafetyStopActive,
    require_capability_enabled,
)
from src.utils.sandbox_signing import (
    SIGNATURE_HEADER,
    sandbox_signing_secret,
    sign_sandbox_body,
)

logger = logging.getLogger(__name__)

EXECUTOR_TYPE = 'SANDBOX_WEBHOOK'
EXECUTION_MODE = 'LIVE_EXTERNAL_SEND'
PRE_CONTACT_RETRYABLE = (
    'Sandbox dispatch stopped before provider contact; retry is safe.'
)

_DEFAULT_RECEIVE_URL = 'http://localhost:5000/api/v1/sandbox/receive'


class SandboxWebhookExecutor:
    """
    Sends action payload to internal sandbox receive endpoint.
    Stores full audit log in SandboxExecutionLog.
    Returns result_data with all required P2-2 fields.
    """

    def __init__(self):
        sandbox_signing_secret()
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
        from src.models.assessment import (
            User,
            db,
            lock_user_erasure_fences,
            lock_user_rows_for_update,
        )
        from src.models.sandbox_execution_log import SandboxExecutionLog
        from src.models.sandbox_receipt import SandboxReceipt
        from src.models.user_action import UserAction

        def lock_active_owner() -> bool:
            rows = lock_user_rows_for_update([user_id])
            return bool(
                len(rows) == 1
                and rows[0][1] != 'DELETED'
            )

        # Serialize setup for the immutable action row. The caller may have
        # transitioned this instance to EXECUTING in a separate transaction,
        # so re-load it here for the idempotency check. After the durable
        # PENDING boundary below, the active-owner/action fence is reacquired
        # and retained through outbound contact.
        if not lock_active_owner():
            raise RuntimeError('Sandbox action owner is no longer active')
        locked_action = (
            db.session.query(UserAction)
            .filter_by(id=action.id, user_id=user_id)
            .populate_existing()
            .with_for_update()
            .one_or_none()
        )
        if locked_action is None:
            raise RuntimeError(f'Action {action.id} no longer exists')
        action = locked_action

        started_at = datetime.utcnow()
        request_id = str(uuid.uuid4())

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

        log = (
            SandboxExecutionLog.query
            .filter(
                SandboxExecutionLog.action_id == action.id,
                SandboxExecutionLog.status.in_(('PENDING', 'FAILED')),
            )
            .order_by(SandboxExecutionLog.id.desc())
            .first()
        )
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
                result_summary=PRE_CONTACT_RETRYABLE,
                status='FAILED',
            )
            db.session.add(log)
            db.session.commit()
        else:
            started_at = log.execution_started_at
            request_id = log.external_request_id
            payload = log.outbound_payload
            content_hash = log.content_hash
            connection_id = log.connection_id
            if log.status == 'PENDING':
                db.session.commit()
                raise RuntimeError(
                    'Sandbox delivery is pending reconciliation; refusing '
                    'an automatic resend.'
                )
            if log.result_summary != PRE_CONTACT_RETRYABLE:
                db.session.commit()
                raise RuntimeError(
                    'Sandbox delivery is not a definitely-unsent retry.'
                )
            db.session.commit()

        # A stopped attempt remains FAILED-before-contact, which is definitive
        # and retryable. PENDING begins only after the final operator check.
        require_capability_enabled(EXTERNAL_ACTIONS)
        if not lock_active_owner():
            db.session.rollback()
            raise RuntimeError('Sandbox action owner is no longer active')
        action = (
            db.session.query(UserAction)
            .filter_by(id=action.id, user_id=user_id)
            .populate_existing()
            .with_for_update()
            .one_or_none()
        )
        log = (
            SandboxExecutionLog.query
            .filter_by(id=log.id, action_id=action.id if action else None)
            .populate_existing()
            .with_for_update()
            .one_or_none()
        )
        if (
            action is None
            or log is None
            or log.status != 'FAILED'
            or log.result_summary != PRE_CONTACT_RETRYABLE
        ):
            db.session.rollback()
            raise RuntimeError(
                'Sandbox delivery is no longer a definitely-unsent retry.'
            )

        # Complete every local operation that can fail before promoting the
        # durable row to PENDING. Serialization/signing failures are therefore
        # truthfully recoverable as definitely unsent.
        body = json.dumps(
            payload,
            ensure_ascii=False,
            separators=(',', ':'),
            sort_keys=True,
        ).encode('utf-8')
        signature = sign_sandbox_body(body)
        log.status = 'PENDING'
        log.result_summary = None
        db.session.commit()

        # The PENDING outbox commit releases the setup locks. PostgreSQL now
        # takes the same transaction-scoped advisory fence as account erasure,
        # then revalidates the owner and dispatch state without row-locking
        # either one through loopback HTTP. The receiver must lock User before
        # writing SandboxReceipt, so retaining a User/Action row lock here
        # would form a sender -> receiver lock cycle.
        lock_user_erasure_fences([user_id])
        owner = (
            db.session.query(User)
            .filter_by(id=user_id)
            .populate_existing()
            .one_or_none()
        )
        if owner is None or owner.password_hash == 'DELETED':
            db.session.rollback()
            raise RuntimeError('Sandbox action owner is no longer active')
        action = (
            db.session.query(UserAction)
            .filter_by(id=action.id, user_id=user_id)
            .populate_existing()
            .one_or_none()
        )
        log = (
            SandboxExecutionLog.query
            .filter_by(id=log.id, action_id=action.id if action else None)
            .populate_existing()
            .one_or_none()
        )
        if action is None or log is None or log.status != 'PENDING':
            db.session.rollback()
            raise RuntimeError(
                'Sandbox delivery state changed before provider contact'
            )

        # Re-read the stop while the active owner is fenced and immediately
        # before contact. If it changed, restore the same request to
        # definitely-unsent.
        try:
            require_capability_enabled(EXTERNAL_ACTIONS)
        except OperatorSafetyStopActive:
            if log is not None and log.status == 'PENDING':
                log.status = 'FAILED'
                log.result_summary = PRE_CONTACT_RETRYABLE
                db.session.commit()
            else:
                db.session.rollback()
            raise

        # Send to sandbox receive endpoint.
        try:
            resp = requests.post(
                self.receive_url,
                data=body,
                timeout=self.timeout_seconds,
                headers={
                    'Content-Type': 'application/json',
                    'X-Sandbox-Request-Id': request_id,
                    SIGNATURE_HEADER: signature,
                },
            )
            if resp.status_code not in (200, 201):
                raise RuntimeError(
                    f'Sandbox receive returned HTTP {resp.status_code}'
                )
            resp_body = resp.json()
            if not isinstance(resp_body, dict):
                raise RuntimeError('Sandbox receive returned an invalid receipt')
            receipt_id = resp_body.get('receipt_id')
            if (
                not isinstance(receipt_id, str)
                or not receipt_id
                or resp_body.get('request_id') != request_id
            ):
                raise RuntimeError('Sandbox receive returned a mismatched receipt')
        except requests.exceptions.RequestException as exc:
            # Delivery may have committed before the response was lost. Keep
            # this request pending so reconciliation/retry reuses its ID.
            log.result_summary = f'Sandbox response unavailable: {type(exc).__name__}'
            db.session.commit()
            raise RuntimeError(
                f'Sandbox executor failed ({type(exc).__name__})'
            ) from None

        receipt = SandboxReceipt.query.filter_by(
            request_id=request_id,
            receipt_id=receipt_id,
            action_id=action.id,
            user_id=user_id,
        ).one_or_none()
        if receipt is None or receipt.payload != payload:
            raise RuntimeError('Sandbox receive did not persist the matching receipt')

        # Mark DELIVERED
        lock_user_rows_for_update([user_id])
        action = (
            db.session.query(UserAction)
            .filter_by(id=action.id, user_id=user_id)
            .populate_existing()
            .with_for_update()
            .one_or_none()
        )
        log = (
            SandboxExecutionLog.query
            .filter_by(id=log.id, action_id=action.id if action else None)
            .populate_existing()
            .with_for_update()
            .one_or_none()
        )
        if action is None or log is None or log.status != 'PENDING':
            db.session.rollback()
            raise RuntimeError('Sandbox delivery state changed before receipt persistence')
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
