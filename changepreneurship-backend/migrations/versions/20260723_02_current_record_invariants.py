"""Enforce one current canonical record per founder.

Revision ID: current_record_invariants
Revises: owner_history_indexes
"""
from alembic import op
import sqlalchemy as sa


revision = 'current_record_invariants'
down_revision = 'owner_history_indexes'
branch_labels = None
depends_on = None


_INDEXES = (
    ('uq_venture_record_user_active', 'venture_record', 'is_active'),
    ('uq_founder_readiness_profile_user_latest', 'founder_readiness_profile', 'is_latest'),
)
_OWNERSHIP_TABLE = '_current_record_index_ownership'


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


def _keep_latest_current(table_name: str, column_name: str) -> None:
    op.execute(sa.text(f'''\
        UPDATE {table_name}
        SET {column_name} = FALSE
        WHERE {column_name} IS TRUE
          AND id NOT IN (
              SELECT current_id FROM (
                  SELECT MAX(id) AS current_id
                  FROM {table_name}
                  WHERE {column_name} IS TRUE
                  GROUP BY user_id
              ) AS current_rows
          )
    '''))


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    _ensure_ownership_table()
    for index_name, table_name, column_name in _INDEXES:
        if not inspector.has_table(table_name):
            # Some historical migration chains never created the canonical
            # model tables; let those upgrades complete and let the supported
            # bootstrap/db.create_all() create their model-owned indexes.
            continue
        _keep_latest_current(table_name, column_name)
        if not _has_index(table_name, index_name):
            op.create_index(
                index_name, table_name, ['user_id'], unique=True,
                sqlite_where=sa.text(f'{column_name} = 1'),
                postgresql_where=sa.text(column_name),
            )
            _mark_owned(index_name)


def downgrade() -> None:
    if not _has_ownership_table():
        # Older applications ran this revision without ownership markers.  In
        # that case leave matching indexes in place; they may have come from
        # db.create_all() or a previous deployment and are still enforcing a
        # data invariant.
        return

    inspector = sa.inspect(op.get_bind())
    for index_name, table_name, _ in _INDEXES:
        if (
            _was_owned(index_name)
            and inspector.has_table(table_name)
            and _has_index(table_name, index_name)
        ):
            op.drop_index(index_name, table_name=table_name)
            _unmark_owned(index_name)

    if not op.get_bind().execute(sa.text(f'SELECT 1 FROM {_OWNERSHIP_TABLE} LIMIT 1')).first():
        op.drop_table(_OWNERSHIP_TABLE)
