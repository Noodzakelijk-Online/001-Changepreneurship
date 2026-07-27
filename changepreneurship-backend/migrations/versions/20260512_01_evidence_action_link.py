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

_OWNERSHIP_TABLE = '_s24_evidence_action_link_ownership'
_USER_ACTION_MARKER = 'user_action.table'


def _column_exists(table_name: str, column_name: str) -> bool:
    columns = sa.inspect(op.get_bind()).get_columns(table_name)
    return any(c['name'] == column_name for c in columns)


def _table_exists(table_name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table_name)


def _mark_user_action_owned() -> None:
    """Persist that this revision created the repaired user_action table."""
    if not _table_exists(_OWNERSHIP_TABLE):
        op.create_table(
            _OWNERSHIP_TABLE,
            sa.Column('object_name', sa.String(length=120), primary_key=True),
        )
    op.get_bind().execute(
        sa.text(
            f'INSERT INTO {_OWNERSHIP_TABLE} (object_name) VALUES (:object_name)'
        ),
        {'object_name': _USER_ACTION_MARKER},
    )


def _owns_user_action_table() -> bool:
    if not _table_exists(_OWNERSHIP_TABLE):
        return False
    return op.get_bind().execute(
        sa.text(
            f'SELECT 1 FROM {_OWNERSHIP_TABLE} '
            'WHERE object_name = :object_name LIMIT 1'
        ),
        {'object_name': _USER_ACTION_MARKER},
    ).first() is not None


def _clear_user_action_marker() -> None:
    if not _table_exists(_OWNERSHIP_TABLE):
        return
    bind = op.get_bind()
    bind.execute(
        sa.text(
            f'DELETE FROM {_OWNERSHIP_TABLE} WHERE object_name = :object_name'
        ),
        {'object_name': _USER_ACTION_MARKER},
    )
    if not bind.execute(sa.text(f'SELECT 1 FROM {_OWNERSHIP_TABLE} LIMIT 1')).first():
        op.drop_table(_OWNERSHIP_TABLE)


def _ensure_user_action_table() -> None:
    """Repair legacy databases whose baseline never created ``user_action``.

    The repository's current baseline contains this table, but that migration
    may already have been applied to an existing database before the table was
    added.  This revision is the first one that creates a foreign key to it, so
    it is the last safe point to repair the legacy schema before SQLite batch
    mode or PostgreSQL constraint creation tries to resolve the target.
    """
    if _table_exists('user_action'):
        return

    op.create_table(
        'user_action',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('action_type', sa.String(length=80), nullable=False),
        sa.Column('action_data', sa.JSON(), nullable=True),
        sa.Column('rationale', sa.Text(), nullable=True),
        sa.Column('external_platform', sa.String(length=80), nullable=True),
        sa.Column('external_account_id', sa.String(length=255), nullable=True),
        sa.Column('content_hash', sa.String(length=64), nullable=True),
        sa.Column('title', sa.String(length=200), nullable=True),
        sa.Column('phase_id', sa.String(length=80), nullable=True),
        sa.Column('source', sa.String(length=40), nullable=False, server_default='venture_state'),
        sa.Column('source_version', sa.String(length=64), nullable=True),
        sa.Column('is_stale', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('approval_status', sa.String(length=30), nullable=False, server_default='PROPOSED'),
        sa.Column('proposed_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('reviewed_at', sa.DateTime(), nullable=True),
        sa.Column('approved_at', sa.DateTime(), nullable=True),
        sa.Column('queued_at', sa.DateTime(), nullable=True),
        sa.Column('executed_at', sa.DateTime(), nullable=True),
        sa.Column('outcome_recorded_at', sa.DateTime(), nullable=True),
        # Keep the current UserAction shape for repaired legacy databases.
        # The owning sprint_e1 migration uses _add_column_if_missing, so these
        # columns remain safe when that migration is applied afterward.
        sa.Column('outcome_data', sa.JSON(), nullable=True),
        sa.Column('outcome_summary', sa.Text(), nullable=True),
        sa.Column('outcome_type', sa.String(length=60), nullable=True),
        sa.Column('venture_state_impact', sa.String(length=100), nullable=True),
        sa.Column('rejected_at', sa.DateTime(), nullable=True),
        sa.Column('expires_at', sa.DateTime(), nullable=True),
        sa.Column('execution_started_at', sa.DateTime(), nullable=True),
        sa.Column('execution_finished_at', sa.DateTime(), nullable=True),
        sa.Column('executor_type', sa.String(length=80), nullable=True),
        sa.Column('execution_is_mock', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('result_data', sa.JSON(), nullable=True),
        sa.Column('failure_reason', sa.Text(), nullable=True),
        sa.Column('rejection_reason', sa.Text(), nullable=True),
        sa.Column('cost_credits', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('audit_trail', sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.ForeignKeyConstraint(['user_id'], ['user.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    _mark_user_action_owned()


def upgrade():
    _ensure_user_action_table()
    if not _table_exists('evidence_ledger_entry'):
        return

    needs_source_action = not _column_exists('evidence_ledger_entry', 'source_action_id')
    needs_stale_reason = not _column_exists('evidence_ledger_entry', 'stale_reason')
    if not (needs_source_action or needs_stale_reason):
        return

    # SQLite cannot add a foreign-key constraint with ALTER TABLE. Batch mode
    # recreates the table only for this historical schema transition.
    with op.batch_alter_table(
        'evidence_ledger_entry',
        reflect_kwargs={'resolve_fks': False},
    ) as batch_op:
        if needs_source_action:
            batch_op.add_column(sa.Column('source_action_id', sa.Integer(), nullable=True))
            batch_op.create_foreign_key(
                'fk_evidence_ledger_entry_source_action_id_user_action',
                'user_action',
                ['source_action_id'],
                ['id'],
                ondelete='SET NULL',
            )
        if needs_stale_reason:
            batch_op.add_column(sa.Column('stale_reason', sa.String(200), nullable=True))


def downgrade():
    if _table_exists('evidence_ledger_entry'):
        has_source_action = _column_exists('evidence_ledger_entry', 'source_action_id')
        has_stale_reason = _column_exists('evidence_ledger_entry', 'stale_reason')
        if has_source_action or has_stale_reason:
            source_action_fk_name = next(
                (
                    fk.get('name')
                    for fk in sa.inspect(op.get_bind()).get_foreign_keys('evidence_ledger_entry')
                    if fk.get('constrained_columns') == ['source_action_id']
                    and fk.get('referred_table') == 'user_action'
                ),
                None,
            )
            with op.batch_alter_table(
                'evidence_ledger_entry',
                reflect_kwargs={'resolve_fks': False},
            ) as batch_op:
                if has_source_action:
                    if source_action_fk_name:
                        batch_op.drop_constraint(source_action_fk_name, type_='foreignkey')
                    batch_op.drop_column('source_action_id')
                if has_stale_reason:
                    batch_op.drop_column('stale_reason')

    # Never remove a pre-existing user_action table.  Only the marker written
    # by _ensure_user_action_table authorizes this revision to drop it.
    if _owns_user_action_table() and _table_exists('user_action'):
        op.drop_table('user_action')
    _clear_user_action_marker()
