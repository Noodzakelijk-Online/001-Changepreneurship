"""Admission permission is distinct from proven pre-input local termination."""
from alembic import op
import sqlalchemy as sa

revision = 'ai_execution_input_disposition'
down_revision = 'ai_execution_registry'
branch_labels = None
depends_on = None

OLD = "provider_outcome != 'NOT_DISPATCHED' OR admission_state != 'ADMITTED'"
NEW = OLD + ' OR local_exit_confirmed_at IS NOT NULL'


def _replace(expression):
    with op.batch_alter_table('ai_execution') as table:
        table.drop_constraint('ck_ai_execution_dispatch_outcome', type_='check')
        table.create_check_constraint('ck_ai_execution_dispatch_outcome', expression)


def upgrade():
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
    _replace(NEW)


def downgrade():
    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
        op.execute(sa.text('LOCK TABLE ai_execution IN ACCESS EXCLUSIVE MODE'))
    incompatible = connection.execute(sa.text("SELECT EXISTS (SELECT 1 FROM ai_execution "
        "WHERE admission_state='ADMITTED' AND provider_outcome='NOT_DISPATCHED')")).scalar_one()
    if incompatible:
        raise RuntimeError('Cannot misrepresent confirmed pre-input AI termination')
    _replace(OLD)
