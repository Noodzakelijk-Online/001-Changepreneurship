"""Add owner-scoped history indexes.

The action history, evidence ledger, and assumption tracker all paginate an
owner's records newest-first.  These indexes match those hot paths without
adding speculative indexes for free-text search or rarely-used filters.

Revision ID: owner_history_indexes
Revises: assumption_record_category_risk
"""
from alembic import op
import sqlalchemy as sa


revision = 'owner_history_indexes'
down_revision = 'assumption_record_category_risk'
branch_labels = None
depends_on = None


_INDEXES = (
    ('ix_user_action_user_proposed_at', 'user_action', ['user_id', 'proposed_at']),
    ('ix_evidence_ledger_entry_user_created_at', 'evidence_ledger_entry', ['user_id', 'created_at']),
    ('ix_assumption_record_user_venture_updated_at', 'assumption_record', ['user_id', 'venture_id', 'updated_at']),
    # The default assumptions endpoint can run owner-wide when no current
    # venture exists, so keep a matching `(user_id, updated_at)` ordering in
    # addition to the current-venture index above.
    ('ix_assumption_record_user_updated_at', 'assumption_record', ['user_id', 'updated_at']),
)
_OWNERSHIP_TABLE = '_owner_history_index_ownership'


def _has_index(table_name: str, index_name: str) -> bool:
    return any(index['name'] == index_name for index in sa.inspect(op.get_bind()).get_indexes(table_name))


def _has_ownership_table() -> bool:
    return sa.inspect(op.get_bind()).has_table(_OWNERSHIP_TABLE)


def _ensure_ownership_table() -> None:
    if not _has_ownership_table():
        op.create_table(
            _OWNERSHIP_TABLE,
            sa.Column('index_name', sa.String(128), primary_key=True),
        )


def _mark_owned(index_name: str) -> None:
    op.get_bind().execute(
        sa.text(f'INSERT INTO {_OWNERSHIP_TABLE} (index_name) VALUES (:index_name)'),
        {'index_name': index_name},
    )


def _was_owned(index_name: str) -> bool:
    if not _has_ownership_table():
        return False
    return op.get_bind().execute(
        sa.text(f'SELECT 1 FROM {_OWNERSHIP_TABLE} WHERE index_name = :index_name'),
        {'index_name': index_name},
    ).first() is not None


def _unmark_owned(index_name: str) -> None:
    op.get_bind().execute(
        sa.text(f'DELETE FROM {_OWNERSHIP_TABLE} WHERE index_name = :index_name'),
        {'index_name': index_name},
    )


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    _ensure_ownership_table()
    for index_name, table_name, columns in _INDEXES:
        if inspector.has_table(table_name) and not _has_index(table_name, index_name):
            op.create_index(index_name, table_name, columns)
            _mark_owned(index_name)


def downgrade() -> None:
    if not _has_ownership_table():
        # This revision may have been applied before ownership tracking was
        # added.  Without a marker, preserve every existing index rather than
        # risking removal of an object created by bootstrap or another deploy.
        return

    inspector = sa.inspect(op.get_bind())
    for index_name, table_name, _columns in _INDEXES:
        if (
            _was_owned(index_name)
            and inspector.has_table(table_name)
            and _has_index(table_name, index_name)
        ):
            op.drop_index(index_name, table_name=table_name)
            _unmark_owned(index_name)

    if not op.get_bind().execute(sa.text(f'SELECT 1 FROM {_OWNERSHIP_TABLE} LIMIT 1')).first():
        op.drop_table(_OWNERSHIP_TABLE)
