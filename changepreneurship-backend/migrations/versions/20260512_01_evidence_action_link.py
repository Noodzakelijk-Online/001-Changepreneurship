"""S2-4: Add source_action_id to evidence_ledger_entry

Links EvidenceLedgerEntry back to the UserAction that created it.
Required by CEO doc: 'Evidence created from action must link back to action id.'

Revision ID: s24_evidence_action_link
Revises: sprint_e1_ecosystem_schema
Create Date: 2026-05-12
"""
from alembic import op
import sqlalchemy as sa


revision = 's24_evidence_action_link'
down_revision = 'sprint1_execution_spine'
branch_labels = None
depends_on = None


def _column_exists(table_name: str, column_name: str) -> bool:
    columns = sa.inspect(op.get_bind()).get_columns(table_name)
    return any(c['name'] == column_name for c in columns)


def _table_exists(table_name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table_name)


def upgrade():
    # Add source_action_id FK to evidence_ledger_entry
    if _table_exists('evidence_ledger_entry') and not _column_exists('evidence_ledger_entry', 'source_action_id'):
        op.add_column(
            'evidence_ledger_entry',
            sa.Column(
                'source_action_id',
                sa.Integer(),
                sa.ForeignKey('user_action.id', ondelete='SET NULL'),
                nullable=True,
            ),
        )

    # Add stale_reason to evidence_ledger_entry if missing
    if _table_exists('evidence_ledger_entry') and not _column_exists('evidence_ledger_entry', 'stale_reason'):
        op.add_column(
            'evidence_ledger_entry',
            sa.Column('stale_reason', sa.String(200), nullable=True),
        )


def downgrade():
    if _column_exists('evidence_ledger_entry', 'source_action_id'):
        op.drop_column('evidence_ledger_entry', 'source_action_id')
    if _column_exists('evidence_ledger_entry', 'stale_reason'):
        op.drop_column('evidence_ledger_entry', 'stale_reason')
