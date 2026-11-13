"""
Tests for the Venture Credits ledger (Sprint 2).

Covers the CEO §8.1 non-negotiable: a metered action must be blocked — not
silently allowed and billed later — if it would exceed balance or monthly cap.
"""
from datetime import datetime, timedelta

import pytest
from fractions import Fraction
from sqlalchemy.orm import Query

from src.models.assessment import db, User
from src.models.credits import CreditAccount, CreditLedgerEntry, billed_credits_for
from src.services import credit_service
from src.services import token_pricing


def _make_user(email="credituser@example.com"):
    user = User(username=email.split("@")[0], email=email, password_hash="hashed")
    db.session.add(user)
    db.session.flush()
    return user


# ── Pricing formula ─────────────────────────────────────────────────────────

def test_billed_credits_matches_ceo_worked_examples():
    # CEO §8.1: billed = actual cost x 2.5; 1 credit = EUR 0.10 of billed price.
    assert billed_credits_for(0.40) == 10
    assert billed_credits_for(3.20) == 80
    assert billed_credits_for(8.00) == 200


def test_billed_credits_for_zero_cost_is_zero():
    assert billed_credits_for(0.0) == 0


@pytest.mark.parametrize(
    ("actual_cost_eur", "expected"),
    [
        ("0.019999", Fraction('0.499975')),
        ("0.020000", Fraction('0.5')),
        ("0.020001", Fraction('0.500025')),
    ],
)
def test_every_positive_cost_is_metered_without_a_whole_credit_minimum(
    actual_cost_eur,
    expected,
):
    assert billed_credits_for(actual_cost_eur) == expected


@pytest.mark.parametrize(
    "actual_cost_eur",
    [-0.01, "nan", "inf", "-inf", "1e1000000", None, True],
)
def test_billed_credits_rejects_invalid_negative_and_nonfinite_costs(
    actual_cost_eur,
):
    with pytest.raises(
        ValueError,
        match="finite and non-negative",
    ):
        billed_credits_for(actual_cost_eur)


def test_invalid_cost_does_not_create_or_mutate_a_credit_account(app):
    with app.app_context():
        user = _make_user("invalid-cost@example.com")
        db.session.commit()

        with pytest.raises(ValueError, match="finite and non-negative"):
            credit_service.charge(
                user_id=user.id,
                action_type="invalid_cost",
                category="AI_REASONING",
                actual_cost_eur="nan",
            )

        assert CreditAccount.query.filter_by(user_id=user.id).count() == 0


# ── Account lifecycle ────────────────────────────────────────────────────────

def test_token_price_rounding_survives_reservation_settlement_and_refund(app, monkeypatch):
    monkeypatch.setenv(token_pricing.INPUT_RATE_ENV, '4.6')
    monkeypatch.setenv(token_pricing.OUTPUT_RATE_ENV, '1')
    with app.app_context():
        user = _make_user('decimal-token-settlement@example.com')
        account = credit_service.get_or_create_account(user.id)
        account.balance = 50
        db.session.commit()
        quoted = token_pricing.quote('x' * 200_000, 0)
        allowed, info = credit_service.charge(
            user_id=user.id, action_type='decimal_quoted_ai', category='AI_REASONING',
            **quoted,
        )
        assert allowed is True
        assert info['entry']['billed_credits'] == 23
        entry_id = info['entry']['id']

        for _ in range(2):
            receipt = credit_service.settle_quote(
                entry_id, user.id, token_pricing.cost_eur(100_000, 0), 100_000, 0,
            )
            assert receipt['billed_credits'] == '11.5'
            assert receipt['actual_cost_eur'] == 0.46
            assert receipt['balance_after'] == '38.5'
            assert credit_service.get_or_create_account(user.id).monthly_spend == Fraction('11.5')

        assert credit_service.refund(entry_id, user.id) is True
        assert credit_service.refund(entry_id, user.id) is False
        assert credit_service.get_or_create_account(user.id).balance == 50
        assert credit_service.get_or_create_account(user.id).monthly_spend == 0

def test_new_account_seeds_a_one_time_introduction_without_a_tier_cap(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        account = credit_service.get_or_create_account(user.id)
        db.session.commit()

        assert account.balance == 15
        assert account.monthly_cap is None
        assert account.monthly_spend == 0


def test_get_or_create_account_is_idempotent(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        first = credit_service.get_or_create_account(user.id)
        db.session.commit()
        second = credit_service.get_or_create_account(user.id)

        assert first.id == second.id
        assert CreditAccount.query.filter_by(user_id=user.id).count() == 1


# ── Charging ─────────────────────────────────────────────────────────────────

def test_charge_deducts_balance_and_writes_ledger_entry(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="test_action",
            category="AI_REASONING",
            actual_cost_eur=0.40,
            description="test charge",
        )

        assert allowed is True
        assert info["balance"] == 5  # 15 - 10
        entry = CreditLedgerEntry.query.filter_by(user_id=user.id).first()
        assert entry is not None
        assert entry.billed_credits == 10
        assert entry.status == "CHARGED"
        assert entry.balance_after == 5


def test_first_account_creation_locks_the_stable_user_row(app, monkeypatch):
    locked_entities = []
    original_with_for_update = Query.with_for_update

    def tracked_with_for_update(query, *args, **kwargs):
        locked_query = original_with_for_update(query, *args, **kwargs)
        locked_entities.append(query.column_descriptions[0].get("entity"))
        return locked_query

    monkeypatch.setattr(Query, "with_for_update", tracked_with_for_update)

    with app.app_context():
        user = _make_user("first-credit-account@example.com")
        db.session.commit()

        account = credit_service.get_or_create_account(user.id)
        db.session.commit()

        assert account.user_id == user.id
        assert locked_entities == [User]


def test_charge_locks_the_existing_account_before_mutating_balance(app, monkeypatch):
    locked_entities = []
    original_with_for_update = Query.with_for_update

    def tracked_with_for_update(query, *args, **kwargs):
        locked_query = original_with_for_update(query, *args, **kwargs)
        locked_entities.append(query.column_descriptions[0].get("entity"))
        assert locked_query._for_update_arg is not None
        return locked_query

    monkeypatch.setattr(Query, "with_for_update", tracked_with_for_update)

    with app.app_context():
        user = _make_user("locked-credit@example.com")
        db.session.flush()
        credit_service.get_or_create_account(user.id)
        db.session.commit()
        locked_entities.clear()

        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="locked_action",
            category="AI_REASONING",
            actual_cost_eur=0.40,
        )

        assert allowed is True
        assert info["balance"] == 5
        assert locked_entities == [User, CreditAccount]


def test_charge_blocks_when_balance_insufficient_and_does_not_deduct(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        # 15 credit starting balance; a 60-credit action (actual cost 2.40) must be blocked.
        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="expensive_action",
            category="DOCUMENT_GENERATION",
            actual_cost_eur=2.40,
        )

        assert allowed is False
        assert info["error"] == "INSUFFICIENT_CREDITS"
        account = credit_service.get_or_create_account(user.id)
        assert account.balance == 15  # unchanged
        assert CreditLedgerEntry.query.filter_by(user_id=user.id).count() == 0


def test_charge_blocks_when_monthly_cap_reached_even_with_balance(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        account = credit_service.get_or_create_account(user.id)
        account.balance = 1000  # plenty of balance
        account.monthly_cap = 20
        account.monthly_spend = 15
        db.session.commit()

        # 10-credit action would push monthly_spend to 25, over the 20 cap.
        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="capped_action",
            category="RESEARCH",
            actual_cost_eur=0.40,
        )

        assert allowed is False
        assert info["error"] == "MONTHLY_CAP_REACHED"
        account = credit_service.get_or_create_account(user.id)
        assert account.balance == 1000  # unchanged


def test_legacy_tier_cap_is_retired_without_minting_more_credits(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        account = credit_service.get_or_create_account(user.id)
        account.balance = 17
        account.monthly_cap = 300  # legacy Explorer allowance
        db.session.commit()

        refreshed = credit_service.get_or_create_account(user.id)
        assert refreshed.balance == 17
        assert refreshed.monthly_cap is None


def test_user_selected_legacy_sized_cap_survives_legacy_cap_cleanup(app):
    with app.app_context():
        user = _make_user("user-monthly-cap@example.com")
        db.session.commit()

        updated = credit_service.set_monthly_cap(user.id, 300)
        assert updated["monthly_cap"] == 300
        assert updated["monthly_cap_user_set"] is True

        account = credit_service.get_or_create_account(user.id)
        assert account.monthly_cap == 300
        assert account.monthly_cap_user_set is True


def test_user_set_monthly_cap_blocks_paid_usage_without_partial_charge(app):
    with app.app_context():
        user = _make_user("user-monthly-cap-enforced@example.com")
        db.session.commit()
        account = credit_service.get_or_create_account(user.id)
        account.balance = 1000
        account.monthly_spend = 15
        db.session.commit()

        credit_service.set_monthly_cap(user.id, 20)
        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="user_capped_action",
            category="RESEARCH",
            actual_cost_eur=0.40,
        )

        assert allowed is False
        assert info["error"] == "MONTHLY_CAP_REACHED"
        unchanged = credit_service.get_or_create_account(user.id)
        assert unchanged.monthly_cap == 20
        assert unchanged.monthly_spend == 15
        assert unchanged.balance == 1000
        assert CreditLedgerEntry.query.filter_by(user_id=user.id).count() == 0


def test_monthly_cycle_rollover_recounts_only_charged_entries_in_current_month(app):
    with app.app_context():
        user = _make_user("monthly-cycle-rollover@example.com")
        db.session.commit()
        account = credit_service.get_or_create_account(user.id, for_update=True)
        account.cycle_started_at = datetime(2026, 9, 1)
        db.session.add_all([
            CreditLedgerEntry(
                user_id=user.id,
                account_id=account.id,
                action_type="october_charge",
                category="RESEARCH",
                billed_credits=7,
                balance_after=43,
                status="CHARGED",
                created_at=datetime(2026, 10, 4),
            ),
            CreditLedgerEntry(
                user_id=user.id,
                account_id=account.id,
                action_type="october_refund",
                category="RESEARCH",
                billed_credits=11,
                balance_after=32,
                status="REFUNDED",
                created_at=datetime(2026, 10, 5),
            ),
        ])
        db.session.flush()

        credit_service._roll_monthly_cycle(account, now=datetime(2026, 10, 16))

        assert account.cycle_started_at == datetime(2026, 10, 1)
        assert account.monthly_spend == 7


def test_refund_from_previous_month_does_not_reduce_current_month_spend(app):
    with app.app_context():
        user = _make_user("previous-month-refund@example.com")
        db.session.commit()
        now = datetime.utcnow()
        current_month_start = datetime(now.year, now.month, 1)
        if now.month == 1:
            previous_month_start = datetime(now.year - 1, 12, 1)
        else:
            previous_month_start = datetime(now.year, now.month - 1, 1)

        account = credit_service.get_or_create_account(user.id, for_update=True)
        account.balance = 50
        account.monthly_cap = 100
        account.cycle_started_at = previous_month_start
        db.session.commit()

        previous_month_charge = CreditLedgerEntry(
            user_id=user.id,
            account_id=account.id,
            action_type="previous_month_charge",
            category="RESEARCH",
            billed_credits=15,
            balance_after=35,
            status="CHARGED",
            created_at=previous_month_start + timedelta(days=2),
        )
        current_month_charge = CreditLedgerEntry(
            user_id=user.id,
            account_id=account.id,
            action_type="current_month_charge",
            category="RESEARCH",
            billed_credits=5,
            balance_after=30,
            status="CHARGED",
            created_at=current_month_start + timedelta(days=1),
        )
        db.session.add_all([previous_month_charge, current_month_charge])
        db.session.commit()

        assert credit_service.refund(previous_month_charge.id, user.id) is True

        refreshed = CreditAccount.query.filter_by(user_id=user.id).one()
        assert refreshed.cycle_started_at == current_month_start
        assert refreshed.monthly_spend == 5
        assert refreshed.balance == 65


def test_charge_with_zero_actual_cost_never_blocks_and_charges_nothing(app):
    """CEO §8.1 'no incurred cost means no passed-on cost' (19980-19983)."""
    with app.app_context():
        user = _make_user()
        db.session.commit()

        account = credit_service.get_or_create_account(user.id)
        account.balance = 0  # even with zero balance, a free action must succeed
        db.session.commit()

        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="free_action",
            category="AI_REASONING",
            actual_cost_eur=0.0,
        )

        assert allowed is True
        assert info["balance"] == 0
        entry = CreditLedgerEntry.query.filter_by(user_id=user.id).first()
        assert entry.billed_credits == 0


def test_refund_restores_balance_and_marks_entry_refunded(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        allowed, info = credit_service.charge(
            user_id=user.id, action_type="a", category="AI_REASONING", actual_cost_eur=0.40,
        )
        assert allowed is True
        entry_id = info["entry"]["id"]

        ok = credit_service.refund(entry_id, user.id)
        assert ok is True

        account = credit_service.get_or_create_account(user.id)
        assert account.balance == 15  # fully restored
        entry = db.session.get(CreditLedgerEntry, entry_id)
        assert entry.status == "REFUNDED"
        assert entry.refunded_at is not None


def test_refund_is_not_double_spendable(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        allowed, info = credit_service.charge(
            user_id=user.id, action_type="a", category="AI_REASONING", actual_cost_eur=0.40,
        )
        entry_id = info["entry"]["id"]

        assert credit_service.refund(entry_id, user.id) is True
        # Refunding an already-refunded entry must be a no-op, not a double credit.
        assert credit_service.refund(entry_id, user.id) is False
        account = credit_service.get_or_create_account(user.id)
        assert account.balance == 15


def test_settle_quote_returns_unused_credits_and_records_actual_tokens(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        allowed, info = credit_service.charge(
            user_id=user.id, action_type="quoted_ai", category="AI_REASONING",
            actual_cost_eur=0.40, input_tokens=4000, output_tokens=8000,
            provider="groq", model="quoted-model",
        )
        assert allowed is True

        receipt = credit_service.settle_quote(
            info["entry"]["id"], user.id, actual_cost_eur=0.20,
            input_tokens=120, output_tokens=80, provider="groq", model="actual-model",
        )
        assert receipt["billed_credits"] == 5
        assert receipt["input_tokens"] == 120
        assert receipt["output_tokens"] == 80
        assert receipt["model"] == "actual-model"
        assert credit_service.get_or_create_account(user.id).balance == 10


def test_settle_quote_keeps_the_exact_fractional_credit_for_positive_cost(app):
    with app.app_context():
        user = _make_user("tiny-settlement@example.com")
        db.session.commit()
        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="tiny_quoted_ai",
            category="AI_REASONING",
            actual_cost_eur=0.40,
            input_tokens=4000,
            output_tokens=8000,
        )
        assert allowed is True

        receipt = credit_service.settle_quote(
            info["entry"]["id"],
            user.id,
            actual_cost_eur="0.001",
            input_tokens=1,
            output_tokens=1,
        )

        assert receipt["billed_credits"] == '0.025'
        assert credit_service.get_or_create_account(user.id).balance == Fraction('14.975')


@pytest.mark.parametrize(
    ('actual_cost_eur', 'input_tokens', 'output_tokens'),
    [
        (0.400001, 120, 80),
        (0.20, 4001, 80),
        (0.20, 120, 8001),
    ],
)
def test_settlement_never_exceeds_the_reserved_cost_or_token_bounds(
    app, actual_cost_eur, input_tokens, output_tokens,
):
    with app.app_context():
        user = _make_user()
        db.session.commit()
        allowed, info = credit_service.charge(
            user_id=user.id,
            action_type="quoted_ai",
            category="AI_REASONING",
            actual_cost_eur=0.40,
            input_tokens=4000,
            output_tokens=8000,
            provider="groq",
            model="quoted-model",
        )
        assert allowed is True
        entry_id = info["entry"]["id"]

        with pytest.raises(ValueError, match="exceeds the approved usage quote"):
            credit_service.settle_quote(
                entry_id,
                user.id,
                actual_cost_eur=actual_cost_eur,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                provider="groq",
                model="actual-model",
            )

        entry = db.session.get(CreditLedgerEntry, entry_id)
        assert entry.status == "CHARGED"
        assert entry.actual_cost_eur == 0.40
        assert entry.input_tokens == 4000
        assert entry.output_tokens == 8000
        assert credit_service.get_or_create_account(user.id).balance == 5


def test_get_history_returns_most_recent_first(app):
    with app.app_context():
        user = _make_user()
        db.session.commit()

        credit_service.charge(user_id=user.id, action_type="first", category="AI_REASONING", actual_cost_eur=0.10)
        credit_service.charge(user_id=user.id, action_type="second", category="AI_REASONING", actual_cost_eur=0.10)

        history = credit_service.get_history(user.id)
        assert len(history) == 2
        assert history[0]["action_type"] == "second"
        assert history[1]["action_type"] == "first"
