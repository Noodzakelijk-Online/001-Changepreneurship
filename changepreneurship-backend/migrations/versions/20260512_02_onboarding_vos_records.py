"""S3-1: Onboarding snapshot table + S4-1: VOS record tables

S3-1: OnboardingSnapshot — canonical first-session orientation record.
  Replaces localStorage-only onboarding completion flag with a real
  backend record that survives browser changes.

S4-1: VOS (Venture Operating System) minimal record tables.
  AssumptionRecord, ContactRecord, OutreachRecord, RiskRecord, DecisionRecord.
  Every record links to user, venture, phase, and source EvidenceLedgerEntry.

Revision ID: s31_s41_onboarding_vos
Revises: s24_evidence_action_link
Create Date: 2026-05-12
"""
from alembic import op
import sqlalchemy as sa


revision = 's31_s41_onboarding_vos'
down_revision = 's24_evidence_action_link'
branch_labels = None
depends_on = None


def _table_exists(name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(name)


def _column_exists(table: str, col: str) -> bool:
    if not _table_exists(table):
        return False
    return any(c['name'] == col for c in sa.inspect(op.get_bind()).get_columns(table))


def upgrade():
    # ── S3-1: onboarding_snapshot ────────────────────────────────────────────
    if not _table_exists('onboarding_snapshot'):
        op.create_table(
            'onboarding_snapshot',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('starting_point', sa.String(50), nullable=True),
            sa.Column('problem_statement', sa.Text(), nullable=True),
            sa.Column('target_user', sa.Text(), nullable=True),
            sa.Column('existing_evidence', sa.Text(), nullable=True),
            sa.Column('runway_months', sa.Text(), nullable=True),
            sa.Column('time_per_week', sa.Text(), nullable=True),
            sa.Column('venture_stage', sa.String(50), nullable=True),
            sa.Column('biggest_risk', sa.Text(), nullable=True),
            sa.Column('recommended_starting_phase', sa.Integer(), nullable=True),
            sa.Column('first_next_action', sa.Text(), nullable=True),
            sa.Column('do_not_do_yet', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('all_risks', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('raw_intake', sa.JSON(), nullable=False, server_default='{}'),
            sa.Column('completed', sa.Boolean(), nullable=False, server_default='false'),
            sa.Column('completed_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.UniqueConstraint('user_id', name='uq_onboarding_snapshot_user'),
        )

    # ── S4-1: assumption_record ───────────────────────────────────────────────
    if not _table_exists('assumption_record'):
        op.create_table(
            'assumption_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('assumption_text', sa.Text(), nullable=False),
            sa.Column('assumption_type', sa.String(50), nullable=False, server_default='BELIEF'),
            # BELIEF | HYPOTHESIS | TESTED | VALIDATED | INVALIDATED
            sa.Column('status', sa.String(30), nullable=False, server_default='UNTESTED'),
            sa.Column('evidence_ids', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── S4-1: contact_record ──────────────────────────────────────────────────
    if not _table_exists('contact_record'):
        op.create_table(
            'contact_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('name', sa.String(200), nullable=False),
            sa.Column('contact_type', sa.String(50), nullable=True),  # CUSTOMER | MENTOR | INVESTOR | PARTNER | ...
            sa.Column('email', sa.String(200), nullable=True),
            sa.Column('notes', sa.Text(), nullable=True),
            sa.Column('status', sa.String(30), nullable=False, server_default='ACTIVE'),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── S4-1: outreach_record ─────────────────────────────────────────────────
    if not _table_exists('outreach_record'):
        op.create_table(
            'outreach_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('contact_record_id', sa.Integer(), sa.ForeignKey('contact_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('channel', sa.String(50), nullable=True),  # EMAIL | LINKEDIN | PHONE | IN_PERSON | ...
            sa.Column('message_type', sa.String(50), nullable=True),  # VALIDATION_INTERVIEW | COLD_OUTREACH | ...
            sa.Column('status', sa.String(30), nullable=False, server_default='DRAFTED'),
            # DRAFTED | SENT | REPLIED_POSITIVE | REPLIED_NEGATIVE | NO_RESPONSE | MEETING_BOOKED
            sa.Column('sent_at', sa.DateTime(), nullable=True),
            sa.Column('replied_at', sa.DateTime(), nullable=True),
            sa.Column('outcome_type', sa.String(50), nullable=True),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('evidence_id', sa.Integer(), sa.ForeignKey('evidence_ledger_entry.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── S4-1: risk_record ─────────────────────────────────────────────────────
    if not _table_exists('risk_record'):
        op.create_table(
            'risk_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('risk_text', sa.Text(), nullable=False),
            sa.Column('risk_type', sa.String(50), nullable=True),  # MARKET | FOUNDER | RUNWAY | TECH | ...
            sa.Column('severity', sa.Integer(), nullable=False, server_default='3'),  # 1=low … 5=critical
            sa.Column('status', sa.String(30), nullable=False, server_default='OPEN'),
            # OPEN | MITIGATED | RESOLVED | ACCEPTED
            sa.Column('mitigation', sa.Text(), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )

    # ── S4-1: decision_record ─────────────────────────────────────────────────
    if not _table_exists('decision_record'):
        op.create_table(
            'decision_record',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
            sa.Column('venture_id', sa.Integer(), sa.ForeignKey('venture_record.id', ondelete='SET NULL'), nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('decision_text', sa.Text(), nullable=False),
            sa.Column('decision_type', sa.String(50), nullable=True),
            # PIVOT | CONTINUE | STOP | VALIDATE | INVALIDATE | APPROVE | REJECT
            sa.Column('status', sa.String(30), nullable=False, server_default='OPEN'),
            # OPEN | MADE | DEFERRED | REVERSED
            sa.Column('rationale', sa.Text(), nullable=True),
            sa.Column('evidence_ids', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('source_action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='SET NULL'), nullable=True),
            sa.Column('source_version', sa.String(100), nullable=True),
            sa.Column('decided_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
            sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.text('NOW()')),
        )


def downgrade():
    for table in ['decision_record', 'risk_record', 'outreach_record', 'contact_record',
                  'assumption_record', 'onboarding_snapshot']:
        if _table_exists(table):
            op.drop_table(table)
