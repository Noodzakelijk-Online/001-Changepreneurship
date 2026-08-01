"""
Privacy API — S11-1
=====================
GET  /api/v1/privacy/export          — export all user data
POST /api/v1/privacy/delete-account  — delete account and all personal data
GET  /api/v1/privacy/connected-accounts — list connected account metadata

CEO §12: Users must be able to control and delete their data.
"""
import logging

from flask import Blueprint, jsonify, request

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.services.data_privacy_service import DataPrivacyService

logger = logging.getLogger(__name__)

privacy_bp = Blueprint('privacy', __name__)
_privacy_svc = DataPrivacyService()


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

    Request body: { "confirm": "DELETE MY ACCOUNT" }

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

    receipt = _privacy_svc.delete_account(user.id)

    if not receipt.get('is_complete') and receipt.get('error'):
        conflict_codes = {'active_subscription', 'pending_credit_checkout'}
        return jsonify(receipt), 409 if receipt.get('code') in conflict_codes else 500

    # A success receipt is returned only after the complete purge commits.
    return jsonify(receipt), 200


@privacy_bp.route('/privacy/connected-accounts', methods=['GET'])
@limiter.limit('30 per hour')
def get_connected_accounts():
    """
    S11-1: List connected account metadata for the authenticated user.
    """
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify({'error': error}), status_code

    try:
        from src.models.external_connection import ExternalConnection
        connections = ExternalConnection.query.filter_by(user_id=user.id).all()
        return jsonify({
            'connections': [
                {
                    'id': c.id,
                    'provider': c.platform,
                    'connected_at': c.connected_at.isoformat() if c.connected_at else None,
                }
                for c in connections
            ]
        }), 200
    except Exception as exc:
        logger.error(
            '[Privacy] get_connected_accounts failed user_id=%d error_type=%s',
            user.id,
            type(exc).__name__,
        )
        return jsonify({'error': 'Connected accounts could not be loaded'}), 500
