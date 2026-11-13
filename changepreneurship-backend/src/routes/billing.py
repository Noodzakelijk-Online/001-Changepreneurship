"""Transparent attributable-usage billing endpoints.

The commercial model is deliberately not subscription tiers: resource-consuming
actions use the account's server-approved usage multiplier and each charge has a receipt.
"""
from __future__ import annotations

import logging

from flask import Blueprint, jsonify, request

from src.models.credits import CREDIT_VALUE_EUR, INTRODUCTORY_CREDITS
from src.services import credit_service
from src.services.stripe_checkout_service import (
    StripeCheckoutConflictError,
    StripeCheckoutError,
    StripeCheckoutReconciliationError,
    StripeCheckoutService,
)
from src.utils.auth import verify_session_token
from src.utils.limiter import limiter
from src.utils.public_error import public_error_message

logger = logging.getLogger(__name__)
billing_bp = Blueprint("billing", __name__)
_CREDIT_VALIDATION_ERRORS = frozenset({
    (
        "credits must be an integer between "
        f"{StripeCheckoutService.MIN_CREDITS} and "
        f"{StripeCheckoutService.MAX_CREDITS}"
    ),
})


def _usage_payload(user_id: int) -> dict:
    markup_multiplier = credit_service.markup_multiplier_for_user(user_id)
    return {
        "billing_model": "attributable_usage",
        "introductory_credits": INTRODUCTORY_CREDITS,
        "supported_payment_methods": ["card", "ideal"],
        "pricing": {
            "actual_cost_markup": markup_multiplier,
            "credit_value_eur": CREDIT_VALUE_EUR,
            "introductory_credits": INTRODUCTORY_CREDITS,
            "statement": (
                f"Attributable provider cost is multiplied by {markup_multiplier:g}. "
                "Cached and zero-cost actions are not charged."
            ),
        },
        "account": credit_service.get_balance(user_id),
        "usage": credit_service.get_history(user_id, limit=50),
        "replenishment": {
            "available": StripeCheckoutService.configured(),
            "minimum_credits": StripeCheckoutService.MIN_CREDITS,
            "maximum_credits": StripeCheckoutService.MAX_CREDITS,
            "currency": "EUR",
            "supported_payment_methods": ["card", "ideal"],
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
    except Exception as exc:
        logger.error(
            "[billing] get_usage failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": "Failed to load usage information",
            "error_code": "BILLING_USAGE_UNAVAILABLE",
        }), 500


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
        checkout = StripeCheckoutService.create_session(user.id, credits)
    except ValueError as exc:
        return jsonify({
            "error": public_error_message(
                exc,
                _CREDIT_VALIDATION_ERRORS,
                "Invalid credit checkout request",
            ),
            "error_code": "INVALID_CREDIT_AMOUNT",
        }), 400
    except StripeCheckoutConflictError as exc:
        logger.info(
            "[billing] Stripe checkout conflict user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": "A credit checkout is already in progress",
            "error_code": "CREDIT_CHECKOUT_CONFLICT",
        }), 409
    except StripeCheckoutError as exc:
        logger.warning(
            "[billing] Stripe checkout unavailable user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": "Credit checkout is temporarily unavailable",
            "error_code": "CREDIT_CHECKOUT_UNAVAILABLE",
        }), 503
    except Exception as exc:
        logger.error(
            "[billing] Stripe checkout creation failed user_id=%s error_type=%s",
            user.id,
            type(exc).__name__,
        )
        return jsonify({
            "error": "Could not create secure checkout",
            "error_code": "CREDIT_CHECKOUT_FAILED",
        }), 502
    return jsonify({"checkout": checkout}), 201


@billing_bp.route("/billing/stripe/webhook", methods=["POST"])
@limiter.exempt
def stripe_webhook():
    """Verify Stripe's signature before granting prepaid credits."""
    try:
        event = StripeCheckoutService.construct_event(request.get_data(), request.headers.get("Stripe-Signature"))
    except (ValueError, StripeCheckoutError) as exc:
        logger.warning(
            "[billing] Stripe webhook rejected error_type=%s",
            type(exc).__name__,
        )
        return jsonify({
            "error": "Invalid Stripe webhook",
            "error_code": "INVALID_STRIPE_WEBHOOK",
        }), 400
    except Exception as exc:
        logger.warning(
            "[billing] Stripe webhook signature verification failed error_type=%s",
            type(exc).__name__,
        )
        return jsonify({
            "error": "Invalid Stripe webhook",
            "error_code": "INVALID_STRIPE_WEBHOOK",
        }), 400

    try:
        result = StripeCheckoutService.reconcile_event(event)
    except StripeCheckoutReconciliationError as exc:
        logger.error(
            "[billing] Stripe webhook reconciliation deferred error_type=%s",
            type(exc).__name__,
        )
        return jsonify({
            "error": "Stripe checkout reconciliation is pending",
            "error_code": "STRIPE_RECONCILIATION_PENDING",
        }), 500
    return jsonify(result), 200
