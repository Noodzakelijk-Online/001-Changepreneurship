"""Stripe-hosted Checkout for one-time Venture Credit replenishment."""
from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy.exc import IntegrityError

from src.models.assessment import User, db
from src.models.credits import (
    CHECKOUT_BLOCKING_STATUSES,
    CHECKOUT_STATUS_CREATING,
    CHECKOUT_STATUS_CREDITED,
    CHECKOUT_STATUS_EXPIRED,
    CHECKOUT_STATUS_FAILED,
    CHECKOUT_STATUS_OPEN,
    CHECKOUT_STATUS_PARTIALLY_REVERSED,
    CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
    CHECKOUT_STATUS_REVERSED,
    CREDIT_VALUE_EUR,
    REVERSAL_CENT_EXACT,
    CreditCheckoutIntent,
    CreditLedgerEntry,
    CreditPurchaseAdjustment,
    StripeWebhookEvent,
)
from src.services import credit_service
from src.utils.exact_amount import public_amount
from src.services.owner_audit_service import record_owner_event
from src.utils.operator_safety_stop import (
    STRIPE_CHECKOUT,
    OperatorSafetyStopActive,
    guidance_for,
    require_capability_enabled,
)
from src.utils.production_config import (
    is_placeholder_configuration_value,
    is_valid_public_https_origin,
    is_valid_stripe_webhook_secret,
    stripe_secret_key_mode,
)

logger = logging.getLogger(__name__)


class StripeCheckoutError(RuntimeError):
    pass


class StripeCheckoutConflictError(StripeCheckoutError):
    """The owner already has a payable or provider-ambiguous checkout."""


class StripeCheckoutReconciliationError(StripeCheckoutError):
    """A signed event could not yet be durably reconciled."""


class StripeCheckoutService:
    # Keep the stripe-python 14.4 payment contract across SDK upgrades. A new
    # provider API version needs its own reviewed migration, not a dependency bump.
    API_VERSION = "2026-02-25.clover"
    MIN_CREDITS = 100
    MAX_CREDITS = 10_000
    CURRENCY = "eur"
    SESSION_LIFETIME = timedelta(hours=1)
    COMPLETION_EVENTS = frozenset({
        "checkout.session.completed",
        "checkout.session.async_payment_succeeded",
    })
    ASYNC_FAILURE_EVENT = "checkout.session.async_payment_failed"
    EXPIRATION_EVENT = "checkout.session.expired"
    REFUND_EVENTS = frozenset({
        "refund.created",
        "refund.updated",
        "refund.failed",
    })
    DISPUTE_WORKFLOW_EVENTS = frozenset({
        "charge.dispute.created",
        "charge.dispute.updated",
        "charge.dispute.closed",
    })
    DISPUTE_FINANCIAL_EVENTS = frozenset({
        "charge.dispute.funds_withdrawn",
        "charge.dispute.funds_reinstated",
    })
    CHARGE_REFUNDED_EVENT = "charge.refunded"
    REFUND_HOLD_STATUSES = frozenset({
        "pending",
        "requires_action",
        "succeeded",
    })
    REFUND_RELEASE_STATUSES = frozenset({"failed", "canceled"})
    IDENTITY_REQUIRED_STATUSES = frozenset({
        CHECKOUT_STATUS_CREDITED,
        CHECKOUT_STATUS_PARTIALLY_REVERSED,
        CHECKOUT_STATUS_RECONCILIATION_REQUIRED,
        CHECKOUT_STATUS_REVERSED,
    })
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

    @staticmethod
    def _plain_stripe_object(value: Any) -> Any:
        # SDK 16 resources are no longer mappings. Its public to_dict() recurses
        # into expanded resources so the existing strict domain checks still run.
        to_dict = getattr(value, "to_dict", None)
        return to_dict() if callable(to_dict) else value

    @classmethod
    def configured(cls) -> bool:
        stripe_key = os.getenv("STRIPE_SECRET_KEY")
        public_base_url = os.getenv("PUBLIC_BASE_URL")
        return (
            stripe_secret_key_mode(stripe_key) is not None
            and not is_placeholder_configuration_value(stripe_key)
            and is_valid_stripe_webhook_secret(
                os.getenv("STRIPE_WEBHOOK_SECRET")
            )
            and is_valid_public_https_origin(public_base_url)
        )

    @classmethod
    def _legacy_identity_query(cls, *, missing_only: bool):
        query = CreditCheckoutIntent.query.filter(
            CreditCheckoutIntent.status.in_(cls.IDENTITY_REQUIRED_STATUSES),
        )
        if missing_only:
            # Either provider identity is sufficient for metadata-free Refund
            # and Dispute routing.  Legacy rows have neither because only the
            # Checkout Session ID was persisted before this migration.
            query = query.filter(
                CreditCheckoutIntent.provider_payment_intent_id.is_(None),
                CreditCheckoutIntent.provider_charge_id.is_(None),
            )
        return query

    @classmethod
    def legacy_identity_readiness(cls) -> dict[str, int | bool]:
        """Return an aggregate, provider-free release gate for legacy rows."""
        required = cls._legacy_identity_query(missing_only=False).count()
        missing = cls._legacy_identity_query(missing_only=True).count()
        return {
            "identity_required_purchases": required,
            "missing_provider_identity": missing,
            "ready": missing == 0,
        }

    @classmethod
    def _validate_legacy_backfill_session(
        cls,
        intent: CreditCheckoutIntent,
        session: Any,
        *,
        configured_livemode: bool,
    ) -> None:
        if not hasattr(session, "get"):
            raise StripeCheckoutError("Stripe Checkout Session is invalid")
        if session.get("id") != intent.provider_session_id:
            raise StripeCheckoutError("Stripe Checkout Session ID does not match")
        if session.get("payment_status") != "paid":
            raise StripeCheckoutError("Stripe Checkout Session is not paid")

        livemode = session.get("livemode")
        if type(livemode) is not bool or livemode is not configured_livemode:
            raise StripeCheckoutError("Stripe Checkout Session mode does not match")

        metadata = session.get("metadata") or {}
        if not hasattr(metadata, "get"):
            raise StripeCheckoutError("Stripe Checkout metadata is invalid")
        try:
            metadata_credits = int(metadata["credits"])
        except (KeyError, TypeError, ValueError) as exc:
            raise StripeCheckoutError(
                "Stripe Checkout metadata is invalid"
            ) from exc
        if (
            metadata.get("kind") != "venture_credit_replenishment"
            or metadata.get("checkout_intent_id") != intent.checkout_key
            or metadata_credits != intent.credits
        ):
            raise StripeCheckoutError("Stripe Checkout metadata does not match")

        # Pre-migration Checkout Sessions used the internal numeric owner ID;
        # new Sessions use the opaque checkout key.  Treat the legacy value as
        # corroboration only and never persist or emit it.  Detached rows no
        # longer retain the owner ID, so only its bounded numeric shape can be
        # verified after erasure.
        client_reference = session.get("client_reference_id")
        if client_reference is not None:
            valid_reference = client_reference == intent.checkout_key
            if intent.user_id is not None:
                valid_reference = valid_reference or (
                    client_reference == str(intent.user_id)
                )
            else:
                valid_reference = valid_reference or (
                    isinstance(client_reference, str)
                    and 0 < len(client_reference) <= 20
                    and client_reference.isdecimal()
                )
            if not valid_reference:
                raise StripeCheckoutError(
                    "Stripe Checkout client reference does not match"
                )

        cls._validate_paid_amount(intent, session)
        payment_intent = session.get("payment_intent")
        payment_intent_id = cls._stripe_id(payment_intent)
        if payment_intent_id is None or not hasattr(payment_intent, "get"):
            raise StripeCheckoutError(
                "Stripe PaymentIntent expansion is unavailable"
            )
        amount_received = payment_intent.get("amount_received")
        if (
            isinstance(amount_received, bool)
            or not isinstance(amount_received, int)
            or amount_received != intent.amount_cents
            or str(payment_intent.get("currency") or "").lower()
            != intent.currency
            or payment_intent.get("status") != "succeeded"
        ):
            raise StripeCheckoutError("Stripe PaymentIntent does not match")

        charge = payment_intent.get("latest_charge")
        charge_id = cls._stripe_id(charge)
        if charge_id is None or not hasattr(charge, "get"):
            raise StripeCheckoutError("Stripe Charge expansion is unavailable")
        if (
            charge.get("payment_intent") not in (
                payment_intent_id,
                payment_intent,
            )
            or isinstance(charge.get("amount"), bool)
            or charge.get("amount") != intent.amount_cents
            or str(charge.get("currency") or "").lower() != intent.currency
            or charge.get("paid") is not True
        ):
            raise StripeCheckoutError("Stripe Charge does not match")

    @classmethod
    def backfill_legacy_purchase_identities(cls) -> dict[str, int]:
        """Safely and resumably bind provider identities for legacy purchases.

        Each verified row commits independently so a later provider failure can
        be retried without repeating already-durable work.  Only aggregate
        counts are returned; provider and owner identifiers are never emitted.
        """
        missing_ids = [
            row_id
            for (row_id,) in (
                cls._legacy_identity_query(missing_only=True)
                .with_entities(CreditCheckoutIntent.id)
                .order_by(CreditCheckoutIntent.id)
                .all()
            )
        ]
        db.session.rollback()
        if not missing_ids:
            return {"attempted": 0, "backfilled": 0, "failed": 0}

        stripe_key = os.getenv("STRIPE_SECRET_KEY")
        configured_livemode = stripe_secret_key_mode(stripe_key)
        if configured_livemode is None:
            raise StripeCheckoutError("Stripe server key mode is invalid")
        stripe_client = cls._stripe().StripeClient(
            stripe_key, stripe_version=cls.API_VERSION,
        )

        backfilled = 0
        failed = 0
        for intent_id in missing_ids:
            try:
                preliminary = db.session.get(CreditCheckoutIntent, intent_id)
                if preliminary is None:
                    db.session.rollback()
                    continue
                if not preliminary.provider_session_id:
                    db.session.rollback()
                    failed += 1
                    logger.error(
                        "[stripe_checkout] legacy identity backfill failed "
                        "intent_id=%s error_type=MissingCheckoutSessionIdentity",
                        intent_id,
                    )
                    continue
                session = stripe_client.v1.checkout.sessions.retrieve(
                    preliminary.provider_session_id,
                    {"expand": ["payment_intent.latest_charge"]},
                )
                session = cls._plain_stripe_object(session)
                cls._validate_legacy_backfill_session(
                    preliminary,
                    session,
                    configured_livemode=configured_livemode,
                )
                db.session.rollback()

                intent = (
                    CreditCheckoutIntent.query
                    .filter_by(id=intent_id)
                    .populate_existing()
                    .with_for_update()
                    .one()
                )
                if (
                    intent.provider_payment_intent_id
                    or intent.provider_charge_id
                ):
                    db.session.rollback()
                    continue
                cls._validate_legacy_backfill_session(
                    intent,
                    session,
                    configured_livemode=configured_livemode,
                )
                cls._validate_intent_livemode(intent, configured_livemode)
                cls._bind_payment_identity(intent, session, required=True)
                if (
                    intent.provider_payment_intent_id is None
                    or intent.provider_charge_id is None
                ):
                    raise StripeCheckoutError(
                        "Stripe purchase identities are incomplete"
                    )
                db.session.commit()
                backfilled += 1
            except Exception as exc:
                db.session.rollback()
                failed += 1
                logger.error(
                    "[stripe_checkout] legacy identity backfill failed "
                    "intent_id=%s error_type=%s",
                    intent_id,
                    type(exc).__name__,
                )
        return {
            "attempted": len(missing_ids),
            "backfilled": backfilled,
            "failed": failed,
        }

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
        public_base = os.getenv("PUBLIC_BASE_URL")
        if not is_valid_public_https_origin(public_base):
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
        stripe_key = os.environ["STRIPE_SECRET_KEY"]
        key_livemode = stripe_secret_key_mode(stripe_key)
        if key_livemode is None:
            raise StripeCheckoutError("Stripe server key mode is invalid")
        stripe_client = stripe.StripeClient(
            stripe_key, stripe_version=cls.API_VERSION,
        )
        cents = cls.price_cents(credits)
        retrying_ambiguous_intent = False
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
            reservation_time = datetime.utcnow()
            stale_intents = (
                CreditCheckoutIntent.query
                .filter(
                    CreditCheckoutIntent.user_id == user_id,
                    CreditCheckoutIntent.status.in_(
                        cls.UNRESOLVED_STATUSES
                    ),
                    CreditCheckoutIntent.reconciliation_required.is_(False),
                    CreditCheckoutIntent.expires_at <= reservation_time,
                )
                .order_by(CreditCheckoutIntent.id)
                .with_for_update()
                .all()
            )
            for stale_intent in stale_intents:
                # The exact timestamp was sent to Stripe. A delayed signed
                # event can still bind and credit this retained row safely.
                stale_intent.status = CHECKOUT_STATUS_EXPIRED
                stale_intent.resolved_at = reservation_time

            active_intents = (
                CreditCheckoutIntent.query
                .filter(
                    CreditCheckoutIntent.user_id == user_id,
                    CreditCheckoutIntent.status.in_(
                        CHECKOUT_BLOCKING_STATUSES
                    ),
                )
                .order_by(CreditCheckoutIntent.id)
                .with_for_update()
                .all()
            )
            if active_intents:
                active_intent = active_intents[0]
                compatible_retry = (
                    len(active_intents) == 1
                    and active_intent.status == CHECKOUT_STATUS_CREATING
                    and active_intent.reconciliation_required is False
                    and active_intent.provider_session_id is None
                    and active_intent.provider_payment_intent_id is None
                    and active_intent.provider_charge_id is None
                    and active_intent.credits == credits
                    and active_intent.amount_cents == cents
                    and active_intent.currency == cls.CURRENCY
                    and active_intent.provider_livemode is key_livemode
                    and active_intent.expires_at > reservation_time
                )
                if not compatible_retry:
                    raise StripeCheckoutConflictError(
                        "A credit checkout is already in progress"
                    )
                # Reissue only the same durable obligation. Stripe's stable
                # idempotency key either recovers the accepted Session or
                # creates it once if the earlier request never arrived.
                intent = active_intent
                expires_at = active_intent.expires_at
                retrying_ambiguous_intent = True
            else:
                expires_at = reservation_time + cls.SESSION_LIFETIME
                intent = CreditCheckoutIntent(
                    checkout_key=uuid.uuid4().hex,
                    user_id=user_id,
                    credits=credits,
                    amount_cents=cents,
                    currency=cls.CURRENCY,
                    provider_livemode=key_livemode,
                    expires_at=expires_at,
                    reversal_calculation_version=REVERSAL_CENT_EXACT,
                )
                db.session.add(intent)
            checkout_key = intent.checkout_key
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
            "checkout_intent_id": checkout_key,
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
                .filter_by(checkout_key=checkout_key)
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
            provider_contact_time = datetime.utcnow()
            if (
                locked_intent.user_id != user_id
                or locked_intent.status != CHECKOUT_STATUS_CREATING
                or locked_intent.reconciliation_required is not False
                or locked_intent.resolved_at is not None
                or locked_intent.provider_session_id is not None
                or locked_intent.provider_payment_intent_id is not None
                or locked_intent.provider_charge_id is not None
                or locked_intent.credits != credits
                or locked_intent.amount_cents != cents
                or locked_intent.currency != cls.CURRENCY
                or locked_intent.provider_livemode is not key_livemode
                or locked_intent.expires_at != expires_at
                or locked_intent.expires_at <= provider_contact_time
            ):
                raise StripeCheckoutConflictError(
                    "A credit checkout is already in progress"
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
            session = stripe_client.v1.checkout.sessions.create(
                {
                    "mode": "payment",
                    "client_reference_id": checkout_key,
                    "customer_email": customer_email or None,
                    "success_url": (
                        f"{public_base}/billing?checkout=success"
                        "&session_id={CHECKOUT_SESSION_ID}"
                    ),
                    "cancel_url": f"{public_base}/billing?checkout=cancelled",
                    "expires_at": int(
                        expires_at.replace(tzinfo=timezone.utc).timestamp()
                    ),
                    "metadata": metadata,
                    "payment_intent_data": {
                        "metadata": metadata,
                    },
                    "line_items": [{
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
                },
                {
                    "idempotency_key": (
                        f"venture-credit-checkout:{checkout_key}"
                    ),
                },
            )
            session = cls._plain_stripe_object(session)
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
            returned_livemode = session.get("livemode")
            if (
                returned_livemode is not None
                and (
                    type(returned_livemode) is not bool
                    or returned_livemode is not key_livemode
                )
            ):
                raise StripeCheckoutError(
                    "Stripe Checkout Session mode does not match"
                )
            payment_intent_id = cls._stripe_id(
                session.get("payment_intent")
            )
        except Exception as exc:
            db.session.rollback()
            # A transport failure can happen after Stripe accepted the request.
            # Keep CREATING as a blocking, retry-safe obligation; the stable
            # Stripe idempotency key and signed webhook can still reconcile it.
            if (
                not retrying_ambiguous_intent
                and type(exc).__name__ in cls.DEFINITIVE_CREATION_ERRORS
            ):
                cls._record_definitive_creation_failure(
                    checkout_key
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
                .filter_by(checkout_key=checkout_key)
                .populate_existing()
                .with_for_update()
                .one()
            )
            locked_intent.provider_session_id = session_id
            if payment_intent_id:
                locked_intent.provider_payment_intent_id = payment_intent_id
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
        webhook_secret = os.getenv("STRIPE_WEBHOOK_SECRET")
        if not is_valid_stripe_webhook_secret(webhook_secret):
            raise StripeCheckoutError(
                "Stripe webhook verification is not configured"
            )
        if not signature:
            raise ValueError("Missing Stripe signature")
        event = cls._stripe().Webhook.construct_event(
            payload,
            signature,
            webhook_secret,
        )
        event = cls._plain_stripe_object(event)
        cls._validated_event_envelope(event)
        return event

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
        """Atomically reconcile one verified Stripe Event delivery."""
        event_id, event_type, livemode, event_created = (
            cls._validated_event_envelope(event)
        )
        try:
            inbox, claimed = cls._claim_event(
                event_id,
                event_type,
                livemode,
                event_created,
            )
            if not claimed:
                if not isinstance(inbox.result, dict):
                    raise StripeCheckoutReconciliationError(
                        "Stripe event result is not available"
                    )
                return {"received": True, "duplicate": True}

            supported = (
                event_type in cls.COMPLETION_EVENTS
                or event_type == cls.ASYNC_FAILURE_EVENT
                or event_type == cls.EXPIRATION_EVENT
                or event_type in cls.REFUND_EVENTS
                or event_type in cls.DISPUTE_WORKFLOW_EVENTS
                or event_type in cls.DISPUTE_FINANCIAL_EVENTS
                or event_type == cls.CHARGE_REFUNDED_EVENT
            )
            if not supported:
                result = {"received": True, "ignored": True}
            else:
                stripe_object = event.get("data", {}).get("object", {})
                if not hasattr(stripe_object, "get"):
                    raise StripeCheckoutReconciliationError(
                        "Stripe event object is invalid"
                    )
                if (
                    event_type in cls.COMPLETION_EVENTS
                    or event_type == cls.ASYNC_FAILURE_EVENT
                    or event_type == cls.EXPIRATION_EVENT
                ):
                    result = cls._reconcile_checkout_event(
                        event_type,
                        stripe_object,
                        livemode,
                        event_id,
                    )
                elif event_type == cls.CHARGE_REFUNDED_EVENT:
                    result = cls._reconcile_charge_refunded_signal(
                        stripe_object,
                        livemode=livemode,
                        event_id=event_id,
                        event_created=event_created,
                    )
                else:
                    result = cls._reconcile_purchase_adjustment(
                        event_type,
                        stripe_object,
                        livemode=livemode,
                        event_id=event_id,
                        event_created=event_created,
                    )
            inbox.result = result
            inbox.processed_at = datetime.utcnow()
            db.session.commit()
            return result
        except StripeCheckoutReconciliationError:
            db.session.rollback()
            raise
        except Exception as exc:
            db.session.rollback()
            raise StripeCheckoutReconciliationError(
                "Checkout reconciliation is not yet durable"
            ) from exc

    @staticmethod
    def _stripe_id(value: Any) -> str | None:
        if isinstance(value, str) and value:
            return value
        if hasattr(value, "get"):
            candidate = value.get("id")
            if isinstance(candidate, str) and candidate:
                return candidate
        return None

    @classmethod
    def _validated_event_envelope(
        cls,
        event: Any,
    ) -> tuple[str, str, bool, int]:
        if not hasattr(event, "get"):
            raise StripeCheckoutReconciliationError(
                "Stripe event envelope is invalid"
            )
        event_id = event.get("id")
        event_type = event.get("type")
        livemode = event.get("livemode")
        event_created = event.get("created")
        if not isinstance(event_id, str) or not event_id:
            raise StripeCheckoutReconciliationError(
                "Stripe Event ID is missing"
            )
        if not isinstance(event_type, str) or not event_type:
            raise StripeCheckoutReconciliationError(
                "Stripe event type is missing"
            )
        if type(livemode) is not bool:
            raise StripeCheckoutReconciliationError(
                "Stripe event livemode must be a Boolean"
            )
        configured_livemode = stripe_secret_key_mode(
            os.getenv("STRIPE_SECRET_KEY")
        )
        if configured_livemode is None:
            raise StripeCheckoutReconciliationError(
                "Stripe server key mode is invalid"
            )
        if livemode is not configured_livemode:
            raise StripeCheckoutReconciliationError(
                "Stripe event mode does not match the configured key"
            )
        if (
            isinstance(event_created, bool)
            or not isinstance(event_created, int)
            or event_created <= 0
        ):
            raise StripeCheckoutReconciliationError(
                "Stripe event creation time is invalid"
            )
        return event_id, event_type, livemode, event_created

    @classmethod
    def _claim_event(
        cls,
        event_id: str,
        event_type: str,
        livemode: bool,
        event_created: int,
    ) -> tuple[StripeWebhookEvent, bool]:
        existing = db.session.get(StripeWebhookEvent, event_id)
        if existing is not None:
            if (
                existing.event_type != event_type
                or existing.livemode is not livemode
            ):
                raise StripeCheckoutReconciliationError(
                    "Stripe Event identity does not match"
                )
            return existing, False
        inbox = StripeWebhookEvent(
            event_id=event_id,
            event_type=event_type,
            livemode=livemode,
            event_created=event_created,
        )
        db.session.add(inbox)
        try:
            db.session.flush()
        except IntegrityError:
            db.session.rollback()
            existing = db.session.get(StripeWebhookEvent, event_id)
            if existing is None:
                raise StripeCheckoutReconciliationError(
                    "Stripe event claim is not yet available"
                )
            return existing, False
        return inbox, True

    @classmethod
    def _reconcile_checkout_event(
        cls,
        event_type: str,
        session: Any,
        livemode: bool,
        event_id: str,
    ) -> dict[str, Any]:
        metadata = session.get("metadata") or {}
        if metadata.get("kind") != "venture_credit_replenishment":
            return {"received": True, "ignored": True}
        checkout_key = metadata.get("checkout_intent_id")
        if not isinstance(checkout_key, str) or not checkout_key:
            raise StripeCheckoutReconciliationError(
                "Checkout intent reference is missing"
            )
        preliminary = CreditCheckoutIntent.query.filter_by(
            checkout_key=checkout_key
        ).first()
        if preliminary is None:
            raise StripeCheckoutReconciliationError(
                "Checkout intent is not available"
            )

        user = None
        if preliminary.user_id is not None:
            user = (
                User.query
                .filter_by(id=preliminary.user_id)
                .populate_existing()
                .with_for_update()
                .first()
            )
        intent = (
            CreditCheckoutIntent.query
            .filter_by(id=preliminary.id)
            .populate_existing()
            .with_for_update()
            .one()
        )
        cls._validate_intent_livemode(intent, livemode)
        cls._validate_identity(intent, session, metadata)

        if event_type == cls.EXPIRATION_EVENT:
            return cls._record_expiration(intent)

        purchase_exists = bool(
            intent.provider_session_id
            and CreditLedgerEntry.query.filter_by(
                provider_reference=intent.provider_session_id,
                payment_provider="stripe",
            ).first()
        )
        if event_type == cls.ASYNC_FAILURE_EVENT:
            changed = (
                not purchase_exists
                and intent.status in cls.UNRESOLVED_STATUSES
            )
            if changed:
                intent.status = CHECKOUT_STATUS_FAILED
                intent.resolved_at = datetime.utcnow()
            return {"received": True, "failed": changed}

        if session.get("payment_status") != "paid":
            if purchase_exists:
                return {"received": True, "credited": False}
            if intent.reconciliation_required:
                return {
                    "received": True,
                    "credited": False,
                    "reconciliation_required": True,
                }
            if intent.status in cls.UNRESOLVED_STATUSES:
                intent.status = CHECKOUT_STATUS_OPEN
            return {
                "received": True,
                "credited": False,
                "pending": intent.status == CHECKOUT_STATUS_OPEN,
            }

        cls._validate_paid_amount(intent, session)
        cls._bind_payment_identity(intent, session, required=True)
        owner_active = bool(
            intent.user_id is not None
            and user is not None
            and user.id == intent.user_id
            and user.password_hash != "DELETED"
        )
        if not owner_active:
            intent.reconciliation_required = True
            summary = credit_service.sync_paid_credit_reversal(
                intent,
                owner_active=False,
            )
            intent.reconciliation_required = (
                summary["net_credited_credits"] > 0
            )
            if intent.reconciliation_required and not intent.reversed_credits:
                intent.status = CHECKOUT_STATUS_RECONCILIATION_REQUIRED
            intent.resolved_at = datetime.utcnow()
            logger.error(
                "[stripe_checkout] paid checkout requires reconciliation "
                "intent_id=%s",
                intent.id,
            )
            result = {
                "received": True,
                "credited": False,
                "reconciliation_required": intent.reconciliation_required,
            }
            if summary["reversed_credits"]:
                result["reversed_credits"] = public_amount(summary["reversed_credits"])
            return result

        _entry, created = credit_service.grant_paid_credits(
            user_id=intent.user_id,
            credits=intent.credits,
            amount_eur=intent.amount_cents / 100,
            provider="stripe",
            provider_reference=intent.provider_session_id,
            commit=False,
            reversal_calculation_version=intent.reversal_calculation_version,
        )
        summary = credit_service.sync_paid_credit_reversal(
            intent,
            owner_active=True,
        )
        intent.resolved_at = datetime.utcnow()
        if created:
            record_owner_event(
                user_id=intent.user_id,
                event_type="credit.purchase_credited",
                resource_type="credit_checkout_intent",
                resource_id=intent.id,
                actor_kind="SYSTEM",
                correlation_key=event_id,
                metadata={"status": intent.status},
            )
        result = {"received": True, "credited": created}
        if summary["reversed_credits"]:
            result.update({
                "reversed_credits": public_amount(summary["reversed_credits"]),
                "net_credited_credits": public_amount(summary["net_credited_credits"]),
            })
        return result

    @classmethod
    def _validate_intent_livemode(
        cls,
        intent: CreditCheckoutIntent,
        livemode: bool,
    ) -> None:
        if intent.provider_livemode is None:
            intent.provider_livemode = livemode
        elif intent.provider_livemode is not livemode:
            raise StripeCheckoutReconciliationError(
                "Stripe purchase mode does not match"
            )

    @classmethod
    def _bind_payment_identity(
        cls,
        intent: CreditCheckoutIntent,
        stripe_object: Any,
        *,
        required: bool = False,
    ) -> None:
        payment_intent = stripe_object.get("payment_intent")
        payment_intent_id = cls._stripe_id(payment_intent)
        if required and payment_intent_id is None:
            raise StripeCheckoutReconciliationError(
                "Stripe PaymentIntent ID is missing"
            )
        if payment_intent_id:
            if (
                intent.provider_payment_intent_id
                and intent.provider_payment_intent_id != payment_intent_id
            ):
                raise StripeCheckoutReconciliationError(
                    "Stripe PaymentIntent ID does not match"
                )
            intent.provider_payment_intent_id = payment_intent_id

        charge_value = stripe_object.get("charge")
        if charge_value is None and hasattr(payment_intent, "get"):
            charge_value = payment_intent.get("latest_charge")
        charge_id = cls._stripe_id(charge_value)
        if charge_id:
            if (
                intent.provider_charge_id
                and intent.provider_charge_id != charge_id
            ):
                raise StripeCheckoutReconciliationError(
                    "Stripe Charge ID does not match"
                )
            intent.provider_charge_id = charge_id

    @classmethod
    def _identity_checkout_keys(cls, stripe_object: Any) -> set[str]:
        metadata_candidates = [stripe_object.get("metadata") or {}]
        payment_intent = stripe_object.get("payment_intent")
        charge = stripe_object.get("charge")
        if hasattr(payment_intent, "get"):
            metadata_candidates.append(payment_intent.get("metadata") or {})
        if hasattr(charge, "get"):
            metadata_candidates.append(charge.get("metadata") or {})
            nested_payment_intent = charge.get("payment_intent")
            if hasattr(nested_payment_intent, "get"):
                metadata_candidates.append(
                    nested_payment_intent.get("metadata") or {}
                )
        return {
            candidate.get("checkout_intent_id")
            for candidate in metadata_candidates
            if hasattr(candidate, "get")
            and isinstance(candidate.get("checkout_intent_id"), str)
            and candidate.get("checkout_intent_id")
        }

    @classmethod
    def _resolve_purchase_intent(
        cls,
        stripe_object: Any,
        livemode: bool,
    ) -> tuple[CreditCheckoutIntent, User | None, bool]:
        checkout_keys = cls._identity_checkout_keys(stripe_object)
        payment_intent_id = cls._stripe_id(
            stripe_object.get("payment_intent")
        )
        charge_id = cls._stripe_id(stripe_object.get("charge"))
        candidates: dict[int, CreditCheckoutIntent] = {}
        for checkout_key in checkout_keys:
            candidate = CreditCheckoutIntent.query.filter_by(
                checkout_key=checkout_key
            ).first()
            if candidate is not None:
                candidates[candidate.id] = candidate
        if payment_intent_id:
            candidate = CreditCheckoutIntent.query.filter_by(
                provider_payment_intent_id=payment_intent_id
            ).first()
            if candidate is not None:
                candidates[candidate.id] = candidate
        if charge_id:
            candidate = CreditCheckoutIntent.query.filter_by(
                provider_charge_id=charge_id
            ).first()
            if candidate is not None:
                candidates[candidate.id] = candidate
        if len(candidates) != 1:
            raise StripeCheckoutReconciliationError(
                "Stripe adjustment purchase identity is unavailable"
            )
        preliminary = next(iter(candidates.values()))
        user = None
        if preliminary.user_id is not None:
            user = (
                User.query
                .filter_by(id=preliminary.user_id)
                .populate_existing()
                .with_for_update()
                .first()
            )
        intent = (
            CreditCheckoutIntent.query
            .filter_by(id=preliminary.id)
            .populate_existing()
            .with_for_update()
            .one()
        )
        if checkout_keys and checkout_keys != {intent.checkout_key}:
            raise StripeCheckoutReconciliationError(
                "Stripe adjustment metadata does not match"
            )
        cls._validate_intent_livemode(intent, livemode)
        cls._bind_payment_identity(intent, stripe_object)
        owner_active = bool(
            intent.user_id is not None
            and user is not None
            and user.id == intent.user_id
            and user.password_hash != "DELETED"
        )
        return intent, user, owner_active

    @staticmethod
    def _validated_adjustment_amount(
        intent: CreditCheckoutIntent,
        stripe_object: Any,
    ) -> int:
        amount = stripe_object.get("amount")
        if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
            raise StripeCheckoutReconciliationError(
                "Stripe adjustment amount is invalid"
            )
        currency = str(stripe_object.get("currency") or "").lower()
        if currency != intent.currency:
            raise StripeCheckoutReconciliationError(
                "Stripe adjustment currency does not match"
            )
        return amount

    @classmethod
    def _reconcile_purchase_adjustment(
        cls,
        event_type: str,
        stripe_object: Any,
        *,
        livemode: bool,
        event_id: str,
        event_created: int,
    ) -> dict[str, Any]:
        kind = "REFUND" if event_type in cls.REFUND_EVENTS else "DISPUTE"
        object_id = cls._stripe_id(stripe_object)
        if object_id is None:
            raise StripeCheckoutReconciliationError(
                f"Stripe {kind.title()} ID is missing"
            )
        intent, _user, owner_active = cls._resolve_purchase_intent(
            stripe_object,
            livemode,
        )
        amount = cls._validated_adjustment_amount(intent, stripe_object)
        status = stripe_object.get("status")
        if not isinstance(status, str) or not status:
            raise StripeCheckoutReconciliationError(
                "Stripe adjustment status is invalid"
            )
        charge_id = cls._stripe_id(stripe_object.get("charge"))

        adjustment = (
            CreditPurchaseAdjustment.query
            .filter_by(provider_object_id=object_id)
            .with_for_update()
            .first()
        )
        if adjustment is None:
            adjustment = CreditPurchaseAdjustment(
                checkout_intent_id=intent.id,
                user_id=intent.user_id if owner_active else None,
                provider_object_id=object_id,
                provider_charge_id=charge_id,
                kind=kind,
                status=status,
                amount_cents=amount,
                provider_event_id=event_id,
                last_event_created=0,
                last_financial_event_created=0,
                last_financial_event_type=None,
            )
            db.session.add(adjustment)
            db.session.flush()
        elif (
            adjustment.checkout_intent_id != intent.id
            or adjustment.kind != kind
            or adjustment.amount_cents != amount
        ):
            raise StripeCheckoutReconciliationError(
                "Stripe adjustment identity does not match"
            )
        if (
            adjustment.provider_charge_id
            and charge_id
            and adjustment.provider_charge_id != charge_id
        ):
            raise StripeCheckoutReconciliationError(
                "Stripe adjustment Charge ID does not match"
            )
        if charge_id:
            adjustment.provider_charge_id = charge_id

        before = (
            adjustment.status,
            adjustment.effective_amount_cents,
            adjustment.is_active,
        )
        if kind == "REFUND":
            known_statuses = (
                cls.REFUND_HOLD_STATUSES | cls.REFUND_RELEASE_STATUSES
            )
            if status not in known_statuses:
                raise StripeCheckoutReconciliationError(
                    "Stripe Refund status is unsupported"
                )
            stale = event_created < adjustment.last_event_created
            terminal_conflict = (
                adjustment.status in {
                    "succeeded",
                    "failed",
                    "canceled",
                }
                and status != adjustment.status
            )
            if not stale and not terminal_conflict:
                adjustment.status = status
                adjustment.effective_amount_cents = (
                    amount if status in cls.REFUND_HOLD_STATUSES else 0
                )
                adjustment.is_active = (
                    adjustment.effective_amount_cents > 0
                )
                adjustment.last_event_created = event_created
                adjustment.provider_event_id = event_id
        else:
            terminal_status_conflict = (
                adjustment.status in {"won", "lost"}
                and status != adjustment.status
            )
            if (
                event_created >= adjustment.last_event_created
                and not terminal_status_conflict
            ):
                adjustment.status = status
                adjustment.last_event_created = event_created
                adjustment.provider_event_id = event_id
            financial_event_is_current = (
                event_created > adjustment.last_financial_event_created
                or (
                    event_created == adjustment.last_financial_event_created
                    and not (
                        adjustment.last_financial_event_type
                        == "charge.dispute.funds_reinstated"
                        and event_type
                        == "charge.dispute.funds_withdrawn"
                    )
                )
            )
            if (
                event_type in cls.DISPUTE_FINANCIAL_EVENTS
                and financial_event_is_current
            ):
                if event_type == "charge.dispute.funds_withdrawn":
                    effective_amount = amount
                else:
                    effective_amount = cls._dispute_outstanding_amount(
                        intent,
                        stripe_object,
                        amount,
                        status,
                    )
                adjustment.effective_amount_cents = effective_amount
                adjustment.is_active = effective_amount > 0
                adjustment.last_financial_event_created = event_created
                adjustment.last_financial_event_type = event_type
                adjustment.provider_event_id = event_id

        after = (
            adjustment.status,
            adjustment.effective_amount_cents,
            adjustment.is_active,
        )
        changed = before != after
        summary = credit_service.sync_paid_credit_reversal(
            intent,
            owner_active=owner_active,
        )
        if owner_active and changed:
            record_owner_event(
                user_id=intent.user_id,
                event_type="credit.purchase_adjusted",
                resource_type="credit_checkout_intent",
                resource_id=intent.id,
                actor_kind="SYSTEM",
                correlation_key=event_id,
                metadata={"status": intent.status},
            )
        return {
            "received": True,
            "adjusted": changed,
            "adjustment_kind": kind.lower(),
            "reversed_credits": public_amount(summary["reversed_credits"]),
            "net_credited_credits": public_amount(summary["net_credited_credits"]),
        }

    @classmethod
    def _dispute_outstanding_amount(
        cls,
        intent: CreditCheckoutIntent,
        dispute: Any,
        amount: int,
        status: str,
    ) -> int:
        balance_transactions = dispute.get("balance_transactions") or []
        expanded_amounts = []
        if isinstance(balance_transactions, (list, tuple)):
            for transaction in balance_transactions:
                if not hasattr(transaction, "get"):
                    continue
                transaction_amount = transaction.get("amount")
                if (
                    not isinstance(transaction_amount, bool)
                    and isinstance(transaction_amount, int)
                ):
                    expanded_amounts.append(transaction_amount)
        if expanded_amounts:
            return min(amount, max(0, -sum(expanded_amounts)))

        # ``funds_reinstated`` can be only the overlapping refunded portion of
        # a lost dispute.  Keep the unreinstated dispute component separate
        # from successful/pending Refund components instead of assuming a win.
        if status == "lost":
            refund_effect = sum(
                row.effective_amount_cents
                for row in CreditPurchaseAdjustment.query.filter_by(
                    checkout_intent_id=intent.id,
                    kind="REFUND",
                    is_active=True,
                ).all()
            )
            return max(0, amount - min(amount, refund_effect))
        return 0

    @classmethod
    def _reconcile_charge_refunded_signal(
        cls,
        charge: Any,
        *,
        livemode: bool,
        event_id: str,
        event_created: int,
    ) -> dict[str, Any]:
        # Stripe's embedded Charge.refunds collection can be paginated. Any
        # objects present are safe semantic hints keyed by Refund ID, but this
        # event never treats ``amount_refunded`` or the embedded page as the
        # exhaustive financial source of truth.
        refunds = charge.get("refunds") or {}
        refund_rows = refunds.get("data") if hasattr(refunds, "get") else None
        if not isinstance(refund_rows, (list, tuple)) or not refund_rows:
            return {
                "received": True,
                "reconciliation_signal": True,
                "adjusted": False,
            }
        results = []
        for raw_refund in refund_rows:
            if not hasattr(raw_refund, "get"):
                continue
            refund = dict(raw_refund)
            refund.setdefault("charge", charge.get("id"))
            refund.setdefault("payment_intent", charge.get("payment_intent"))
            refund.setdefault("metadata", charge.get("metadata") or {})
            results.append(cls._reconcile_purchase_adjustment(
                "refund.updated",
                refund,
                livemode=livemode,
                event_id=event_id,
                event_created=event_created,
            ))
        return {
            "received": True,
            "reconciliation_signal": True,
            "adjusted": any(result["adjusted"] for result in results),
            "refunds_reconciled": len(results),
        }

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
            metadata_credits = int(metadata["credits"])
        except (KeyError, TypeError, ValueError) as exc:
            raise StripeCheckoutReconciliationError(
                "Checkout metadata is invalid"
            ) from exc
        if (
            metadata_credits != intent.credits
            or session.get("client_reference_id") not in (
                None,
                intent.checkout_key,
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
            return {"received": True, "expired": False}
        if intent.reconciliation_required:
            return {
                "received": True,
                "expired": False,
                "reconciliation_required": True,
            }
        intent.status = CHECKOUT_STATUS_EXPIRED
        intent.resolved_at = datetime.utcnow()
        return {"received": True, "expired": True}
