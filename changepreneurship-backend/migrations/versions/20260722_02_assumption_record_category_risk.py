"""add category/risk_level to assumption_record

src.models.mvp_logic.AssumptionRecord and src.models.vos_records.AssumptionRecord
both mapped the same 'assumption_record' table with incompatible schemas. The
vos_records version is the one the live app and frontend AssumptionTrackerPage
actually use; the mvp_logic side is being retired in favor of it. These two
columns are the only fields the mvp_logic side needed that vos_records didn't
already have (its unused linked_evidence_id FK is dropped, not carried over).

Revision ID: assumption_record_category_risk
Revises: 20260720_06_stripe_credit_replenishment
"""
from alembic import op
import sqlalchemy as sa


revision = 'assumption_record_category_risk'
down_revision = '20260720_06_stripe_credit_replenishment'
branch_labels = None
depends_on = None

_OWNERSHIP_TABLE = 'migration_assumption_record_category_risk_owner'


def _has_table(table_name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table_name)


def _has_column(column_name: str) -> bool:
    columns = sa.inspect(op.get_bind()).get_columns('assumption_record')
    return any(column['name'] == column_name for column in columns)


def upgrade() -> None:
    added_columns = []
    if not _has_column('category'):
        op.add_column('assumption_record', sa.Column('category', sa.String(length=80), nullable=True))
        added_columns.append('category')
    if not _has_column('risk_level'):
        op.add_column('assumption_record', sa.Column('risk_level', sa.String(length=40), nullable=True))
        added_columns.append('risk_level')

    # Track only columns this migration owns.  Existing deployments may have
    # added one of these fields out-of-band; their legacy data must survive a
    # downgrade while a clean install remains fully reversible.
    if added_columns:
        if not _has_table(_OWNERSHIP_TABLE):
            op.create_table(
                _OWNERSHIP_TABLE,
                sa.Column('column_name', sa.String(length=40), primary_key=True),
            )
        for column_name in added_columns:
            op.execute(
                sa.text(
                    f'INSERT INTO {_OWNERSHIP_TABLE} (column_name) '
                    'VALUES (:column_name)'
                ).bindparams(column_name=column_name)
            )


def downgrade() -> None:
    if not _has_table(_OWNERSHIP_TABLE):
        # These columns predate this migration in some deployments; do not
        # risk dropping founder data from an ambiguous historical schema.
        return

    owned_columns = {
        row[0]
        for row in op.get_bind().execute(
            sa.text(f'SELECT column_name FROM {_OWNERSHIP_TABLE}')
        )
    }
    for column_name in ('risk_level', 'category'):
        if column_name in owned_columns and _has_column(column_name):
            op.drop_column('assumption_record', column_name)
    op.drop_table(_OWNERSHIP_TABLE)
