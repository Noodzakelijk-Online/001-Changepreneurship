from decimal import Decimal, localcontext
from fractions import Fraction

import pytest
import sqlalchemy as sa

from src.utils.exact_amount import ExactAmount, decimal_amount, exact_amount, public_amount


@pytest.mark.parametrize('value', [True, False, None, 'NaN', 'Infinity', '1/3', '1e1000000', 'x' * 2049])
def test_invalid_monetary_input_is_rejected(value):
    with pytest.raises(ValueError):
        exact_amount(value)


def test_nonterminating_rational_is_not_rounded_into_money():
    with pytest.raises(ValueError):
        decimal_amount(Fraction(1, 3))


def test_fractional_usage_preserves_every_digit_independent_of_decimal_context():
    with localcontext() as context:
        context.prec = 3
        cost = exact_amount('0.459999999999999999')
        assert decimal_amount(cost * 25) == '11.499999999999999975'
        balance = exact_amount(50)
        for _ in range(100):
            balance -= exact_amount('0.001') * 25
        assert public_amount(balance) == '47.5'
        assert public_amount(exact_amount('50.000')) == 50
        assert public_amount(None) is None


@pytest.mark.parametrize('value', ['0.0000000000000000001', '-17.025', '47.5', '1e-324'])
def test_sqlite_round_trip_preserves_exact_fractional_amounts(value):
    engine = sa.create_engine('sqlite://')
    metadata = sa.MetaData()
    amounts = sa.Table('amounts', metadata, sa.Column('value', ExactAmount(), nullable=False))
    with engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(amounts.insert().values(value=Decimal(value)))
        result = connection.scalar(sa.select(amounts.c.value))
        assert result == Fraction(Decimal(value))
        assert isinstance(result, Fraction)


def test_extremely_small_charge_does_not_make_a_balance_unreadable():
    balance = exact_amount(50) - exact_amount('1e-1000') * 25
    assert exact_amount(decimal_amount(balance)) == balance


@pytest.mark.parametrize('amount', [Fraction(1, 2 ** 8191), 50 - Fraction(1, 2 ** 8180)])
def test_accepted_extreme_amount_survives_storage_without_changing_integer_safety_limit(amount):
    import sys

    original_limit = sys.get_int_max_str_digits()
    assert exact_amount(amount) == amount
    engine = sa.create_engine('sqlite://')
    metadata = sa.MetaData()
    amounts = sa.Table('amounts', metadata, sa.Column('value', ExactAmount(), nullable=False))
    with engine.begin() as connection:
        metadata.create_all(connection)
        connection.execute(amounts.insert().values(value=amount))
        assert connection.scalar(sa.select(amounts.c.value)) == amount
        assert exact_amount(public_amount(amount)) == amount
    assert sys.get_int_max_str_digits() == original_limit


@pytest.mark.parametrize('amount', [Fraction(1, 2 ** 8191), 50 - Fraction(1, 2 ** 8180)])
def test_accepted_extreme_amount_succeeds_even_with_pydecimal_and_low_precision(monkeypatch, amount):
    import _pydecimal
    import src.utils.exact_amount as exact_amount_mod

    monkeypatch.setattr(exact_amount_mod, 'Decimal', _pydecimal.Decimal)
    with localcontext() as context:
        context.prec = 3
        rendered = decimal_amount(amount)
        assert exact_amount(rendered) == amount
        assert exact_amount(public_amount(amount)) == amount
