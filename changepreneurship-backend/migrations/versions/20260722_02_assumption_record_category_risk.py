"""add category/risk_level to assumption_record

src.models.mvp_logic.AssumptionRecord and src.models.vos_records.AssumptionRecord
both mapped the same 'assumption_record' table with incompatible schemas. The
vos_records version is the one the live app and frontend AssumptionTrackerPage
actually use; the mvp_logic side is being retired in favor of it. These two
columns are the only fields the mvp_logic side needed that vos_records didn't
already have (its unused linked_evidence_id FK is dropped, not carried over).

Revision ID: assumption_record_category_risk
Revises: 20260720_06_stripe_credit_replenishment
"""
from alembic import op
import sqlalchemy as sa


revision = 'assumption_record_category_risk'
down_revision = '20260720_06_stripe_credit_replenishment'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('assumption_record', sa.Column('category', sa.String(length=80), nullable=True))
    op.add_column('assumption_record', sa.Column('risk_level', sa.String(length=40), nullable=True))


def downgrade() -> None:
    op.drop_column('assumption_record', 'risk_level')
    op.drop_column('assumption_record', 'category')
