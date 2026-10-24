"""Exact caller amounts must not lose precision at a legacy float cap."""

import json
from fractions import Fraction

import pytest

from src.models.assessment import User, db
from src.models.mvp_logic import SpendingCap
from src.services.mvp_policies import SpendingCapService


@pytest.fixture
def cap_row(app):
    with app.app_context():
        user = User(username='exact_cap_founder', email='exact-cap@example.test', password_hash='hashed')
        db.session.add(user)
        db.session.flush()
        cap = SpendingCap(user_id=user.id, amount=0.1, cap_type='per_action')
        db.session.add(cap)
        db.session.commit()
        yield cap


@pytest.mark.parametrize('approval_policy', [False, True])
@pytest.mark.parametrize('price,allowed', [
    ('0.099999999999999999', True),
    ('0.1', True),
    ('0.100000000000000001', False),
])
def test_adjacent_exact_prices_respect_legacy_decimal_cap(cap_row, approval_policy, price, allowed):
    cap_row.requires_approval_above_amount = approval_policy
    db.session.commit()

    result = SpendingCapService().check_per_action_cap(
        user_id=cap_row.user_id, venture_id=None, billed_price=Fraction(price),
    )

    assert result['allowed'] is allowed
    assert result['requires_approval'] is (approval_policy and not allowed)
    assert result['cap']['amount'] == 0.1
    json.dumps(result, allow_nan=False)  # No Fraction leaks into the response.


@pytest.mark.parametrize('approval_policy', [False, True])
def test_positive_exact_price_cannot_underflow_past_zero_cap(cap_row, approval_policy):
    cap_row.amount = 0
    cap_row.requires_approval_above_amount = approval_policy
    db.session.commit()
    positive_price = Fraction('1e-1000')
    assert float(positive_price) == 0

    result = SpendingCapService().check_per_action_cap(
        user_id=cap_row.user_id, venture_id=None, billed_price=positive_price,
    )

    assert result['allowed'] is False
    assert result['requires_approval'] is approval_policy
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('price,allowed', [(0.1, True), (0.2, False), (0, True), ('0.1', True)])
def test_ordinary_float_integer_and_decimal_callers_remain_compatible(cap_row, price, allowed):
    result = SpendingCapService().check_per_action_cap(
        user_id=cap_row.user_id, venture_id=None, billed_price=price,
    )

    assert result['allowed'] is allowed
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('price', [
    True, False, None, 'NaN', 'Infinity', '-Infinity', -1,
    Fraction('-1e-1000'), Fraction(1, 3), Fraction(1, 2**8193), '1e10001',
])
def test_invalid_exact_caller_amount_is_rejected_before_cap_lookup(app, price):
    with app.app_context(), pytest.raises(ValueError, match='non-negative finite number'):
        SpendingCapService().check_per_action_cap(user_id=1, venture_id=None, billed_price=price)


@pytest.mark.parametrize('invalid', [True, None, 'NaN', 'Infinity', -1, Fraction('-1e-1000')])
def test_invalid_hydrated_legacy_cap_fails_closed(cap_row, invalid):
    # Preserve the hydrated value under test: SQLite would coerce booleans or
    # reject NaN/NULL before the service can see a corrupt legacy record.
    cap_row.amount = invalid
    with db.session.no_autoflush:
        result = SpendingCapService().check_per_action_cap(
            user_id=cap_row.user_id, venture_id=None, billed_price=0,
        )

    assert result == {
        'allowed': False, 'requires_approval': True,
        'reason': 'Stored per-action cap is invalid.', 'cap_id': cap_row.id,
    }
    json.dumps(result, allow_nan=False)
    db.session.rollback()
