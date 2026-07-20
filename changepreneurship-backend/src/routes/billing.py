"""Transparent attributable-usage billing endpoints.

The commercial model is deliberately not subscription tiers: resource-consuming
actions are priced at actual provider cost x 2.5 and each charge has a receipt.
"""
from __future__ import annotations

import logging

from flask import Blueprint, jsonify, request

from src.models.credits import CREDIT_VALUE_EUR, MARKUP_MULTIPLIER
from src.services import credit_service
from src.services.stripe_checkout_service import StripeCheckoutError, StripeCheckoutService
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
        "replenishment": {
            "available": StripeCheckoutService.configured(),
            "minimum_credits": StripeCheckoutService.MIN_CREDITS,
            "maximum_credits": StripeCheckoutService.MAX_CREDITS,
            "currency": "EUR",
        },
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


@billing_bp.route("/billing/credit-checkout", methods=["POST"])
@limiter.limit("10 per hour")
def create_credit_checkout():
    """Create a Stripe-hosted, one-time Checkout Session for prepaid credits."""
    user, _session, error, code = verify_session_token()
    if error:
        return jsonify(error), code
    body = request.get_json(silent=True) or {}
    credits = body.get("credits")
    try:
        checkout = StripeCheckoutService.create_session(user.id, getattr(user, "email", None), credits)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except StripeCheckoutError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception:
        logger.exception("[billing] Stripe checkout creation failed for user_id=%d", user.id)
        return jsonify({"error": "Could not create secure checkout"}), 502
    return jsonify({"checkout": checkout}), 201


@billing_bp.route("/billing/stripe/webhook", methods=["POST"])
@limiter.exempt
def stripe_webhook():
    """Verify Stripe's signature before granting prepaid credits."""
    try:
        event = StripeCheckoutService.construct_event(request.get_data(), request.headers.get("Stripe-Signature"))
    except (ValueError, StripeCheckoutError) as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        logger.warning("[billing] Stripe webhook signature verification failed")
        return jsonify({"error": "Invalid Stripe webhook"}), 400

    if event.get("type") != "checkout.session.completed":
        return jsonify({"received": True}), 200
    session = event.get("data", {}).get("object", {})
    metadata = session.get("metadata") or {}
    try:
        if session.get("payment_status") != "paid" or session.get("mode") != "payment":
            raise ValueError("Checkout payment is not complete")
        if metadata.get("kind") != "venture_credit_replenishment":
            raise ValueError("Unexpected checkout type")
        user_id = int(metadata["user_id"])
        credits = int(metadata["credits"])
        expected_cents = StripeCheckoutService.price_cents(credits)
        if session.get("currency") != "eur" or int(session.get("amount_total") or 0) != expected_cents:
            raise ValueError("Checkout amount does not match requested credits")
        _entry, created = credit_service.grant_paid_credits(
            user_id=user_id,
            credits=credits,
            amount_eur=expected_cents / 100,
            provider="stripe",
            provider_reference=session["id"],
        )
    except (KeyError, TypeError, ValueError) as exc:
        logger.warning("[billing] rejected Stripe completion: %s", exc)
        return jsonify({"error": "Invalid completed checkout"}), 400
    return jsonify({"received": True, "credited": created}), 200
