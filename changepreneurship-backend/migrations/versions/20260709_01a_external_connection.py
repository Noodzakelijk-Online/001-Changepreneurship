"""Create the external connection table used by SMTP delivery.

Revision ID: 20260724_01_external_connection
Revises: current_record_invariants
Create Date: 2026-07-24 00:00:01
"""
from alembic import op
import sqlalchemy as sa


revision = '20260724_01_external_connection'
down_revision = 'current_record_invariants'
branch_labels = None
depends_on = None

_OWNERSHIP_TABLE = 'migration_external_connection_owner'
# A row-level marker survives process restarts so downgrade can distinguish
# the table created here from a compatibility table supplied by an older
# deployment.
_OWNERSHIP_TABLE_MARKER = '__owned_by_20260724_01_external_connection__'


def _has_table(table_name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table_name)


def _has_column(table_name: str, column_name: str) -> bool:
    return _has_table(table_name) and any(
        column['name'] == column_name
        for column in sa.inspect(op.get_bind()).get_columns(table_name)
    )


def _has_index(table_name: str, index_name: str) -> bool:
    return _has_table(table_name) and any(
        index['name'] == index_name
        for index in sa.inspect(op.get_bind()).get_indexes(table_name)
    )


def _ownership_table_clause():
    return sa.table(
        _OWNERSHIP_TABLE,
        sa.column('object_name', sa.String(120)),
    )


def _ownership_table_columns() -> set[str]:
    if not _has_table(_OWNERSHIP_TABLE):
        return set()
    return {
        column['name']
        for column in sa.inspect(op.get_bind()).get_columns(_OWNERSHIP_TABLE)
    }


def _ensure_ownership_table() -> None:
    if not _has_table(_OWNERSHIP_TABLE):
        op.create_table(
            _OWNERSHIP_TABLE,
            sa.Column('object_name', sa.String(120), primary_key=True),
        )
        op.get_bind().execute(
            sa.text(
                f'INSERT INTO {_OWNERSHIP_TABLE} (object_name) VALUES (:object_name)'
            ),
            {'object_name': _OWNERSHIP_TABLE_MARKER},
        )
    elif not _has_column(_OWNERSHIP_TABLE, 'object_name'):
        # Compatibility with an earlier unreleased draft that used an id-only
        # marker table. Existing rows remain harmless and new ownership rows
        # are still recorded by name. The added column is cleaned up during
        # downgrade when all non-null names are owned by this revision; it is
        # deliberately not recorded as another row because legacy id-only rows
        # must keep their original next-id sequence.
        op.add_column(_OWNERSHIP_TABLE, sa.Column('object_name', sa.String(120), nullable=True))


def _record_owned(object_name: str) -> None:
    _ensure_ownership_table()
    bind = op.get_bind()
    ownership_table = _ownership_table_clause()
    exists = bind.execute(
        sa.select(sa.literal(1)).select_from(ownership_table)
        .where(ownership_table.c.object_name == object_name)
        .limit(1)
    ).first()
    if not exists:
        # Older deployments used an ``id`` primary key without a generated
        # default.  Supply a deterministic next id instead of relying on an
        # implicit sequence/autoincrement that may not exist on that table.
        if 'id' in _ownership_table_columns():
            next_id = bind.execute(
                sa.text(
                    f'SELECT COALESCE(MAX(id), 0) + 1 FROM {_OWNERSHIP_TABLE}'
                )
            ).scalar_one()
            bind.execute(
                sa.text(
                    f'INSERT INTO {_OWNERSHIP_TABLE} (id, object_name) '
                    'VALUES (:id, :object_name)'
                ),
                {'id': next_id, 'object_name': object_name},
            )
        else:
            bind.execute(
                ownership_table.insert().values(object_name=object_name)
            )


def _owned_objects() -> set[str]:
    if not _has_table(_OWNERSHIP_TABLE) or not _has_column(_OWNERSHIP_TABLE, 'object_name'):
        return set()
    return {
        row[0]
        for row in op.get_bind().execute(
            sa.text(
                f'SELECT object_name FROM {_OWNERSHIP_TABLE} '
                'WHERE object_name IS NOT NULL AND object_name != :marker'
            ),
            {'marker': _OWNERSHIP_TABLE_MARKER},
        )
    }


def _ownership_table_is_revision_owned() -> bool:
    if not _has_table(_OWNERSHIP_TABLE) or not _has_column(_OWNERSHIP_TABLE, 'object_name'):
        return False
    return op.get_bind().execute(
        sa.text(
            f'SELECT 1 FROM {_OWNERSHIP_TABLE} '
            'WHERE object_name = :marker LIMIT 1'
        ),
        {'marker': _OWNERSHIP_TABLE_MARKER},
    ).first() is not None


def _legacy_object_name_column_is_revision_owned(owned: set[str]) -> bool:
    """Return whether a legacy ownership table's name column is ours.

    Older deployments supplied an id-only ownership table. Once this
    revision adds ``object_name``, the only durable evidence available is the
    names written by this revision. Keep the column when an unknown
    non-null name exists; otherwise it is safe to remove the migration rows
    and restore the original id-only shape on downgrade.
    """
    if not owned or not _has_column(_OWNERSHIP_TABLE, 'object_name'):
        return False
    bind = op.get_bind()
    unknown = bind.execute(
        sa.text(
            f'SELECT 1 FROM {_OWNERSHIP_TABLE} '
            'WHERE object_name IS NOT NULL '
            'AND object_name NOT IN ('
            + ', '.join(f':owned_{index}' for index in range(len(owned)))
            + ') LIMIT 1'
        ),
        {f'owned_{index}': object_name for index, object_name in enumerate(owned)},
    ).first()
    return unknown is None


def _create_external_connection() -> None:
    op.create_table(
        'external_connection',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('platform', sa.String(40), nullable=False),
        sa.Column('connection_status', sa.String(20), nullable=False),
        sa.Column('encrypted_access_token', sa.Text(), nullable=True),
        sa.Column('encrypted_refresh_token', sa.Text(), nullable=True),
        sa.Column('scope', sa.Text(), nullable=True),
        sa.Column('permission_level', sa.String(20), nullable=False),
        sa.Column('external_account_email', sa.String(255), nullable=True),
        sa.Column('external_account_id', sa.String(255), nullable=True),
        sa.Column('external_display_name', sa.String(255), nullable=True),
        sa.Column('connected_at', sa.DateTime(), nullable=True),
        sa.Column('expires_at', sa.DateTime(), nullable=True),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('last_used_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('smtp_host', sa.String(255), nullable=True),
        sa.Column('smtp_port', sa.Integer(), nullable=True),
        sa.Column('smtp_username', sa.String(255), nullable=True),
    )
    op.create_index('ix_external_connection_user_id', 'external_connection', ['user_id'])


def upgrade():
    if _has_table('external_connection'):
        # Existing databases may have the table from db.create_all() or an
        # earlier deployment. Add only fields that are genuinely missing.
        for column_name, column in (
            ('smtp_host', sa.Column('smtp_host', sa.String(255), nullable=True)),
            ('smtp_port', sa.Column('smtp_port', sa.Integer(), nullable=True)),
            ('smtp_username', sa.Column('smtp_username', sa.String(255), nullable=True)),
        ):
            if not _has_column('external_connection', column_name):
                op.add_column('external_connection', column)
                _record_owned(f'external_connection.column:{column_name}')
        if not _has_index('external_connection', 'ix_external_connection_user_id'):
            op.create_index('ix_external_connection_user_id', 'external_connection', ['user_id'])
            _record_owned('external_connection.index:ix_external_connection_user_id')
    else:
        _create_external_connection()
        _record_owned('external_connection.table')
        _record_owned('external_connection.index:ix_external_connection_user_id')

    if not _has_table('email_send_log'):
        op.create_table(
            'email_send_log',
            sa.Column('id', sa.Integer(), nullable=False),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), nullable=True),
            sa.Column('action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='CASCADE'), nullable=False),
            sa.Column('connection_id', sa.Integer(), sa.ForeignKey('external_connection.id', ondelete='SET NULL'), nullable=True),
            sa.Column('recipient_email', sa.String(255), nullable=False),
            sa.Column('subject', sa.String(255), nullable=True),
            sa.Column('content_hash', sa.String(64), nullable=False),
            sa.Column('status', sa.String(20), nullable=False, server_default='PENDING'),
            sa.Column('smtp_response', sa.String(500), nullable=True),
            sa.Column('sent_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
            sa.PrimaryKeyConstraint('id'),
        )
        _record_owned('email_send_log.table')
    if not _has_index('email_send_log', 'ix_email_send_log_user_id'):
        op.create_index('ix_email_send_log_user_id', 'email_send_log', ['user_id'])
        _record_owned('email_send_log.index:ix_email_send_log_user_id')
    if not _has_index('email_send_log', 'ix_email_send_log_action_id'):
        op.create_index('ix_email_send_log_action_id', 'email_send_log', ['action_id'])
        _record_owned('email_send_log.index:ix_email_send_log_action_id')


def downgrade():
    if not _has_table(_OWNERSHIP_TABLE):
        return
    owned = _owned_objects()
    if 'email_send_log.index:ix_email_send_log_action_id' in owned and _has_index('email_send_log', 'ix_email_send_log_action_id'):
        op.drop_index('ix_email_send_log_action_id', table_name='email_send_log')
    if 'email_send_log.index:ix_email_send_log_user_id' in owned and _has_index('email_send_log', 'ix_email_send_log_user_id'):
        op.drop_index('ix_email_send_log_user_id', table_name='email_send_log')
    if 'external_connection.index:ix_external_connection_user_id' in owned and _has_index('external_connection', 'ix_external_connection_user_id'):
        op.drop_index('ix_external_connection_user_id', table_name='external_connection')
    if 'email_send_log.table' in owned and _has_table('email_send_log'):
        op.drop_table('email_send_log')
    if _has_table('external_connection'):
        for column_name in ('smtp_username', 'smtp_port', 'smtp_host'):
            if f'external_connection.column:{column_name}' in owned and _has_column('external_connection', column_name):
                op.drop_column('external_connection', column_name)
    if 'external_connection.table' in owned and _has_table('external_connection'):
        op.drop_table('external_connection')
    legacy_object_name_column = (
        not _ownership_table_is_revision_owned()
        and _legacy_object_name_column_is_revision_owned(owned)
    )
    if (
        (f'{_OWNERSHIP_TABLE}.column:object_name' in owned or legacy_object_name_column)
        and _has_column(_OWNERSHIP_TABLE, 'object_name')
    ):
        # Remove rows created by this revision before SQLite rebuilds the
        # legacy table without object_name. The pre-existing id-only rows stay.
        for object_name in owned:
            op.get_bind().execute(
                sa.text(
                    f'DELETE FROM {_OWNERSHIP_TABLE} '
                    'WHERE object_name = :object_name'
                ),
                {'object_name': object_name},
            )
        op.drop_column(_OWNERSHIP_TABLE, 'object_name')
    if _ownership_table_is_revision_owned():
        op.drop_table(_OWNERSHIP_TABLE)
