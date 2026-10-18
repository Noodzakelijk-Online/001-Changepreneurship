"""Enforce one component per owner and venture, including the default scope.

Requires maintenance mode: stop all application writers before upgrading.
Existing duplicates abort the migration without deleting or choosing records.
"""
from alembic import op
import sqlalchemy as sa

revision = 'component_identity'
down_revision = 'exact_credit_reversals'
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    if connection.dialect.name not in ('sqlite', 'postgresql'):
        raise RuntimeError('Component identity migration requires SQLite or PostgreSQL')
    if connection.dialect.name == 'postgresql':
        connection.execute(sa.text('LOCK TABLE venture_component_record IN ACCESS EXCLUSIVE MODE'))
    else:
        # Take a SQLite write lock before preflight; no values are modified.
        connection.execute(sa.text('UPDATE venture_component_record SET id = id WHERE 0'))
    duplicates = connection.execute(sa.text(
        'SELECT user_id, venture_id, component_id, COUNT(*) AS record_count '
        'FROM venture_component_record GROUP BY user_id, venture_id, component_id '
        'HAVING COUNT(*) > 1 LIMIT 1')).first()
    if duplicates is not None:
        raise RuntimeError('Duplicate component identities found. Preserve and reconcile all records before retrying; no rows were removed.')
    op.create_index('uq_component_default_scope', 'venture_component_record', ['user_id', 'component_id'],
                    unique=True, sqlite_where=sa.text('venture_id IS NULL'), postgresql_where=sa.text('venture_id IS NULL'))
    op.create_index('uq_component_venture_scope', 'venture_component_record', ['user_id', 'venture_id', 'component_id'],
                    unique=True, sqlite_where=sa.text('venture_id IS NOT NULL'), postgresql_where=sa.text('venture_id IS NOT NULL'))


def downgrade():
    op.drop_index('uq_component_venture_scope', table_name='venture_component_record')
    op.drop_index('uq_component_default_scope', table_name='venture_component_record')
