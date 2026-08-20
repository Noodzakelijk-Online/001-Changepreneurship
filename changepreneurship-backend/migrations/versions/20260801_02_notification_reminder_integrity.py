"""Add reminder operation idempotency and keyset query support.

Revision ID: notification_reminder_integrity
Revises: owner_lifecycle_audit
"""
import hashlib
from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from alembic import op


revision = "notification_reminder_integrity"
down_revision = "owner_lifecycle_audit"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "notification_reminder",
        sa.Column("operation_id", sa.String(length=36), nullable=True),
    )
    op.add_column(
        "notification_reminder",
        sa.Column("request_fingerprint", sa.String(length=64), nullable=True),
    )
    reminder = sa.table(
        "notification_reminder",
        sa.column("id", sa.Integer()),
        sa.column("operation_id", sa.String(length=36)),
        sa.column("request_fingerprint", sa.String(length=64)),
    )
    connection = op.get_bind()
    for reminder_id in connection.execute(sa.select(reminder.c.id)).scalars():
        operation_id = str(uuid5(
            NAMESPACE_URL,
            f"changepreneurship:notification-reminder:{reminder_id}",
        ))
        request_fingerprint = hashlib.sha256(
            f"legacy-notification-reminder:{reminder_id}".encode("ascii")
        ).hexdigest()
        connection.execute(
            reminder.update()
            .where(reminder.c.id == reminder_id)
            .values(
                operation_id=operation_id,
                request_fingerprint=request_fingerprint,
            )
        )

    with op.batch_alter_table("notification_reminder") as batch_op:
        batch_op.alter_column(
            "operation_id",
            existing_type=sa.String(length=36),
            nullable=False,
        )
        batch_op.alter_column(
            "request_fingerprint",
            existing_type=sa.String(length=64),
            nullable=False,
        )
        batch_op.create_unique_constraint(
            "uq_notification_reminder_user_operation",
            ["user_id", "operation_id"],
        )
    op.create_index(
        "ix_notification_reminder_user_due_id_status",
        "notification_reminder",
        ["user_id", "due_at", "id", "status"],
        unique=False,
    )


def downgrade():
    connection = op.get_bind()
    if connection.dialect.name == "postgresql":
        connection.execute(sa.text(
            "LOCK TABLE notification_reminder IN ACCESS EXCLUSIVE MODE"
        ))
    reminder = sa.table(
        "notification_reminder",
        sa.column("id", sa.Integer()),
    )
    if connection.scalar(
        sa.select(sa.func.count()).select_from(reminder)
    ):
        raise RuntimeError(
            "Cannot downgrade notification reminder integrity while reminder "
            "rows exist because replay identity would be lost"
        )
    op.drop_index(
        "ix_notification_reminder_user_due_id_status",
        table_name="notification_reminder",
    )
    with op.batch_alter_table("notification_reminder") as batch_op:
        batch_op.drop_constraint(
            "uq_notification_reminder_user_operation",
            type_="unique",
        )
        batch_op.drop_column("request_fingerprint")
        batch_op.drop_column("operation_id")
