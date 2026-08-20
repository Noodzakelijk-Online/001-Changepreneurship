"""Persist Stripe purchase identities, deliveries, and financial reversals.

Revision ID: credit_purchase_reversals
Revises: assumption_provenance_forward
"""

from alembic import op
import sqlalchemy as sa


revision = "credit_purchase_reversals"
down_revision = "assumption_provenance_forward"
branch_labels = None
depends_on = None


_CHECKOUT = "credit_checkout_intent"
_LEDGER = "credit_ledger_entry"
_ADJUSTMENT = "credit_purchase_adjustment"
_INBOX = "stripe_webhook_event"


def _checkout_user_fk_name() -> str:
    """Resolve the owner FK across Alembic-created and create_all schemas."""
    matches = [
        foreign_key
        for foreign_key in sa.inspect(op.get_bind()).get_foreign_keys(_CHECKOUT)
        if foreign_key.get("constrained_columns") == ["user_id"]
        and foreign_key.get("referred_table") == "user"
    ]
    if len(matches) != 1 or not matches[0].get("name"):
        raise RuntimeError(
            "Cannot safely identify credit checkout owner foreign key"
        )
    return matches[0]["name"]


def upgrade():
    checkout_user_fk_name = _checkout_user_fk_name()
    with op.batch_alter_table(_CHECKOUT) as batch_op:
        batch_op.drop_constraint(
            "ck_credit_checkout_intent_status",
            type_="check",
        )
        batch_op.drop_constraint(
            checkout_user_fk_name,
            type_="foreignkey",
        )
        batch_op.alter_column(
            "user_id",
            existing_type=sa.Integer(),
            nullable=True,
        )
        batch_op.create_foreign_key(
            "fk_credit_checkout_intent_user_id",
            "user",
            ["user_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.add_column(sa.Column(
            "provider_payment_intent_id",
            sa.String(length=255),
            nullable=True,
        ))
        batch_op.add_column(sa.Column(
            "provider_charge_id",
            sa.String(length=255),
            nullable=True,
        ))
        batch_op.add_column(sa.Column(
            "provider_livemode",
            sa.Boolean(),
            nullable=True,
        ))
        batch_op.add_column(sa.Column(
            "reversed_amount_cents",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ))
        batch_op.add_column(sa.Column(
            "reversed_credits",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ))
        batch_op.add_column(sa.Column(
            "reconciliation_required",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ))
        batch_op.create_check_constraint(
            "ck_credit_checkout_intent_status",
            "status IN ('CREATING', 'OPEN', 'CREDITED', 'EXPIRED', "
            "'FAILED', 'RECONCILIATION_REQUIRED', "
            "'PARTIALLY_REVERSED', 'REVERSED')",
        )
        batch_op.create_check_constraint(
            "ck_credit_checkout_intent_reversed_amount",
            "reversed_amount_cents >= 0 "
            "AND reversed_amount_cents <= amount_cents",
        )
        batch_op.create_check_constraint(
            "ck_credit_checkout_intent_reversed_credits",
            "reversed_credits >= 0 AND reversed_credits <= credits",
        )

    op.create_index(
        "ix_credit_checkout_intent_provider_payment_intent_id",
        _CHECKOUT,
        ["provider_payment_intent_id"],
        unique=True,
    )
    op.create_index(
        "ix_credit_checkout_intent_provider_charge_id",
        _CHECKOUT,
        ["provider_charge_id"],
        unique=True,
    )
    op.execute(sa.text(
        "UPDATE credit_checkout_intent "
        "SET reconciliation_required = true "
        "WHERE status = 'RECONCILIATION_REQUIRED'"
    ))

    with op.batch_alter_table(_LEDGER) as batch_op:
        batch_op.add_column(sa.Column(
            "reversed_credits",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ))
        batch_op.add_column(sa.Column(
            "reversed_amount_cents",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ))
        batch_op.create_check_constraint(
            "ck_credit_ledger_entry_reversed_credits",
            "reversed_credits >= 0",
        )
        batch_op.create_check_constraint(
            "ck_credit_ledger_entry_reversed_amount",
            "reversed_amount_cents >= 0",
        )

    op.create_table(
        _ADJUSTMENT,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("checkout_intent_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("provider_object_id", sa.String(length=255), nullable=False),
        sa.Column("provider_charge_id", sa.String(length=255), nullable=True),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("amount_cents", sa.Integer(), nullable=False),
        sa.Column(
            "effective_amount_cents",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("provider_event_id", sa.String(length=255), nullable=False),
        sa.Column(
            "last_event_created",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "last_financial_event_created",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column(
            "last_financial_event_type",
            sa.String(length=64),
            nullable=True,
        ),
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
            "kind IN ('REFUND', 'DISPUTE')",
            name="ck_credit_purchase_adjustment_kind",
        ),
        sa.CheckConstraint(
            "amount_cents > 0",
            name="ck_credit_purchase_adjustment_positive_amount",
        ),
        sa.CheckConstraint(
            "effective_amount_cents >= 0 "
            "AND effective_amount_cents <= amount_cents",
            name="ck_credit_purchase_adjustment_effective_amount",
        ),
        sa.ForeignKeyConstraint(
            ["checkout_intent_id"],
            ["credit_checkout_intent.id"],
            name="fk_credit_purchase_adjustment_checkout_intent_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["user.id"],
            name="fk_credit_purchase_adjustment_user_id",
            ondelete="SET NULL",
        ),
        sa.UniqueConstraint(
            "provider_object_id",
            name="uq_credit_purchase_adjustment_provider_object_id",
        ),
    )
    op.create_index(
        "ix_credit_purchase_adjustment_intent_kind",
        _ADJUSTMENT,
        ["checkout_intent_id", "kind"],
        unique=False,
    )
    op.create_index(
        "ix_credit_purchase_adjustment_user_created",
        _ADJUSTMENT,
        ["user_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_credit_purchase_adjustment_provider_charge_id",
        _ADJUSTMENT,
        ["provider_charge_id"],
        unique=False,
    )

    op.create_table(
        _INBOX,
        sa.Column("event_id", sa.String(length=255), primary_key=True),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("livemode", sa.Boolean(), nullable=False),
        sa.Column(
            "event_created",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("processed_at", sa.DateTime(), nullable=True),
    )


def downgrade():
    null_owner_count = op.get_bind().scalar(sa.text(
        "SELECT count(*) FROM credit_checkout_intent WHERE user_id IS NULL"
    ))
    if null_owner_count:
        raise RuntimeError(
            "Cannot downgrade detached credit checkout reconciliation records"
        )

    financial_evidence_count = op.get_bind().scalar(sa.text(
        "SELECT "
        "(SELECT count(*) FROM credit_purchase_adjustment) + "
        "(SELECT count(*) FROM stripe_webhook_event) + "
        "(SELECT count(*) FROM credit_checkout_intent "
        " WHERE provider_payment_intent_id IS NOT NULL "
        "    OR provider_charge_id IS NOT NULL "
        "    OR provider_livemode IS NOT NULL "
        "    OR reversed_amount_cents <> 0 "
        "    OR reversed_credits <> 0 "
        "    OR reconciliation_required = true "
        "    OR status IN ('PARTIALLY_REVERSED', 'REVERSED')) + "
        "(SELECT count(*) FROM credit_ledger_entry "
        " WHERE reversed_credits <> 0 OR reversed_amount_cents <> 0)"
    ))
    if financial_evidence_count:
        raise RuntimeError(
            "Cannot downgrade retained Stripe purchase identity or financial "
            "reversal evidence"
        )

    checkout_user_fk_name = _checkout_user_fk_name()

    op.drop_table(_INBOX)
    op.drop_index(
        "ix_credit_purchase_adjustment_provider_charge_id",
        table_name=_ADJUSTMENT,
    )
    op.drop_index(
        "ix_credit_purchase_adjustment_user_created",
        table_name=_ADJUSTMENT,
    )
    op.drop_index(
        "ix_credit_purchase_adjustment_intent_kind",
        table_name=_ADJUSTMENT,
    )
    op.drop_table(_ADJUSTMENT)

    with op.batch_alter_table(_LEDGER) as batch_op:
        batch_op.drop_constraint(
            "ck_credit_ledger_entry_reversed_amount",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_credit_ledger_entry_reversed_credits",
            type_="check",
        )
        batch_op.drop_column("reversed_amount_cents")
        batch_op.drop_column("reversed_credits")

    op.drop_index(
        "ix_credit_checkout_intent_provider_charge_id",
        table_name=_CHECKOUT,
    )
    op.drop_index(
        "ix_credit_checkout_intent_provider_payment_intent_id",
        table_name=_CHECKOUT,
    )
    with op.batch_alter_table(_CHECKOUT) as batch_op:
        batch_op.drop_constraint(
            "ck_credit_checkout_intent_reversed_credits",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_credit_checkout_intent_reversed_amount",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_credit_checkout_intent_status",
            type_="check",
        )
        batch_op.drop_constraint(
            checkout_user_fk_name,
            type_="foreignkey",
        )
        batch_op.drop_column("reconciliation_required")
        batch_op.drop_column("reversed_credits")
        batch_op.drop_column("reversed_amount_cents")
        batch_op.drop_column("provider_livemode")
        batch_op.drop_column("provider_charge_id")
        batch_op.drop_column("provider_payment_intent_id")
        batch_op.alter_column(
            "user_id",
            existing_type=sa.Integer(),
            nullable=False,
        )
        batch_op.create_foreign_key(
            "fk_credit_checkout_intent_user_id",
            "user",
            ["user_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch_op.create_check_constraint(
            "ck_credit_checkout_intent_status",
            "status IN ('CREATING', 'OPEN', 'CREDITED', 'EXPIRED', "
            "'FAILED', 'RECONCILIATION_REQUIRED')",
        )
