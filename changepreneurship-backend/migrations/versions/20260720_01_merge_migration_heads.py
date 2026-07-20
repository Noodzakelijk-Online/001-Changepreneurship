"""Merge the MVP infrastructure and production-schema migration branches.

Revision ID: 20260720_01_merge_heads
Revises: 20260709_02_smtp_email_log, add_mvp_infra_logic
Create Date: 2026-07-20
"""
revision = '20260720_01_merge_heads'
down_revision = ('20260709_02_smtp_email_log', 'add_mvp_infra_logic')
branch_labels = None
depends_on = None


def upgrade():
    """Merge marker only; both schema branches have already run."""


def downgrade():
    """Merge marker only; branch schema downgrades remain independent."""
