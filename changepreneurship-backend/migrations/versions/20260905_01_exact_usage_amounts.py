"""Preserve fractional usage and historical charged amounts.

Revision ID: exact_usage_amounts
Revises: credit_purchase_reversals
"""
from decimal import Decimal, InvalidOperation

from alembic import op
import sqlalchemy as sa

revision = 'exact_usage_amounts'
down_revision = 'credit_purchase_reversals'
branch_labels = None
depends_on = None

_COLUMNS = {
    'credit_account': ('balance', 'monthly_cap', 'monthly_spend'),
    'credit_ledger_entry': ('billed_credits', 'balance_after'),
}


def _amount_type():
    return sa.Numeric().with_variant(sa.Text(), 'sqlite')


def _lock_tables():
    if (op.get_bind().dialect.name == 'sqlite'
            and op.get_bind().exec_driver_sql('PRAGMA foreign_keys').scalar()):
        raise RuntimeError(
            'Exact usage migration requires an offline SQLite connection with '
            'foreign-key enforcement configured before its transaction; '
            'verify foreign_key_check before reopening. Production requires PostgreSQL.'
        )
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text('LOCK TABLE credit_account, credit_ledger_entry IN ACCESS EXCLUSIVE MODE'))


def _require_legacy_integers(message):
    connection = op.get_bind()
    limit = 2 ** (31 if connection.dialect.name == 'postgresql' else 63)
    for table, columns in _COLUMNS.items():
        rows = connection.execute(sa.text(f'SELECT {", ".join(columns)} FROM {table}'))
        while batch := rows.fetchmany(1000):
            for row in batch:
                for value in row:
                    if value is None:
                        continue
                    try:
                        amount = Decimal(str(value))
                        valid = amount.is_finite() and amount == amount.to_integral_value() and -limit <= amount < limit
                    except (InvalidOperation, ValueError):
                        valid = False
                    if not valid:
                        raise RuntimeError(message)


def upgrade():
    _lock_tables()
    _require_legacy_integers('Cannot migrate malformed legacy credit amounts')
    for table, columns in _COLUMNS.items():
        with op.batch_alter_table(table) as batch:
            for name in columns:
                batch.alter_column(name, existing_type=sa.Integer(), type_=_amount_type(),
                                   postgresql_using=f'{name}::numeric')
    with op.batch_alter_table('credit_ledger_entry') as batch:
        batch.add_column(sa.Column('actual_cost_eur_exact', _amount_type(), nullable=True))
        batch.add_column(sa.Column('calculation_version', sa.String(32), nullable=False,
                                   server_default='legacy_whole_credit'))


def downgrade():
    _lock_tables()
    has_exact_receipts = op.get_bind().execute(sa.text(
        "SELECT 1 FROM credit_ledger_entry WHERE actual_cost_eur_exact IS NOT NULL "
        "OR calculation_version <> 'legacy_whole_credit' LIMIT 1"
    )).first()
    if has_exact_receipts:
        raise RuntimeError('Cannot downgrade exact usage: preserve new financial receipts')
    _require_legacy_integers('Cannot downgrade exact usage: fractional or out-of-range amounts exist')
    # Every refusal check above happens before the first schema mutation.
    with op.batch_alter_table('credit_ledger_entry') as batch:
        batch.drop_column('calculation_version')
        batch.drop_column('actual_cost_eur_exact')
    for table, columns in _COLUMNS.items():
        with op.batch_alter_table(table) as batch:
            for name in columns:
                batch.alter_column(name, existing_type=_amount_type(), type_=sa.Integer(),
                                   postgresql_using=f'{name}::integer')
