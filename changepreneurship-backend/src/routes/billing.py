"""
Billing routes — TASK-17
==========================
GET /api/v1/billing/subscription  — return current user's subscription info
"""
from __future__ import annotations

import logging

from flask import Blueprint, jsonify

from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)

billing_bp = Blueprint('billing', __name__)


@billing_bp.route('/billing/subscription', methods=['GET'])
@limiter.limit('60 per hour')
def get_subscription():
    """Return the authenticated user's subscription tier and status."""
    user, _s, error, code = verify_session_token()
    if error:
        return jsonify(error), code

    try:
        from src.models.subscription import UserSubscription, TIER_FREE, STATUS_ACTIVE
        sub = UserSubscription.query.filter_by(user_id=user.id).first()
        if sub is None:
            # No subscription row — user is FREE
            return jsonify({
                'tier': TIER_FREE,
                'effective_tier': TIER_FREE,
                'status': STATUS_ACTIVE,
                'period_end': None,
                'stripe_customer_id': None,
            }), 200
        return jsonify(sub.to_dict()), 200
    except Exception:
        logger.exception('[billing] get_subscription failed for user_id=%d', user.id)
        return jsonify({'error': 'Failed to load subscription'}), 500
