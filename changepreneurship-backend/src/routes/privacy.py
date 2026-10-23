"""
Privacy API — S11-1
=====================
GET  /api/v1/privacy/export          — export all user data
POST /api/v1/privacy/delete-account  — delete account and all personal data
GET  /api/v1/privacy/connected-accounts — list connected account metadata

CEO §12: Users must be able to control and delete their data.
"""
import logging

from flask import Blueprint, jsonify, make_response, request

from src.utils.auth import get_session_token, verify_session_token
from src.utils.limiter import limiter
from src.utils.pagination import page_args, paginate_query
from src.services.data_privacy_service import DataPrivacyService

logger = logging.getLogger(__name__)

privacy_bp = Blueprint('privacy', __name__)
_privacy_svc = DataPrivacyService()


@privacy_bp.route('/privacy/execution-status', methods=['GET'])
@limiter.limit('30 per minute')
def execution_status():
    """Only the current owner may read minimal execution uncertainty."""
    from src.models.assessment import db
    from src.services.privacy_execution_status import (
        PrivacyStatusUnauthorized, read_privacy_state,
    )
    user, selected, error, status = verify_session_token()
    if error:
        response = make_response(jsonify({'error': error}), status)
    else:
        owner_id, session_id, token = user.id, selected.id, get_session_token()
        try:
            db.session.rollback()
            value = read_privacy_state(owner_id, session_id, token)
            response = make_response(jsonify(value), 200)
        except PrivacyStatusUnauthorized:
            response = make_response(jsonify(error='Session is no longer valid',
                error_code='PRIVACY_STATUS_UNAUTHORIZED'), 401)
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                logger.warning('Privacy status transaction cleanup unconfirmed')
            response = make_response(jsonify(error='Privacy status could not be confirmed',
                error_code='PRIVACY_STATUS_UNAVAILABLE', retryable=True), 503)
    response.headers['Cache-Control'] = 'private, no-store'
    return response


@privacy_bp.route('/privacy/export', methods=['GET'])
@limiter.limit('5 per hour')
def export_user_data():
    """
    S11-1: Export all personal data for the authenticated user.
    Returns a JSON object with all identifiable data.
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    data = _privacy_svc.export_user_data(user.id)
    if 'error' in data:
        return jsonify(data), 500
    return jsonify(data), 200


@privacy_bp.route('/privacy/delete-account', methods=['POST'])
@limiter.limit('3 per hour')
def delete_account():
    """
    S11-1: Permanently delete all identifiable user data.

    Request body:
      { "confirm": "DELETE MY ACCOUNT", "deletion_operation_id": "<uuid>" }

    Returns a deletion receipt.
    Sessions are invalidated after deletion.
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    data = request.get_json(silent=True) or {}
    if data.get('confirm') != 'DELETE MY ACCOUNT':
        return jsonify({
            'error': 'Confirmation required',
            'detail': 'Send { "confirm": "DELETE MY ACCOUNT" } to confirm deletion',
        }), 422

    receipt = _privacy_svc.delete_account(
        user.id,
        data.get('deletion_operation_id'),
    )

    if not receipt.get('is_complete') and receipt.get('error'):
        conflict_codes = {
            'active_subscription',
            'deletion_operation_conflict',
            'pending_credit_checkout',
            'ai_execution_stop_pending',
            'ai_execution_reconciliation_pending',
        }
        code = receipt.get('code')
        if code == 'invalid_deletion_operation':
            return jsonify(receipt), 422
        return jsonify(receipt), 409 if code in conflict_codes else 500

    # A success receipt is returned only after the complete purge commits.
    response = make_response(jsonify(receipt), 200)
    response.delete_cookie('session_token', path='/')
    return response


@privacy_bp.route('/privacy/delete-account/recover', methods=['POST'])
@limiter.limit('3 per minute; 10 per hour')
def recover_account_deletion():
    """Recover minimal erasure proof without requiring an erased session."""
    data = request.get_json(silent=True) or {}
    receipt = _privacy_svc.recover_deletion(data.get('deletion_operation_id'))
    if receipt is None:
        # Invalid and unknown bearers are intentionally indistinguishable.
        return jsonify({'error': 'Deletion receipt not found'}), 404
    response = make_response(jsonify(receipt), 200)
    response.delete_cookie('session_token', path='/')
    return response


@privacy_bp.route('/privacy/connected-accounts', methods=['GET'])
@limiter.limit('30 per hour')
def get_connected_accounts():
    """
    S11-1: List one bounded page of connected account metadata.
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    try:
        from src.models.external_connection import ExternalConnection
        page, per_page = page_args(request.args, default_per_page=50)
        connections, pagination = paginate_query(
            ExternalConnection.query
            .filter_by(user_id=user.id)
            .order_by(
                ExternalConnection.created_at.desc(),
                ExternalConnection.id.desc(),
            ),
            page=page,
            per_page=per_page,
        )
        return jsonify({
            'connections': [
                {
                    'id': c.id,
                    'provider': c.platform,
                    'connected_at': c.connected_at.isoformat() if c.connected_at else None,
                }
                for c in connections
            ],
            'pagination': pagination,
        }), 200
    except Exception as exc:
        logger.error(
            '[Privacy] get_connected_accounts failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Connected accounts could not be loaded'}), 500
