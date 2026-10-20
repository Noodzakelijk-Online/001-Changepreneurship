"""Native NUMERIC and both new revisions on an explicitly disposable database."""
from fractions import Fraction
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from src.utils.exact_amount import ExactAmount
from tests.postgres_runtime import require_disposable_postgres_migration_url
from tests.test_exact_usage_migration import _migration as _usage_migration
from tests.test_exact_reversal_migration import _migration as _reversal_migration


@pytest.fixture
def connection():
    engine = sa.create_engine(require_disposable_postgres_migration_url())
    # Test-owned schema only; never reset public or any existing application schema.
    schema = 'cp_exact_' + uuid4().hex
    with engine.begin() as conn:
        assert conn.dialect.name == 'postgresql'
        conn.execute(sa.schema.CreateSchema(schema))
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql(f'SET search_path TO "{schema}"')
            conn.commit()
            yield conn
            conn.rollback()
    finally:
        with engine.begin() as conn:
            conn.execute(sa.schema.DropSchema(schema, cascade=True))
        engine.dispose()


def _legacy(connection):
    connection.exec_driver_sql('''CREATE TABLE credit_account (
        id INTEGER PRIMARY KEY, balance INTEGER NOT NULL, monthly_cap INTEGER, monthly_spend INTEGER NOT NULL)''')
    connection.exec_driver_sql('''CREATE TABLE credit_checkout_intent (
        id INTEGER PRIMARY KEY, credits INTEGER NOT NULL, amount_cents INTEGER NOT NULL,
        reversed_credits INTEGER NOT NULL, reversed_amount_cents INTEGER NOT NULL,
        CONSTRAINT ck_credit_checkout_intent_reversed_credits CHECK (reversed_credits >= 0 AND reversed_credits <= credits))''')
    connection.exec_driver_sql('''CREATE TABLE credit_ledger_entry (
        id INTEGER PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES credit_account(id),
        actual_cost_eur FLOAT NOT NULL, billed_credits INTEGER NOT NULL, balance_after INTEGER NOT NULL,
        reversed_credits INTEGER NOT NULL, reversed_amount_cents INTEGER NOT NULL,
        CONSTRAINT ck_credit_ledger_entry_reversed_credits CHECK (reversed_credits >= 0))''')
    connection.exec_driver_sql('''CREATE TABLE credit_purchase_adjustment (
        id INTEGER PRIMARY KEY, checkout_intent_id INTEGER NOT NULL REFERENCES credit_checkout_intent(id))''')
    connection.exec_driver_sql('INSERT INTO credit_account VALUES (1, 149, NULL, 0)')
    connection.exec_driver_sql('INSERT INTO credit_checkout_intent VALUES (1, 100, 1000, 1, 19)')
    connection.exec_driver_sql('INSERT INTO credit_ledger_entry VALUES (1, 1, 10.0, -100, 149, 1, 19)')
    connection.exec_driver_sql('INSERT INTO credit_purchase_adjustment VALUES (1, 1)')


def _upgrade(connection):
    _legacy(connection)
    usage = _usage_migration()
    usage.op = Operations(MigrationContext.configure(connection))
    usage.upgrade()
    reversal = _reversal_migration(connection)
    reversal.upgrade()
    return usage, reversal


def test_postgres_both_revisions_preserve_history_and_roundtrip_legacy_downgrade(connection):
    usage, reversal = _upgrade(connection)
    assert connection.exec_driver_sql('SELECT reversed_credits, reversed_amount_cents, reversal_calculation_version FROM credit_checkout_intent').one() == (1, 19, 'legacy_whole_credit')
    assert connection.exec_driver_sql('SELECT billed_credits, balance_after, actual_cost_eur_exact, calculation_version FROM credit_ledger_entry').one() == (-100, 149, None, 'legacy_whole_credit')
    for table, column_name in [('credit_account', 'balance'), ('credit_ledger_entry', 'billed_credits'), ('credit_checkout_intent', 'reversed_credits')]:
        column = next(c for c in sa.inspect(connection).get_columns(table) if c['name'] == column_name)
        assert isinstance(column['type'], sa.Numeric)
        assert column['type'].precision is None
        assert column['type'].scale is None
    reversal.downgrade()
    usage.downgrade()
    assert connection.exec_driver_sql('SELECT reversed_credits, reversed_amount_cents FROM credit_checkout_intent').one() == (1, 19)
    assert connection.exec_driver_sql('SELECT billed_credits, balance_after FROM credit_ledger_entry').one() == (-100, 149)
    usage.upgrade()
    reversal.upgrade()
    assert len(sa.inspect(connection).get_foreign_keys('credit_purchase_adjustment')) == 1
    assert len(sa.inspect(connection).get_foreign_keys('credit_ledger_entry')) == 1


def test_postgres_exact_type_persists_subcent_and_extreme_finite_amounts(connection):
    _upgrade(connection)
    account = sa.Table('credit_account', sa.MetaData(),
                       sa.Column('id', sa.Integer, primary_key=True), sa.Column('balance', ExactAmount()))
    values = [Fraction('0.025'), Fraction('149.9'), Fraction(1, 2**8191)]
    for value in values:
        connection.execute(account.update().where(account.c.id == 1).values(balance=value))
        assert connection.scalar(sa.select(account.c.balance)) == value
    connection.execute(account.update().values(balance=50))
    for _ in range(100):
        connection.execute(account.update().values(balance=account.c.balance - Fraction('0.025')))
    assert connection.scalar(sa.select(account.c.balance)) == Fraction('47.5')


@pytest.mark.parametrize('change', [
    "UPDATE credit_checkout_intent SET reversed_credits=0.1, reversal_calculation_version='cent_exact_v2'",
    "UPDATE credit_ledger_entry SET reversed_credits=0.1",
    "UPDATE credit_checkout_intent SET reversal_calculation_version='cent_exact_v2'",
])
def test_postgres_new_reversal_downgrade_refusal_preserves_schema_and_records(connection, change):
    _, reversal = _upgrade(connection)
    connection.exec_driver_sql(change)
    before = connection.exec_driver_sql('SELECT reversed_credits, reversal_calculation_version FROM credit_checkout_intent').one()
    with pytest.raises(RuntimeError, match='Cannot downgrade exact reversals'):
        reversal.downgrade()
    assert connection.exec_driver_sql('SELECT reversed_credits, reversal_calculation_version FROM credit_checkout_intent').one() == before
    assert 'reversal_calculation_version' in {c['name'] for c in sa.inspect(connection).get_columns('credit_ledger_entry')}
