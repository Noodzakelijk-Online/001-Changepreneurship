from pathlib import Path

from src.services.stripe_checkout_service import StripeCheckoutService


RUNBOOK = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "LIVE_LAUNCH_RUNBOOK.md"
)


def test_stripe_launch_contract_covers_delayed_and_expired_checkout_events():
    stripe_section = RUNBOOK.read_text(encoding="utf-8").split(
        "## 3. Enable prepaid credits only when Stripe is ready",
        1,
    )[1].split("## 4. Operational acceptance checks", 1)[0]

    supported_events = (
        StripeCheckoutService.COMPLETION_EVENTS
        | StripeCheckoutService.REFUND_EVENTS
        | StripeCheckoutService.DISPUTE_WORKFLOW_EVENTS
        | StripeCheckoutService.DISPUTE_FINANCIAL_EVENTS
        | {
            StripeCheckoutService.ASYNC_FAILURE_EVENT,
            StripeCheckoutService.EXPIRATION_EVENT,
            StripeCheckoutService.CHARGE_REFUNDED_EVENT,
        }
    )
    assert len(supported_events) == 13
    for event_type in supported_events:
        assert f"`{event_type}`" in stripe_section
    assert "signed webhook is the only" in stripe_section
    assert "account deletion can proceed" in stripe_section
    assert "credits an active account exactly once" in stripe_section
    assert "never credited or recreated" in stripe_section
