"""Sprint E1 — Ecosystem schema additions

Adds all columns required to turn the platform into a living venture state ecosystem.

Changes:
  evidence_item         → collected_at, expires_after_days, stale_at, stale_reason
  venture_record        → deliverable_status, confidence_score, evidence_count_at_generation,
                           invalidated_at, invalidated_reason
  founder_readiness_profile → same deliverable columns
  market_validity_report    → same deliverable columns
  business_pillars_blueprint → same deliverable columns
  concept_test_result       → same deliverable columns
  venture_environment       → same deliverable columns
  prototype_test_result     → same deliverable columns
  user_action           → outcome_data, outcome_summary, venture_state_impact
  user                  → user_type, user_type_detected_at, user_type_confirmed

New tables:
  venture_state_snapshot   — cached computed venture state (upsert per user)
  phase_invalidation_log   — immutable audit trail for cross-phase invalidations
  evidence_ledger_entry    — structured evidence ledger (richer than EvidenceItem)

Revision ID: sprint_e1_ecosystem_schema
Revises: 20260513_01_sprint13
Create Date: 2026-05-14 00:00:00
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = 'sprint_e1_ecosystem_schema'
down_revision = '20260513_01_sprint13'
branch_labels = None
depends_on = None

# Deliverable status values: DRAFT | APPROVED | STALE | INVALIDATED
_DELIVERABLE_TABLES = [
    'venture_record',
    'founder_readiness_profile',
    'market_validity_report',
    'business_pillars_blueprint',
    'concept_test_result',
    'venture_environment',
    'prototype_test_result',
]


def _table_exists(table_name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table_name)


def _column_exists(table_name: str, column_name: str) -> bool:
    if not _table_exists(table_name):
        return False
    columns = sa.inspect(op.get_bind()).get_columns(table_name)
    return any(column['name'] == column_name for column in columns)


def _index_exists(table_name: str, index_name: str) -> bool:
    if not _table_exists(table_name):
        return False
    indexes = sa.inspect(op.get_bind()).get_indexes(table_name)
    return any(index['name'] == index_name for index in indexes)


def _add_column_if_missing(table_name: str, column: sa.Column) -> None:
    if _table_exists(table_name) and not _column_exists(table_name, column.name):
        op.add_column(table_name, column)


def _create_index_if_missing(index_name: str, table_name: str, columns: list[str]) -> None:
    if _table_exists(table_name) and not _index_exists(table_name, index_name):
        op.create_index(index_name, table_name, columns)


def _drop_column_if_exists(table_name: str, column_name: str) -> None:
    if _column_exists(table_name, column_name):
        op.drop_column(table_name, column_name)


def _drop_table_if_exists(table_name: str) -> None:
    if _table_exists(table_name):
        op.drop_table(table_name)


def upgrade() -> None:
    # ------------------------------------------------------------------
    # 1. evidence_item — freshness tracking
    # Legacy EvidenceItem is absent in ledger-only databases. Keep this
    # migration safe for both historical and truth-purged schemas.
    # ------------------------------------------------------------------
    _add_column_if_missing('evidence_item',
        sa.Column('collected_at', sa.Date(), nullable=True))
    _add_column_if_missing('evidence_item',
        sa.Column('expires_after_days', sa.Integer(), nullable=False,
                  server_default='180'))
    _add_column_if_missing('evidence_item',
        sa.Column('stale_at', sa.DateTime(), nullable=True))
    _add_column_if_missing('evidence_item',
        sa.Column('stale_reason', sa.String(200), nullable=True))

    # ------------------------------------------------------------------
    # 2. All 7 deliverable tables — status + confidence tracking
    # ------------------------------------------------------------------
    for table in _DELIVERABLE_TABLES:
        _add_column_if_missing(table,
            sa.Column('deliverable_status', sa.String(20), nullable=False,
                      server_default='DRAFT'))
        _add_column_if_missing(table,
            sa.Column('confidence_score', sa.Integer(), nullable=True))
        _add_column_if_missing(table,
            sa.Column('evidence_count_at_generation', sa.Integer(), nullable=True))
        _add_column_if_missing(table,
            sa.Column('invalidated_at', sa.DateTime(), nullable=True))
        _add_column_if_missing(table,
            sa.Column('invalidated_reason', sa.String(500), nullable=True))

    # ------------------------------------------------------------------
    # 3. user_action — outcome capture
    # ------------------------------------------------------------------
    _add_column_if_missing('user_action',
        sa.Column('outcome_data', sa.JSON(), nullable=True))
    _add_column_if_missing('user_action',
        sa.Column('outcome_summary', sa.Text(), nullable=True))
    _add_column_if_missing('user_action',
        sa.Column('venture_state_impact', sa.String(100), nullable=True))

    # ------------------------------------------------------------------
    # 4. user — durable user type for adaptive routing
    # ------------------------------------------------------------------
    _add_column_if_missing('user',
        sa.Column('user_type', sa.String(50), nullable=True))
    _add_column_if_missing('user',
        sa.Column('user_type_detected_at', sa.DateTime(), nullable=True))
    _add_column_if_missing('user',
        sa.Column('user_type_confirmed', sa.Boolean(), nullable=False,
                  server_default='false'))

    # ------------------------------------------------------------------
    # 5. New table: venture_state_snapshot
    #    One row per user. Upserted every time VentureStateService recomputes.
    # ------------------------------------------------------------------
    if not _table_exists('venture_state_snapshot'):
        op.create_table(
            'venture_state_snapshot',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(),
                      sa.ForeignKey('user.id', ondelete='CASCADE'),
                      nullable=False, unique=True),
            sa.Column('venture_id', sa.Integer(),
                      sa.ForeignKey('venture_record.id', ondelete='SET NULL'),
                      nullable=True),
            # Full serialised state
            sa.Column('snapshot_data', sa.JSON(), nullable=False, server_default='{}'),
            # Structured sub-fields for fast querying
            sa.Column('blockers', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('stale_items', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('invalidated_items', sa.JSON(), nullable=False, server_default='[]'),
            sa.Column('next_action', sa.JSON(), nullable=True),
            sa.Column('computed_at', sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(
        'ix_venture_state_snapshot_user_id',
        'venture_state_snapshot', ['user_id'])

    # ------------------------------------------------------------------
    # 6. New table: phase_invalidation_log
    #    Immutable audit trail. Never updated — only inserted.
    # ------------------------------------------------------------------
    if not _table_exists('phase_invalidation_log'):
        op.create_table(
            'phase_invalidation_log',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(),
                      sa.ForeignKey('user.id', ondelete='CASCADE'),
                      nullable=False),
            sa.Column('venture_id', sa.Integer(),
                      sa.ForeignKey('venture_record.id', ondelete='SET NULL'),
                      nullable=True),
            sa.Column('source_phase', sa.Integer(), nullable=False),
            sa.Column('target_phase', sa.Integer(), nullable=False),
            sa.Column('target_table', sa.String(80), nullable=True),
            sa.Column('reason', sa.Text(), nullable=False),
            sa.Column('invalidated_at', sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(
        'ix_phase_invalidation_log_user_id',
        'phase_invalidation_log', ['user_id'])

    # ------------------------------------------------------------------
    # 7. New table: evidence_ledger_entry
    #    Richer than EvidenceItem — tracks external validation, decision impact,
    #    freshness, phase association, and source URL.
    # ------------------------------------------------------------------
    if not _table_exists('evidence_ledger_entry'):
        op.create_table(
            'evidence_ledger_entry',
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('user_id', sa.Integer(),
                      sa.ForeignKey('user.id', ondelete='CASCADE'),
                      nullable=False),
            sa.Column('venture_id', sa.Integer(),
                      sa.ForeignKey('venture_record.id', ondelete='SET NULL'),
                      nullable=True),
            sa.Column('phase', sa.Integer(), nullable=True),
            sa.Column('evidence_type', sa.String(50), nullable=False),
            sa.Column('strength', sa.String(20), nullable=False,
                      server_default='BELIEF'),
            sa.Column('description', sa.Text(), nullable=False),
            sa.Column('source_url', sa.Text(), nullable=True),
            sa.Column('collected_at', sa.Date(), nullable=True),
            sa.Column('externally_validated', sa.Boolean(), nullable=False,
                      server_default='false'),
            sa.Column('validated_by', sa.String(200), nullable=True),
            sa.Column('changes_decision', sa.Boolean(), nullable=True),
            sa.Column('decision_impact_note', sa.Text(), nullable=True),
            sa.Column('stale_at', sa.DateTime(), nullable=True),
            sa.Column('created_at', sa.DateTime(), nullable=False),
        )
    _create_index_if_missing(
        'ix_evidence_ledger_entry_user_id',
        'evidence_ledger_entry', ['user_id'])
    _create_index_if_missing(
        'ix_evidence_ledger_entry_venture_phase',
        'evidence_ledger_entry', ['venture_id', 'phase'])


def downgrade() -> None:
    # Drop new tables
    _drop_table_if_exists('evidence_ledger_entry')
    _drop_table_if_exists('phase_invalidation_log')
    _drop_table_if_exists('venture_state_snapshot')

    # Remove user columns
    _drop_column_if_exists('user', 'user_type_confirmed')
    _drop_column_if_exists('user', 'user_type_detected_at')
    _drop_column_if_exists('user', 'user_type')

    # Remove user_action columns
    _drop_column_if_exists('user_action', 'venture_state_impact')
    _drop_column_if_exists('user_action', 'outcome_summary')
    _drop_column_if_exists('user_action', 'outcome_data')

    # Remove deliverable columns
    for table in reversed(_DELIVERABLE_TABLES):
        _drop_column_if_exists(table, 'invalidated_reason')
        _drop_column_if_exists(table, 'invalidated_at')
        _drop_column_if_exists(table, 'evidence_count_at_generation')
        _drop_column_if_exists(table, 'confidence_score')
        _drop_column_if_exists(table, 'deliverable_status')

    # Remove evidence_item columns
    _drop_column_if_exists('evidence_item', 'stale_reason')
    _drop_column_if_exists('evidence_item', 'stale_at')
    _drop_column_if_exists('evidence_item', 'expires_after_days')
    _drop_column_if_exists('evidence_item', 'collected_at')
