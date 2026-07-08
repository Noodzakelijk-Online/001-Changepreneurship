"""P1-1: Add extended VOS record tables

Adds 7 new VOS record types:
  RelationshipRecord, TaskRecord, DocumentRecord, MetricRecord,
  IntegrationRecord, ApprovalRecord, VersionRecord.

These complete the VOS beyond v0_partial.

Revision ID: p11_vos_extended_records
Revises: s31_s41_onboarding_vos
Create Date: 2026-05-13
"""
from alembic import op
import sqlalchemy as sa


revision = 'p11_vos_extended_records'
down_revision = 's31_s41_onboarding_vos'
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def upgrade():
    # ── relationship_record ───────────────────────────────────────────────────
    if not _table_exists('relationship_record'):
        op.create_table(
            'relationship_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('contact_record_id', sa.Integer(), sa.ForeignKey('contact_record.id', ondelete='SET NULL'), nullable=True),
            # CUSTOMER | MENTOR | INVESTOR | PARTNER | CHAMPION
            sa.Column('relationship_type', sa.String(50), nullable=True),
            sa.Column('strength', sa.Integer(), nullable=False, server_default='3'),   # 1=weak … 5=strong
            sa.Column('status', sa.String(30), nullable=False, server_default='ACTIVE'),
            # ACTIVE | COLD | DORMANT | CLOSED
            sa.Column('last_interaction_at', sa.DateTime(), nullable=True),
            sa.Column('next_follow_up_at', sa.DateTime(), nullable=True),
            sa.Column('notes', sa.Text(), nullable=True),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── task_record ───────────────────────────────────────────────────────────
    if not _table_exists('task_record'):
        op.create_table(
            'task_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            # ACTION | MANUAL_EXECUTION | FOLLOW_UP | REVIEW
            sa.Column('task_type', sa.String(50), nullable=True),
            sa.Column('title', sa.String(300), nullable=False),
            sa.Column('description', sa.Text(), nullable=True),
            sa.Column('priority', sa.Integer(), nullable=False, server_default='3'),   # 1=low … 5=critical
            sa.Column('status', sa.String(30), nullable=False, server_default='PROPOSED'),
            # PROPOSED | APPROVED | IN_PROGRESS | COMPLETED | BLOCKED | CANCELLED
            sa.Column('due_at', sa.DateTime(), nullable=True),
            sa.Column('completed_at', sa.DateTime(), nullable=True),
            sa.Column('blocked_reason', sa.Text(), nullable=True),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── document_record ───────────────────────────────────────────────────────
    if not _table_exists('document_record'):
        op.create_table(
            'document_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            # DELIVERABLE | EXPORT | REPORT | TEMPLATE
            sa.Column('document_type', sa.String(50), nullable=True),
            sa.Column('title', sa.String(300), nullable=False),
            sa.Column('status', sa.String(30), nullable=False, server_default='DRAFT'),
            # DRAFT | GENERATED | APPROVED | STALE | REJECTED
            sa.Column('source_ids', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('evidence_ids', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('approved_at', sa.DateTime(), nullable=True),
            sa.Column('external_ready', sa.Boolean(), nullable=False, server_default='false'),
            sa.Column('stale_reason', sa.Text(), nullable=True),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── metric_record ─────────────────────────────────────────────────────────
    if not _table_exists('metric_record'):
        op.create_table(
            'metric_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('metric_type', sa.String(100), nullable=False),
            sa.Column('metric_value', sa.Float(), nullable=False, server_default='0.0'),
            sa.Column('cohort_key', sa.String(100), nullable=True),
            sa.Column('event_source', sa.String(100), nullable=True),
            sa.Column('recorded_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('status', sa.String(30), nullable=False, server_default='RECORDED'),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── integration_record ────────────────────────────────────────────────────
    if not _table_exists('integration_record'):
        op.create_table(
            'integration_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('platform', sa.String(100), nullable=False),
            sa.Column('connection_id', sa.Integer(), nullable=True),
            sa.Column('capability', sa.String(100), nullable=True),
            # READ_ONLY | READ_WRITE | FULL
            sa.Column('permission_level', sa.String(50), nullable=True),
            sa.Column('connection_status', sa.String(30), nullable=False, server_default='CONNECTED'),
            # CONNECTED | ACTIVE | INACTIVE | REVOKED | ERROR
            sa.Column('status', sa.String(30), nullable=False, server_default='ACTIVE'),
            sa.Column('last_used_at', sa.DateTime(), nullable=True),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── approval_record ───────────────────────────────────────────────────────
    if not _table_exists('approval_record'):
        op.create_table(
            'approval_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            # ACTION | DELIVERABLE | PHASE_UNLOCK | EXTERNAL
            sa.Column('approval_type', sa.String(50), nullable=True),
            sa.Column('target_type', sa.String(50), nullable=True),
            sa.Column('target_id', sa.Integer(), nullable=True),
            sa.Column('approved_by_user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='SET NULL'), nullable=True),
            sa.Column('status', sa.String(30), nullable=False, server_default='PENDING'),
            # PENDING | APPROVED | REJECTED | REVOKED
            sa.Column('approval_note', sa.Text(), nullable=True),
            sa.Column('approved_at', sa.DateTime(), nullable=True),
            sa.Column('revoked_at', sa.DateTime(), nullable=True),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── version_record ────────────────────────────────────────────────────────
    if not _table_exists('version_record'):
        op.create_table(
            'version_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            # venture_state | action | deliverable | document
            sa.Column('target_type', sa.String(50), nullable=True),
            sa.Column('target_id', sa.Integer(), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=False),
            sa.Column('previous_source_version', sa.String(100), nullable=True),
            sa.Column('change_reason', sa.Text(), nullable=True),
            sa.Column('stale_targets', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('status', sa.String(30), nullable=False, server_default='RECORDED'),
            # RECORDED | ACKNOWLEDGED | SUPERSEDED
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )


def downgrade():
    for table in [
        'version_record', 'approval_record', 'integration_record',
        'metric_record', 'document_record', 'task_record', 'relationship_record',
    ]:
        if _table_exists(table):
            op.drop_table(table)
