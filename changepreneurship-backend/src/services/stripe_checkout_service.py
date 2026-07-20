"""Optional Stripe-hosted Checkout for one-time Venture Credit replenishment."""
from __future__ import annotations

import os
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from src.models.credits import CREDIT_VALUE_EUR


class StripeCheckoutError(RuntimeError):
    pass


class StripeCheckoutService:
    MIN_CREDITS = 10
    MAX_CREDITS = 10_000
    CURRENCY = "eur"

    @staticmethod
    def _stripe() -> Any:
        try:
            import stripe
        except ImportError as exc:  # pragma: no cover - deployment dependency
            raise StripeCheckoutError("Stripe support is not installed") from exc
        return stripe

    @classmethod
    def configured(cls) -> bool:
        return bool(os.getenv("STRIPE_SECRET_KEY") and os.getenv("STRIPE_WEBHOOK_SECRET") and os.getenv("PUBLIC_BASE_URL"))

    @classmethod
    def price_cents(cls, credits: int) -> int:
        return int((Decimal(str(CREDIT_VALUE_EUR)) * Decimal(credits) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))

    @classmethod
    def create_session(cls, user_id: int, email: str | None, credits: int) -> dict:
        if not cls.configured():
            raise StripeCheckoutError("Credit replenishment is not configured")
        if isinstance(credits, bool) or not isinstance(credits, int) or not cls.MIN_CREDITS <= credits <= cls.MAX_CREDITS:
            raise ValueError(f"credits must be an integer between {cls.MIN_CREDITS} and {cls.MAX_CREDITS}")
        stripe = cls._stripe()
        stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
        public_base = os.environ["PUBLIC_BASE_URL"].rstrip("/")
        cents = cls.price_cents(credits)
        session = stripe.checkout.Session.create(
            mode="payment",
            client_reference_id=str(user_id),
            customer_email=email or None,
            success_url=f"{public_base}/billing?checkout=success&session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{public_base}/billing?checkout=cancelled",
            metadata={"user_id": str(user_id), "credits": str(credits), "kind": "venture_credit_replenishment"},
            line_items=[{
                "quantity": 1,
                "price_data": {
                    "currency": cls.CURRENCY,
                    "unit_amount": cents,
                    "product_data": {"name": f"{credits} Changepreneurship credits"},
                },
            }],
        )
        return {"id": session["id"], "url": session["url"], "credits": credits, "amount_eur": cents / 100}

    @classmethod
    def construct_event(cls, payload: bytes, signature: str | None) -> Any:
        if not os.getenv("STRIPE_WEBHOOK_SECRET"):
            raise StripeCheckoutError("Stripe webhook verification is not configured")
        if not signature:
            raise ValueError("Missing Stripe signature")
        return cls._stripe().Webhook.construct_event(payload, signature, os.environ["STRIPE_WEBHOOK_SECRET"])
