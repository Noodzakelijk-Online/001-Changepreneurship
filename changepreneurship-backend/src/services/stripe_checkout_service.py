"""Stripe-hosted Checkout for one-time Venture Credit replenishment."""
from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from src.models.assessment import User, db
from src.models.credits import (
    CHECKOUT_STATUS_CREATING,
    CHECKOUT_STATUS_CREDITED,
    CHECKOUT_STATUS_EXPIRED,
    CHECKOUT_STATUS_FAILED,
    CHECKOUT_STATUS_OPEN,
    CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
    CREDIT_VALUE_EUR,
    CreditCheckoutIntent,
)
from src.services import credit_service
from src.utils.operator_safety_stop import (
    STRIPE_CHECKOUT,
    OperatorSafetyStopActive,
    guidance_for,
    require_capability_enabled,
)

logger = logging.getLogger(__name__)


class StripeCheckoutError(RuntimeError):
    pass


class StripeCheckoutReconciliationError(StripeCheckoutError):
    """A signed event could not yet be durably reconciled."""


class StripeCheckoutService:
    MIN_CREDITS = 10
    MAX_CREDITS = 10_000
    CURRENCY = "eur"
    SESSION_LIFETIME = timedelta(hours=1)
    COMPLETION_EVENTS = frozenset({
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
    })
    ASYNC_FAILURE_EVENT = "checkout.session.async_payment_failed"
    EXPIRATION_EVENT = "checkout.session.expired"
    UNRESOLVED_STATUSES = frozenset({
        CHECKOUT_STATUS_CREATING,
        CHECKOUT_STATUS_OPEN,
    })
    DEFINITIVE_CREATION_ERRORS = frozenset({
        "AuthenticationError",
        "InvalidRequestError",
        "PermissionError",
    })

    @staticmethod
    def _stripe() -> Any:
        try:
            import stripe
        except ImportError as exc:  # pragma: no cover - deployment dependency
            raise StripeCheckoutError("Stripe support is not installed") from exc
        return stripe

    @classmethod
    def configured(cls) -> bool:
        return bool(
            os.getenv("STRIPE_SECRET_KEY")
            and os.getenv("STRIPE_WEBHOOK_SECRET")
            and os.getenv("PUBLIC_BASE_URL")
        )

    @classmethod
    def price_cents(cls, credits: int) -> int:
        return int(
            (
                Decimal(str(CREDIT_VALUE_EUR))
                * Decimal(credits)
                * 100
            ).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )

    @classmethod
    def create_session(
        cls,
        user_id: int,
        credits: int,
    ) -> dict:
        if not cls.configured():
            raise StripeCheckoutError("Credit replenishment is not configured")
        if (
            isinstance(credits, bool)
            or not isinstance(credits, int)
            or not cls.MIN_CREDITS <= credits <= cls.MAX_CREDITS
        ):
            raise ValueError(
                f"credits must be an integer between "
                f"{cls.MIN_CREDITS} and {cls.MAX_CREDITS}"
            )
        try:
            # Signed webhooks deliberately do not use this gate: already-paid
            # sessions must still reconcile while new Checkout creation is off.
            require_capability_enabled(STRIPE_CHECKOUT)
        except OperatorSafetyStopActive:
            raise StripeCheckoutError(guidance_for(STRIPE_CHECKOUT)) from None

        stripe = cls._stripe()
        stripe.api_key = os.environ["STRIPE_SECRET_KEY"]
        public_base = os.environ["PUBLIC_BASE_URL"].rstrip("/")
        cents = cls.price_cents(credits)
        expires_at = datetime.utcnow() + cls.SESSION_LIFETIME
        try:
            locked_user = (
                User.query
                .filter_by(id=user_id)
                .populate_existing()
                .with_for_update()
                .first()
            )
            if (
                locked_user is None
                or locked_user.password_hash == "DELETED"
            ):
                raise StripeCheckoutError(
                    "Checkout owner is no longer active"
                )
            intent = CreditCheckoutIntent(
                checkout_key=uuid.uuid4().hex,
                user_id=user_id,
                credits=credits,
                amount_cents=cents,
                currency=cls.CURRENCY,
                expires_at=expires_at,
            )
            db.session.add(intent)
            # This commit is the outbox boundary: Stripe is never contacted
            # unless its active owner and payable obligation are durable.
            db.session.commit()
        except StripeCheckoutError:
            db.session.rollback()
            raise
        except Exception as exc:
            db.session.rollback()
            raise StripeCheckoutError(
                "Could not reserve a durable checkout"
            ) from exc

        metadata = {
            "checkout_intent_id": intent.checkout_key,
            "user_id": str(user_id),
            "credits": str(credits),
            "kind": "venture_credit_replenishment",
        }
        try:
            # The authenticated User can already be present in SQLAlchemy's
            # identity map. Refresh it under the owner lock immediately before
            # disclosing the email to Stripe, and retain that lock through the
            # provider call so account deletion cannot win in between.
            locked_user = (
                User.query
                .filter_by(id=user_id)
                .populate_existing()
                .with_for_update()
                .first()
            )
            locked_intent = (
                CreditCheckoutIntent.query
                .filter_by(checkout_key=intent.checkout_key)
                .populate_existing()
                .with_for_update()
                .one()
            )
            if (
                locked_user is None
                or locked_user.password_hash == "DELETED"
            ):
                if locked_intent.status == CHECKOUT_STATUS_CREATING:
                    locked_intent.status = CHECKOUT_STATUS_FAILED
                    locked_intent.resolved_at = datetime.utcnow()
                db.session.commit()
                raise StripeCheckoutError(
                    "Checkout owner is no longer active"
                )
            customer_email = locked_user.email
        except StripeCheckoutError:
            db.session.rollback()
            raise
        except Exception as exc:
            db.session.rollback()
            raise StripeCheckoutError(
                "Could not validate the checkout owner"
            ) from exc

        try:
            session = stripe.checkout.Session.create(
                mode="payment",
                client_reference_id=str(user_id),
                customer_email=customer_email or None,
                success_url=(
                    f"{public_base}/billing?checkout=success"
                    "&session_id={CHECKOUT_SESSION_ID}"
                ),
                cancel_url=f"{public_base}/billing?checkout=cancelled",
                expires_at=int(
                    expires_at.replace(tzinfo=timezone.utc).timestamp()
                ),
                metadata=metadata,
                line_items=[{
                    "quantity": 1,
                    "price_data": {
                        "currency": cls.CURRENCY,
                        "unit_amount": cents,
                        "product_data": {
                            "name": (
                                f"{credits} Changepreneurship credits"
                            ),
                        },
                    },
                }],
                idempotency_key=(
                    f"venture-credit-checkout:{intent.checkout_key}"
                ),
            )
            session_id = session.get("id")
            session_url = session.get("url")
            if not isinstance(session_id, str) or not session_id:
                raise StripeCheckoutError(
                    "Stripe did not return a Checkout Session ID"
                )
            if not isinstance(session_url, str) or not session_url:
                raise StripeCheckoutError(
                    "Stripe did not return a Checkout URL"
                )
        except Exception as exc:
            db.session.rollback()
            # A transport failure can happen after Stripe accepted the request.
            # Keep CREATING as a blocking, retry-safe obligation; the stable
            # Stripe idempotency key and signed webhook can still reconcile it.
            if type(exc).__name__ in cls.DEFINITIVE_CREATION_ERRORS:
                cls._record_definitive_creation_failure(
                    intent.checkout_key
                )
            raise StripeCheckoutError(
                "Checkout creation outcome is not yet known"
            ) from exc

        try:
            locked_user = (
                User.query
                .filter_by(id=user_id)
                .populate_existing()
                .with_for_update()
                .first()
            )
            locked_intent = (
                CreditCheckoutIntent.query
                .filter_by(checkout_key=intent.checkout_key)
                .populate_existing()
                .with_for_update()
                .one()
            )
            locked_intent.provider_session_id = session_id
            if (
                locked_user is None
                or locked_user.password_hash == "DELETED"
            ):
                if locked_intent.status not in (
                    CHECKOUT_STATUS_CREDITED,
                    CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
                ):
                    locked_intent.status = (
                        CHECKOUT_STATUS_RECONCILIATION_REQUIRED
                    )
                    locked_intent.resolved_at = datetime.utcnow()
                db.session.commit()
                logger.error(
                    "[stripe_checkout] hosted Session returned after account "
                    "erasure intent_id=%s",
                    locked_intent.id,
                )
                raise StripeCheckoutError(
                    "Checkout owner is no longer active"
                )
            if locked_intent.status == CHECKOUT_STATUS_CREATING:
                locked_intent.status = CHECKOUT_STATUS_OPEN
            db.session.commit()
        except Exception as exc:
            # The prior intent commit survives. Metadata on the hosted Session
            # lets a later signed event bind the provider ID and finish safely.
            db.session.rollback()
            raise StripeCheckoutError(
                "Checkout was created but is awaiting reconciliation"
            ) from exc

        return {
            "id": session_id,
            "url": session_url,
            "credits": credits,
            "amount_eur": cents / 100,
        }

    @classmethod
    def construct_event(
        cls,
        payload: bytes,
        signature: str | None,
    ) -> Any:
        if not os.getenv("STRIPE_WEBHOOK_SECRET"):
            raise StripeCheckoutError(
                "Stripe webhook verification is not configured"
            )
        if not signature:
            raise ValueError("Missing Stripe signature")
        return cls._stripe().Webhook.construct_event(
            payload,
            signature,
            os.environ["STRIPE_WEBHOOK_SECRET"],
        )

    @staticmethod
    def _record_definitive_creation_failure(checkout_key: str) -> None:
        try:
            preliminary = CreditCheckoutIntent.query.filter_by(
                checkout_key=checkout_key
            ).one()
            User.query.filter_by(
                id=preliminary.user_id
            ).populate_existing().with_for_update().first()
            intent = (
                CreditCheckoutIntent.query
                .filter_by(checkout_key=checkout_key)
                .populate_existing()
                .with_for_update()
                .one()
            )
            if intent.status == CHECKOUT_STATUS_CREATING:
                intent.status = CHECKOUT_STATUS_FAILED
                intent.resolved_at = datetime.utcnow()
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logger.error(
                "[stripe_checkout] definitive provider failure could not be "
                "recorded error_type=%s",
                type(exc).__name__,
            )

    @classmethod
    def reconcile_event(cls, event: Any) -> dict[str, Any]:
        """Reconcile one verified Stripe event without trusting client state."""
        event_type = event.get("type")
        if (
            event_type not in cls.COMPLETION_EVENTS
            and event_type != cls.ASYNC_FAILURE_EVENT
            and event_type != cls.EXPIRATION_EVENT
        ):
            return {"received": True, "ignored": True}

        session = event.get("data", {}).get("object", {})
        metadata = session.get("metadata") or {}
        if metadata.get("kind") != "venture_credit_replenishment":
            return {"received": True, "ignored": True}

        checkout_key = metadata.get("checkout_intent_id")
        if not isinstance(checkout_key, str) or not checkout_key:
            raise StripeCheckoutReconciliationError(
                "Checkout intent reference is missing"
            )

        try:
            preliminary = CreditCheckoutIntent.query.filter_by(
                checkout_key=checkout_key
            ).first()
            if preliminary is None:
                raise StripeCheckoutReconciliationError(
                    "Checkout intent is not available"
                )

            # Privacy deletion takes the same owner lock before inspecting
            # blocking intents, so completed-before-delete cannot be erased
            # while its webhook is delayed.
            user = (
                User.query
                .filter_by(id=preliminary.user_id)
                .populate_existing()
                .with_for_update()
                .first()
            )
            intent = (
                CreditCheckoutIntent.query
                .filter_by(checkout_key=checkout_key)
                .populate_existing()
                .with_for_update()
                .one()
            )
            cls._validate_identity(intent, session, metadata)

            if event_type == cls.EXPIRATION_EVENT:
                return cls._record_expiration(intent)

            # Terminal payment evidence is monotonic. An older/retried unpaid
            # completion must not resurrect a credited or erased-owner
            # reconciliation row back to OPEN.
            if intent.status == CHECKOUT_STATUS_CREDITED:
                db.session.commit()
                return {"received": True, "credited": False}
            if intent.status == CHECKOUT_STATUS_RECONCILIATION_REQUIRED:
                db.session.commit()
                return {
                    "received": True,
                    "credited": False,
                    "reconciliation_required": True,
                }

            if event_type == cls.ASYNC_FAILURE_EVENT:
                changed = intent.status in cls.UNRESOLVED_STATUSES
                if changed:
                    intent.status = CHECKOUT_STATUS_FAILED
                    intent.resolved_at = datetime.utcnow()
                db.session.commit()
                return {
                    "received": True,
                    "failed": changed,
                }

            if session.get("payment_status") != "paid":
                # Some payment methods complete Checkout before their payment
                # settles. A later async-payment-succeeded event will credit it.
                if intent.status in (
                    CHECKOUT_STATUS_CREATING,
                    CHECKOUT_STATUS_OPEN,
                ):
                    intent.status = CHECKOUT_STATUS_OPEN
                db.session.commit()
                return {
                    "received": True,
                    "credited": False,
                    "pending": intent.status == CHECKOUT_STATUS_OPEN,
                }

            cls._validate_paid_amount(intent, session)

            if user is None or user.password_hash == "DELETED":
                intent.status = CHECKOUT_STATUS_RECONCILIATION_REQUIRED
                intent.resolved_at = datetime.utcnow()
                db.session.commit()
                logger.error(
                    "[stripe_checkout] paid checkout requires "
                    "reconciliation intent_id=%s",
                    intent.id,
                )
                return {
                    "received": True,
                    "credited": False,
                    "reconciliation_required": True,
                }

            _entry, created = credit_service.grant_paid_credits(
                user_id=intent.user_id,
                credits=intent.credits,
                amount_eur=intent.amount_cents / 100,
                provider="stripe",
                provider_reference=intent.provider_session_id,
                commit=False,
            )
            intent.status = CHECKOUT_STATUS_CREDITED
            intent.resolved_at = datetime.utcnow()
            db.session.commit()
            return {"received": True, "credited": created}
        except StripeCheckoutReconciliationError:
            db.session.rollback()
            raise
        except Exception as exc:
            db.session.rollback()
            raise StripeCheckoutReconciliationError(
                "Checkout reconciliation is not yet durable"
            ) from exc

    @classmethod
    def _validate_identity(
        cls,
        intent: CreditCheckoutIntent,
        session: Any,
        metadata: Any,
    ) -> None:
        session_id = session.get("id")
        if not isinstance(session_id, str) or not session_id:
            raise StripeCheckoutReconciliationError(
                "Checkout Session ID is missing"
            )
        if (
            intent.provider_session_id
            and intent.provider_session_id != session_id
        ):
            raise StripeCheckoutReconciliationError(
                "Checkout Session ID does not match"
            )
        try:
            metadata_user_id = int(metadata["user_id"])
            metadata_credits = int(metadata["credits"])
        except (KeyError, TypeError, ValueError) as exc:
            raise StripeCheckoutReconciliationError(
                "Checkout metadata is invalid"
            ) from exc
        if (
            metadata_user_id != intent.user_id
            or metadata_credits != intent.credits
            or session.get("client_reference_id") not in (
                None,
                str(intent.user_id),
            )
        ):
            raise StripeCheckoutReconciliationError(
                "Checkout metadata does not match"
            )
        intent.provider_session_id = session_id

    @classmethod
    def _validate_paid_amount(
        cls,
        intent: CreditCheckoutIntent,
        session: Any,
    ) -> None:
        try:
            amount_total = int(session.get("amount_total"))
        except (TypeError, ValueError) as exc:
            raise StripeCheckoutReconciliationError(
                "Checkout amount is invalid"
            ) from exc
        if (
            session.get("mode") != "payment"
            or str(session.get("currency") or "").lower() != intent.currency
            or amount_total != intent.amount_cents
        ):
            raise StripeCheckoutReconciliationError(
                "Checkout amount does not match"
            )

    @staticmethod
    def _record_expiration(
        intent: CreditCheckoutIntent,
    ) -> dict[str, Any]:
        if intent.status not in StripeCheckoutService.UNRESOLVED_STATUSES:
            db.session.commit()
            return {"received": True, "expired": False}
        intent.status = CHECKOUT_STATUS_EXPIRED
        intent.resolved_at = datetime.utcnow()
        db.session.commit()
        return {"received": True, "expired": True}
