"""Version purchase reversal arithmetic without repricing historical receipts.

Revision ID: exact_credit_reversals
Revises: exact_usage_amounts
"""
from decimal import Decimal, InvalidOperation

from alembic import op
import sqlalchemy as sa

revision = 'exact_credit_reversals'
down_revision = 'exact_usage_amounts'
branch_labels = None
depends_on = None

_TABLES = ('credit_checkout_intent', 'credit_ledger_entry')
_CHECKS = {
    'credit_checkout_intent': 'ck_credit_checkout_intent_reversed_credits',
    'credit_ledger_entry': 'ck_credit_ledger_entry_reversed_credits',
}


def _amount_type():
    return sa.Numeric().with_variant(sa.Text(), 'sqlite')


def _lock_tables():
    connection = op.get_bind()
    if connection.dialect.name not in {'sqlite', 'postgresql'}:
        raise RuntimeError('Exact reversal migration requires PostgreSQL or offline SQLite')
    if connection.dialect.name == 'sqlite' and connection.exec_driver_sql('PRAGMA foreign_keys').scalar():
        raise RuntimeError('Exact reversal migration requires an offline SQLite connection; verify foreign_key_check before reopening')
    if connection.dialect.name == 'postgresql':
        op.execute(sa.text('LOCK TABLE credit_checkout_intent, credit_ledger_entry IN ACCESS EXCLUSIVE MODE'))


def _require_legacy_integers(message):
    connection = op.get_bind()
    limit = 2 ** (31 if connection.dialect.name == 'postgresql' else 63)
    for table in _TABLES:
        columns = 'reversed_credits, credits' if table == 'credit_checkout_intent' else 'reversed_credits'
        rows = connection.execute(sa.text(f'SELECT {columns} FROM {table}'))
        while batch := rows.fetchmany(1000):
            for row in batch:
                try:
                    amount = Decimal(str(row[0]))
                    valid = amount.is_finite() and amount == amount.to_integral_value() and 0 <= amount < limit
                    if len(row) > 1:
                        valid = valid and amount <= row[1]
                except (InvalidOperation, TypeError, ValueError):
                    valid = False
                if not valid:
                    raise RuntimeError(message)


def _check_sql(table, *, exact):
    column = 'CAST(reversed_credits AS NUMERIC)' if exact else 'reversed_credits'
    predicate = f'{column} >= 0'
    if table == 'credit_checkout_intent':
        predicate += f' AND {column} <= credits'
    return predicate


def upgrade():
    _lock_tables()
    _require_legacy_integers('Cannot migrate malformed legacy reversal amounts')
    for table in _TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(_CHECKS[table], type_='check')
            batch.alter_column('reversed_credits', existing_type=sa.Integer(), type_=_amount_type(),
                               postgresql_using='reversed_credits::numeric')
            batch.add_column(sa.Column('reversal_calculation_version', sa.String(32), nullable=False,
                                       server_default='legacy_whole_credit'))
            batch.create_check_constraint(_CHECKS[table], _check_sql(table, exact=True))


def downgrade():
    _lock_tables()
    for table in _TABLES:
        if op.get_bind().execute(sa.text(
            f"SELECT 1 FROM {table} WHERE reversal_calculation_version <> 'legacy_whole_credit' LIMIT 1"
        )).first():
            raise RuntimeError('Cannot downgrade exact reversals: preserve new purchase policies')
    _require_legacy_integers('Cannot downgrade exact reversals: fractional or out-of-range amounts exist')
    # All refusal checks precede the first schema mutation on both dialects.
    for table in _TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(_CHECKS[table], type_='check')
            batch.drop_column('reversal_calculation_version')
            batch.alter_column('reversed_credits', existing_type=_amount_type(), type_=sa.Integer(),
                               postgresql_using='reversed_credits::integer')
            batch.create_check_constraint(_CHECKS[table], _check_sql(table, exact=False))
