"""
Credits API — Sprint 2
=======================
CEO §8.1 "Consumption, Credits & Cost Control Block" (19704-19732): the user
must always be able to see current balance, monthly cap, and usage history.

Endpoints:
  GET /api/v1/credits/balance  — current balance, monthly cap, spend this cycle
  GET /api/v1/credits/history  — recent ledger entries (what was charged and why)
"""
from flask import Blueprint, jsonify, request

from src.services import credit_service
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

credits_bp = Blueprint('credits', __name__)


@credits_bp.route('/credits/balance', methods=['GET'])
@limiter.limit('120 per hour')
def get_balance():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    return jsonify(credit_service.get_balance(user.id)), 200


@credits_bp.route('/credits/history', methods=['GET'])
@limiter.limit('120 per hour')
def get_history():
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    requested_limit = request.args.get('limit', default=50, type=int)
    limit = min(max(requested_limit or 50, 1), 200)
    return jsonify({'entries': credit_service.get_history(user.id, limit=limit)}), 200
