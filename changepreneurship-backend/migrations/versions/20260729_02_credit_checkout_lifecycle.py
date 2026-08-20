"""Persist one-time credit Checkout lifecycle before Stripe is contacted.

Revision ID: credit_checkout_lifecycle
Revises: founder_profile_version_integrity
"""

from alembic import op
import sqlalchemy as sa


revision = "credit_checkout_lifecycle"
down_revision = "founder_profile_version_integrity"
branch_labels = None
depends_on = None


_TABLE = "credit_checkout_intent"
_INDEX = "ix_credit_checkout_intent_user_status"


def upgrade():
    if sa.inspect(op.get_bind()).has_table(_TABLE):
        return
    op.create_table(
        _TABLE,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("checkout_key", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
            server_default="eur",
        ),
        sa.Column(
            "status",
            sa.String(length=32),
            nullable=False,
            server_default="CREATING",
        ),
        sa.Column(
            "provider_session_id",
            sa.String(length=255),
            nullable=True,
        ),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "credits > 0",
            name="ck_credit_checkout_intent_positive_credits",
        ),
        sa.CheckConstraint(
            "amount_cents > 0",
            name="ck_credit_checkout_intent_positive_amount",
        ),
        sa.CheckConstraint(
            "status IN ('CREATING', 'OPEN', 'CREDITED', 'EXPIRED', "
            "'FAILED', 'RECONCILIATION_REQUIRED')",
            name="ck_credit_checkout_intent_status",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name="fk_credit_checkout_intent_user_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "checkout_key",
            name="uq_credit_checkout_intent_checkout_key",
        ),
        sa.UniqueConstraint(
            "provider_session_id",
            name="uq_credit_checkout_intent_provider_session_id",
        ),
    )
    op.create_index(
        _INDEX,
        _TABLE,
        ["user_id", "status"],
        unique=False,
    )


def downgrade():
    if not sa.inspect(op.get_bind()).has_table(_TABLE):
        return
    op.drop_index(_INDEX, table_name=_TABLE)
    op.drop_table(_TABLE)
