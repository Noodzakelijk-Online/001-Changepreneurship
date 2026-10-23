"""Separate supervised outer HTTP lifetime from SDK and financial state."""
from alembic import op
import sqlalchemy as sa

revision = 'owner_http_operation'
down_revision = 'ai_execution_input_disposition'
branch_labels = None
depends_on = None

# Deliberate migration-local snapshot, independent of mutable application code.
GUARD = """
CREATE FUNCTION cp_owner_http_operation_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP='DELETE' THEN
    IF OLD.exit_confirmed_at IS NULL THEN
      RAISE EXCEPTION 'Unresolved outer operation cannot be deleted' USING ERRCODE='23514';
    END IF;
    RETURN OLD;
  END IF;
  IF ROW(NEW.id,NEW.request_incarnation,NEW.supervisor_incarnation,NEW.worker_incarnation,
         NEW.binding_claim_hash,NEW.exit_capability_hash,NEW.created_at)
     IS DISTINCT FROM
     ROW(OLD.id,OLD.request_incarnation,OLD.supervisor_incarnation,OLD.worker_incarnation,
         OLD.binding_claim_hash,OLD.exit_capability_hash,OLD.created_at) THEN
    RAISE EXCEPTION 'Outer operation identity is immutable' USING ERRCODE='23514';
  END IF;
  IF OLD.user_id IS NOT NULL AND ROW(NEW.user_id,NEW.bound_at)
       IS DISTINCT FROM ROW(OLD.user_id,OLD.bound_at) THEN
    RAISE EXCEPTION 'Outer operation owner is immutable' USING ERRCODE='23514';
  END IF;
  IF OLD.exit_confirmed_at IS NOT NULL AND NEW IS DISTINCT FROM OLD THEN
    RAISE EXCEPTION 'Outer operation completion is immutable' USING ERRCODE='23514';
  END IF;
  IF OLD.local_state='UNKNOWN' AND NEW.local_state NOT IN ('UNKNOWN','EXIT_CONFIRMED') THEN
    RAISE EXCEPTION 'Unknown outer operation cannot restart' USING ERRCODE='23514';
  END IF;
  IF OLD.user_id IS NULL AND NEW.user_id IS NOT NULL
       AND (OLD.local_state!='PREPARED' OR OLD.stop_requested_at IS NOT NULL) THEN
    RAISE EXCEPTION 'Outer operation binding is closed' USING ERRCODE='23514';
  END IF;
  IF OLD.stop_requested_at IS NOT NULL AND NEW.stop_requested_at IS DISTINCT FROM OLD.stop_requested_at THEN
    RAISE EXCEPTION 'Outer operation stop intent is immutable' USING ERRCODE='23514';
  END IF;
  RETURN NEW;
END $$
"""


def upgrade():
    op.create_table('owner_http_operation',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.Integer, sa.ForeignKey('user.id', ondelete='RESTRICT')),
        sa.Column('request_incarnation', sa.String(32), nullable=False),
        sa.Column('supervisor_incarnation', sa.String(36), nullable=False),
        sa.Column('worker_incarnation', sa.String(36), nullable=False),
        sa.Column('binding_claim_hash', sa.String(64), nullable=False),
        sa.Column('exit_capability_hash', sa.String(64), nullable=False),
        sa.Column('local_state', sa.String(20), nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('bound_at', sa.DateTime),
        sa.Column('stop_requested_at', sa.DateTime),
        sa.Column('exit_confirmed_at', sa.DateTime),
        sa.CheckConstraint("local_state IN ('PREPARED','RUNNING','UNKNOWN','EXIT_CONFIRMED')", name='ck_owner_http_state'),
        sa.CheckConstraint('(user_id IS NULL) = (bound_at IS NULL)', name='ck_owner_http_binding'),
        sa.CheckConstraint("local_state != 'RUNNING' OR user_id IS NOT NULL", name='ck_owner_http_running_bound'),
        sa.CheckConstraint("local_state != 'PREPARED' OR user_id IS NULL", name='ck_owner_http_prepared_unbound'),
        sa.CheckConstraint("(local_state = 'EXIT_CONFIRMED') = (exit_confirmed_at IS NOT NULL)", name='ck_owner_http_exit'),
        sa.CheckConstraint('length(binding_claim_hash)=64 AND length(exit_capability_hash)=64 AND binding_claim_hash!=exit_capability_hash', name='ck_owner_http_hashes'),
        sa.CheckConstraint('length(request_incarnation)=32 AND length(supervisor_incarnation)=36 AND length(worker_incarnation)=36', name='ck_owner_http_incarnations'),
        sa.UniqueConstraint('id', 'user_id', name='uq_owner_http_id_user'),
        sa.UniqueConstraint('worker_incarnation', name='uq_owner_http_worker'),
        sa.UniqueConstraint('request_incarnation', name='uq_owner_http_request'))
    op.create_index('ix_owner_http_operation_user_id', 'owner_http_operation', ['user_id'])
    op.create_index('uq_owner_http_pending_owner', 'owner_http_operation', ['user_id'], unique=True,
        postgresql_where=sa.text('exit_confirmed_at IS NULL'), sqlite_where=sa.text('exit_confirmed_at IS NULL'))
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text(GUARD))
        op.execute(sa.text('CREATE TRIGGER owner_http_operation_transition BEFORE UPDATE OR DELETE ON '
            'owner_http_operation FOR EACH ROW EXECUTE FUNCTION cp_owner_http_operation_guard()'))
    with op.batch_alter_table('ai_execution') as table:
        table.add_column(sa.Column('outer_operation_id', sa.String(36)))
        table.create_foreign_key('fk_ai_execution_outer_owner', 'owner_http_operation',
            ['outer_operation_id', 'user_id'], ['id', 'user_id'], ondelete='RESTRICT')


def downgrade():
    connection = op.get_bind()
    if connection.dialect.name == 'postgresql':
        op.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
        op.execute(sa.text('LOCK TABLE owner_http_operation, ai_execution IN ACCESS EXCLUSIVE MODE'))
    if connection.execute(sa.text('SELECT EXISTS (SELECT 1 FROM owner_http_operation '
            'WHERE exit_confirmed_at IS NULL)')).scalar_one():
        raise RuntimeError('Cannot discard unresolved outer HTTP execution evidence')
    with op.batch_alter_table('ai_execution') as table:
        table.drop_constraint('fk_ai_execution_outer_owner', type_='foreignkey')
        table.drop_column('outer_operation_id')
    op.drop_table('owner_http_operation')
    if connection.dialect.name == 'postgresql':
        op.execute(sa.text('DROP FUNCTION cp_owner_http_operation_guard()'))
