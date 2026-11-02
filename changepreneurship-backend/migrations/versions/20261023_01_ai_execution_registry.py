"""Payload-free AI execution identity, admission and observed local disposition."""
from alembic import op
import sqlalchemy as sa

revision = 'ai_execution_registry'
down_revision = 'automation_job_update_sequence'
branch_labels = None
depends_on = None


def upgrade():
    op.create_index('uq_credit_ledger_entry_id_user', 'credit_ledger_entry', ['id', 'user_id'], unique=True)
    op.create_table('ai_execution',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('user_id', sa.Integer, sa.ForeignKey('user.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('reservation_id', sa.Integer, nullable=False),
        sa.Column('request_fingerprint', sa.String(64), nullable=False),
        sa.Column('executor_incarnation', sa.String(36), nullable=False),
        sa.Column('executor_claim_hash', sa.String(64), nullable=False),
        sa.Column('admission_state', sa.String(16), nullable=False),
        sa.Column('local_state', sa.String(20), nullable=False),
        sa.Column('provider_outcome', sa.String(16), nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('admitted_at', sa.DateTime),
        sa.Column('stop_requested_at', sa.DateTime),
        sa.Column('local_exit_confirmed_at', sa.DateTime),
        sa.CheckConstraint("admission_state IN ('PREPARED','ADMITTED','DENIED')", name='ck_ai_execution_admission'),
        sa.CheckConstraint("local_state IN ('NOT_STARTED','RUNNING','UNKNOWN','EXIT_CONFIRMED')", name='ck_ai_execution_local'),
        sa.CheckConstraint("provider_outcome IN ('NOT_DISPATCHED','UNKNOWN','SUCCEEDED','REJECTED')", name='ck_ai_execution_provider'),
        sa.CheckConstraint("(admission_state = 'ADMITTED') = (admitted_at IS NOT NULL)", name='ck_ai_execution_admitted_time'),
        sa.CheckConstraint("(local_state = 'EXIT_CONFIRMED') = (local_exit_confirmed_at IS NOT NULL)", name='ck_ai_execution_exit_time'),
        sa.CheckConstraint("local_state != 'RUNNING' OR admission_state = 'ADMITTED'", name='ck_ai_execution_running_admitted'),
        sa.CheckConstraint("provider_outcome != 'NOT_DISPATCHED' OR admission_state != 'ADMITTED'", name='ck_ai_execution_dispatch_outcome'),
        sa.CheckConstraint("provider_outcome NOT IN ('SUCCEEDED','REJECTED') OR admission_state = 'ADMITTED'", name='ck_ai_execution_known_outcome'),
        sa.CheckConstraint('length(request_fingerprint) = 64 AND length(executor_claim_hash) = 64', name='ck_ai_execution_hash_lengths'),
        sa.UniqueConstraint('reservation_id', name='uq_ai_execution_reservation'),
        sa.ForeignKeyConstraint(['reservation_id', 'user_id'],
            ['credit_ledger_entry.id', 'credit_ledger_entry.user_id'],
            name='fk_ai_execution_reservation_owner', ondelete='RESTRICT'),
    )
    op.create_index('ix_ai_execution_user_id', 'ai_execution', ['user_id'])
    op.create_index('uq_ai_execution_pending_owner', 'ai_execution', ['user_id'], unique=True,
                    postgresql_where=sa.text('local_exit_confirmed_at IS NULL'),
                    sqlite_where=sa.text('local_exit_confirmed_at IS NULL'))


def downgrade():
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
        # Exclude concurrent execution/ledger writers before check-and-drop.
        # Timeout/deadlock aborts this transaction rather than losing evidence.
        op.execute(sa.text('LOCK TABLE credit_ledger_entry, ai_execution IN ACCESS EXCLUSIVE MODE'))
    pending = op.get_bind().execute(sa.text(
        "SELECT EXISTS (SELECT 1 FROM ai_execution e JOIN credit_ledger_entry l ON l.id = e.reservation_id "
        "WHERE e.local_exit_confirmed_at IS NULL OR e.provider_outcome = 'UNKNOWN' "
        "OR (l.status = 'CHARGED' AND l.description LIKE 'ai-insights-attempt:v1:%'))"
    )).scalar_one()
    if pending:
        raise RuntimeError('Cannot discard unresolved AI execution evidence')
    op.drop_index('uq_ai_execution_pending_owner', table_name='ai_execution')
    op.drop_index('ix_ai_execution_user_id', table_name='ai_execution')
    op.drop_table('ai_execution')
    op.drop_index('uq_credit_ledger_entry_id_user', table_name='credit_ledger_entry')
