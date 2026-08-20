"""
Sandbox routes — P2-2

Internal sandbox receive endpoint. Only active for explicitly enabled sandbox
execution or non-production test helpers.

POST /api/v1/sandbox/receive
  Receives an outbound payload from SandboxWebhookExecutor.
  Records it in SandboxReceiptLog and returns a receipt_id.

GET /api/v1/sandbox/receipts
  List paginated sandbox receipts for the authenticated user.
  Useful for verifying execution in E2E tests.
"""
import logging
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request
from sqlalchemy import select

from src.models.assessment import db, lock_user_rows_for_update
from src.models.sandbox_execution_log import SandboxExecutionLog
from src.models.sandbox_receipt import SandboxReceipt
from src.models.user_action import UserAction
from src.routes.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.pagination import page_args, paginate_query
from src.utils.sandbox_signing import (
    SIGNATURE_HEADER,
    SandboxSigningConfigurationError,
    verify_sandbox_signature,
)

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

    Accepts an authenticated executor payload, records it, returns receipt_id.
    """
    raw_body = request.get_data(cache=True)
    try:
        signature_is_valid = verify_sandbox_signature(
            raw_body,
            request.headers.get(SIGNATURE_HEADER),
        )
    except SandboxSigningConfigurationError:
        logger.error("[Sandbox] Signing secret unavailable at receive boundary")
        return jsonify({"error": "Sandbox receiver is unavailable"}), 503
    if not signature_is_valid:
        return jsonify({"error": "Invalid sandbox signature"}), 401

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400

    request_id = data.get("request_id")
    action_id = data.get("action_id")
    if (
        not isinstance(request_id, str)
        or not request_id
        or len(request_id) > 64
        or not isinstance(action_id, int)
        or isinstance(action_id, bool)
    ):
        return jsonify({"error": "Invalid sandbox request"}), 400

    # Persist to sandbox_receipt table
    try:
        action = db.session.get(UserAction, action_id)
        if action is None:
            db.session.rollback()
            return jsonify({
                "error": "Sandbox request does not match an execution",
            }), 409
        # Preserve the global User -> dependent-row lock order. The outbound
        # executor holds the separate erasure advisory fence, not this row, so
        # a real loopback receiver can commit without waiting on its sender.
        owner_rows = lock_user_rows_for_update([action.user_id])
        if (
            len(owner_rows) != 1
            or owner_rows[0][1] == "DELETED"
        ):
            db.session.rollback()
            return jsonify({
                "error": "Sandbox request does not match an execution",
            }), 409
        action = (
            UserAction.query
            .filter_by(id=action_id)
            .populate_existing()
            .one_or_none()
        )
        execution_log = db.session.scalar(
            select(SandboxExecutionLog)
            .where(
                SandboxExecutionLog.external_request_id == request_id,
                SandboxExecutionLog.action_id == action_id,
            )
            .with_for_update()
        )
        if (
            action is None
            or execution_log is None
            or execution_log.user_id != action.user_id
            or execution_log.approval_id != action.id
            or data.get("user_id") != action.user_id
            or data.get("action_type") != action.action_type
            or data != execution_log.outbound_payload
        ):
            db.session.rollback()
            return jsonify({"error": "Sandbox request does not match an execution"}), 409

        existing = SandboxReceipt.query.filter_by(request_id=request_id).first()
        if existing:
            if (
                existing.action_id != action.id
                or existing.user_id != action.user_id
                or existing.action_type != action.action_type
                or existing.payload != data
            ):
                db.session.rollback()
                return jsonify({"error": "Sandbox request ID payload mismatch"}), 409
            response = {
                'status': 'received',
                'request_id': existing.request_id,
                'receipt_id': existing.receipt_id,
                'received_at': existing.received_at.isoformat(),
            }
            db.session.rollback()
            return jsonify(response), 200

        receipt_id = str(uuid.uuid4())
        rec = SandboxReceipt(
            request_id=request_id,
            receipt_id=receipt_id,
            action_id=action.id,
            user_id=action.user_id,
            action_type=action.action_type,
            payload=data,
            received_at=datetime.utcnow(),
        )
        db.session.add(rec)
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error(
            '[Sandbox] Could not persist SandboxReceipt error_type=%s',
            type(exc).__name__,
        )
        return jsonify({'error': 'Sandbox receipt could not be recorded'}), 503

    logger.info(
        '[Sandbox] Received request_id=%s action_id=%s → receipt_id=%s',
        request_id, action.id, receipt_id,
    )

    return jsonify({
        'status': 'received',
        'request_id': request_id,
        'receipt_id': receipt_id,
        'received_at': rec.received_at.isoformat(),
    }), 200


# ---------------------------------------------------------------------------
# GET /api/v1/sandbox/receipts  — list recent receipts (test verification)
# ---------------------------------------------------------------------------
@sandbox_bp.route('/sandbox/receipts', methods=['GET'])
@limiter.limit('60 per hour')
def sandbox_receipts():
    """
    P2-2: List one newest-first page of sandbox receipts for test verification.
    """
    user, session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    page, per_page = page_args(request.args, default_per_page=50)
    try:
        rows, pagination = paginate_query(
            SandboxReceipt.query
            .filter_by(user_id=user.id)
            .order_by(SandboxReceipt.received_at.desc(), SandboxReceipt.id.desc()),
            page=page,
            per_page=per_page,
        )
        return jsonify({
            'receipts': [r.to_dict() for r in rows],
            'pagination': pagination,
        }), 200
    except Exception as exc:
        logger.error(
            '[Sandbox] receipts query failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            'receipts': [],
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': 0,
                'total_pages': 0,
                'has_next': False,
                'has_previous': False,
            },
        }), 200
