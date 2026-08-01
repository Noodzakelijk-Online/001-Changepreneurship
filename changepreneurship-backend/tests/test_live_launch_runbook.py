from pathlib import Path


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

    assert "`checkout.session.completed`" in stripe_section
    assert "`checkout.session.async_payment_succeeded`" in stripe_section
    assert "`checkout.session.async_payment_failed`" in stripe_section
    assert "`checkout.session.expired`" in stripe_section
    assert "signed webhook is the only" in stripe_section
    assert "account deletion can proceed" in stripe_section
    assert "credits an active account exactly once" in stripe_section
    assert "never credited or recreated" in stripe_section
