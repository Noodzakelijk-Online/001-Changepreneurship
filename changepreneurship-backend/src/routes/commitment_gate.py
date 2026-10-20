"""Authenticated endpoints for high-consequence action confirmation."""
from flask import Blueprint, jsonify, request

from src.models.user_action import UserAction
from src.services.commitment_gate_service import (
    COMMITMENT_DISCLOSURE_VERSION,
    CommitmentGateError,
    CommitmentGateService,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter


commitment_gate_bp = Blueprint('commitment_gate', __name__)
_service = CommitmentGateService()


@commitment_gate_bp.route('/commitment-gates/<int:action_id>/confirm', methods=['POST'])
@limiter.limit('30 per hour')
def confirm_commitment(action_id: int):
    user, _session, error, status_code = verify_session_token()
    if error:
        return jsonify(error), status_code

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Request body must be a JSON object'}), 400

    action = UserAction.query.filter_by(id=action_id, user_id=user.id).with_for_update().first()
    if not action:
        return jsonify({'error': 'Action not found'}), 404

    try:
        confirmation = _service.confirm(
            user_id=user.id,
            action=action,
            commitment_type=data.get('commitment_type'),
            acknowledged=data.get('acknowledged'),
            disclosure_version=data.get('disclosure_version'),
        )
    except CommitmentGateError:
        return jsonify({
            'error': 'Commitment confirmation is invalid or no longer matches this action.',
            'error_code': 'COMMITMENT_CONFIRMATION_INVALID',
        }), 409
    return jsonify({
        'confirmation': confirmation.to_dict(),
        'disclosure_version': COMMITMENT_DISCLOSURE_VERSION,
    }), 200
