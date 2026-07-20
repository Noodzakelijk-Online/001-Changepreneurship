"""Transparent attributable-usage billing endpoints.

The commercial model is deliberately not subscription tiers: resource-consuming
actions are priced at actual provider cost x 2.5 and each charge has a receipt.
"""
from __future__ import annotations

import logging

from flask import Blueprint, jsonify

from src.models.credits import CREDIT_VALUE_EUR, MARKUP_MULTIPLIER
from src.services import credit_service
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter

logger = logging.getLogger(__name__)
billing_bp = Blueprint("billing", __name__)


def _usage_payload(user_id: int) -> dict:
    return {
        "billing_model": "attributable_usage",
        "pricing": {
            "actual_cost_markup": MARKUP_MULTIPLIER,
            "credit_value_eur": CREDIT_VALUE_EUR,
            "statement": "Attributable provider cost is multiplied by 2.5. Cached and zero-cost actions are not charged.",
        },
        "account": credit_service.get_balance(user_id),
        "usage": credit_service.get_history(user_id, limit=50),
    }


@billing_bp.route("/billing/usage", methods=["GET"])
@limiter.limit("60 per hour")
def get_usage():
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    try:
        return jsonify(_usage_payload(user.id)), 200
    except Exception:
        logger.exception("[billing] get_usage failed for user_id=%d", user.id)
        return jsonify({"error": "Failed to load usage information"}), 500


@billing_bp.route("/billing/subscription", methods=["GET"])
@limiter.limit("60 per hour")
def legacy_subscription_endpoint():
    """Compatibility endpoint that returns usage data, never a subscription tier."""
    return get_usage()
