"""Sprint 1 — Execution Spine: canonical action lifecycle columns

Adds fields required for the venture-state-driven action execution loop:
  user_action:
    - title               (human label for the action)
    - phase_id            (which phase this action targets)
    - source              (always 'venture_state' for canonical actions)
    - source_version      (VentureState inputs_hash when action was created)
    - is_stale            (True when source_version changed before approval)
    - outcome_type        (SENT/REPLIED_POSITIVE/NO_RESPONSE/etc.)
    - execution_started_at
    - execution_finished_at
    - executor_type       (VALIDATION_INTERVIEW / MOCK / etc.)
    - execution_is_mock   (True when execution is simulated)

Revision ID: sprint1_execution_spine
Revises: sprint_e1_ecosystem_schema
Create Date: 2026-05-10 00:00:00
"""
from alembic import op
import sqlalchemy as sa

revision = 'sprint1_execution_spine'
down_revision = 'sprint_e1_ecosystem_schema'
branch_labels = None
depends_on = None


def _table_exists(table_name: str) -> bool:
    return sa.inspect(op.get_bind()).has_table(table_name)


def _column_exists(table_name: str, column_name: str) -> bool:
    if not _table_exists(table_name):
        return False
    columns = sa.inspect(op.get_bind()).get_columns(table_name)
    return any(col['name'] == column_name for col in columns)


def _add_if_missing(table_name: str, column: sa.Column) -> None:
    if _table_exists(table_name) and not _column_exists(table_name, column.name):
        op.add_column(table_name, column)


def upgrade() -> None:
    # ── user_action: canonical venture-state provenance ────────────────────────
    _add_if_missing('user_action',
        sa.Column('title', sa.String(200), nullable=True))
    _add_if_missing('user_action',
        sa.Column('phase_id', sa.String(80), nullable=True))
    _add_if_missing('user_action',
        sa.Column('source', sa.String(40), nullable=True, server_default='venture_state'))
    _add_if_missing('user_action',
        sa.Column('source_version', sa.String(64), nullable=True))
    _add_if_missing('user_action',
        sa.Column('is_stale', sa.Boolean(), nullable=False, server_default='false'))

    # ── user_action: canonical outcome type (vocabulary) ───────────────────────
    _add_if_missing('user_action',
        sa.Column('outcome_type', sa.String(60), nullable=True))

    # ── user_action: execution audit columns ───────────────────────────────────
    _add_if_missing('user_action',
        sa.Column('execution_started_at', sa.DateTime(), nullable=True))
    _add_if_missing('user_action',
        sa.Column('execution_finished_at', sa.DateTime(), nullable=True))
    _add_if_missing('user_action',
        sa.Column('executor_type', sa.String(80), nullable=True))
    _add_if_missing('user_action',
        sa.Column('execution_is_mock', sa.Boolean(), nullable=False, server_default='false'))


def downgrade() -> None:
    for col in [
        'title', 'phase_id', 'source', 'source_version', 'is_stale',
        'outcome_type', 'execution_started_at', 'execution_finished_at',
        'executor_type', 'execution_is_mock',
    ]:
        if _column_exists('user_action', col):
            op.drop_column('user_action', col)
