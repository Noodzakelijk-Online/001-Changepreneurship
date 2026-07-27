"""
Sandbox routes — P2-2

Internal sandbox receive endpoint. Only active when ENABLE_TEST_HELPERS=true.

POST /api/v1/sandbox/receive
  Receives an outbound payload from SandboxWebhookExecutor.
  Records it in SandboxReceiptLog and returns a receipt_id.

GET /api/v1/sandbox/receipts
  List recent sandbox receipts for the authenticated user.
  Useful for verifying execution in E2E tests.
"""
import logging
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request

from src.models.assessment import db
from src.routes.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

sandbox_bp = Blueprint('sandbox', __name__)


# ---------------------------------------------------------------------------
# POST /api/v1/sandbox/receive  — accepts delivery from SandboxWebhookExecutor
# ---------------------------------------------------------------------------
@sandbox_bp.route('/sandbox/receive', methods=['POST'])
@limiter.limit('200 per hour')
def sandbox_receive():
    """
    P2-2: Internal sandbox delivery endpoint.

    Accepts JSON payload, records it, returns receipt_id.
    No auth required — the payload itself carries action_id/user_id provenance.
    Rate-limited to prevent abuse.
    """
    data = request.get_json(silent=True) or {}

    request_id = data.get('request_id') or str(uuid.uuid4())
    receipt_id = str(uuid.uuid4())
    received_at = datetime.utcnow().isoformat()

    # Persist to sandbox_receipt table
    try:
        from src.models.sandbox_receipt import SandboxReceipt
        existing = SandboxReceipt.query.filter_by(request_id=request_id).first()
        if existing:
            return jsonify({
                'status': 'received',
                'request_id': existing.request_id,
                'receipt_id': existing.receipt_id,
                'received_at': existing.received_at.isoformat(),
            }), 200
        rec = SandboxReceipt(
            request_id=request_id,
            receipt_id=receipt_id,
            action_id=data.get('action_id'),
            user_id=data.get('user_id'),
            action_type=data.get('action_type'),
            payload=data,
            received_at=datetime.utcnow(),
        )
        db.session.add(rec)
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.exception('[Sandbox] Could not persist SandboxReceipt')
        return jsonify({'error': 'Sandbox receipt could not be recorded'}), 503

    logger.info(
        '[Sandbox] Received request_id=%s action_id=%s → receipt_id=%s',
        request_id, data.get('action_id'), receipt_id,
    )

    return jsonify({
        'status': 'received',
        'request_id': request_id,
        'receipt_id': receipt_id,
        'received_at': received_at,
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/sandbox/receipts  — list recent receipts (test verification)
# ---------------------------------------------------------------------------
@sandbox_bp.route('/sandbox/receipts', methods=['GET'])
@limiter.limit('60 per hour')
def sandbox_receipts():
    """
    P2-2: List recent sandbox receipts for auth user (test verification).
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    try:
        from src.models.sandbox_receipt import SandboxReceipt
        rows = (
            SandboxReceipt.query
            .filter_by(user_id=user.id)
            .order_by(SandboxReceipt.received_at.desc())
            .limit(50)
            .all()
        )
        return jsonify({'receipts': [r.to_dict() for r in rows]}), 200
    except Exception:
        logger.exception('[Sandbox] receipts query failed user_id=%d', user.id)
        return jsonify({'receipts': []}), 200
