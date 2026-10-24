"""Repair lifecycle sequences on metadata-bootstrapped PostgreSQL databases.

Revision ID: automation_job_update_sequence
Revises: readiness_snapshot_provenance

The initial bootstrap creates metadata tables and stamps the current revision.
Its trigger previously initialized next_sequence only on INSERT, so existing
stamped databases need a forward function repair as well as corrected metadata.
This migration neither rewrites history nor relaxes its erasure/append guards.
"""

from alembic import op
import sqlalchemy as sa


revision = "automation_job_update_sequence"
down_revision = "readiness_snapshot_provenance"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return
    op.execute(sa.text("SET LOCAL lock_timeout = '5s'"))
    op.execute(sa.text("""
        CREATE OR REPLACE FUNCTION capture_automation_job_lifecycle()
        RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE
            old_length integer := 0;
            new_length integer := 0;
            item jsonb;
            item_index integer;
            item_event text;
            item_status text;
            actor_value text;
            item_actor text;
            item_time timestamp without time zone;
            next_sequence integer;
        BEGIN
            IF TG_OP = 'UPDATE' THEN
                old_length := COALESCE(jsonb_array_length(COALESCE(OLD.audit_trail::jsonb, '[]'::jsonb)), 0);
                new_length := COALESCE(jsonb_array_length(COALESCE(NEW.audit_trail::jsonb, '[]'::jsonb)), 0);
            ELSE
                new_length := COALESCE(jsonb_array_length(COALESCE(NEW.audit_trail::jsonb, '[]'::jsonb)), 0);
            END IF;
            IF TG_OP = 'INSERT' THEN
                INSERT INTO automation_job_record (
                    user_id, action_id, event_sequence, event_type, event_status,
                    actor_label, source_label, occurred_at
                ) VALUES (
                    NEW.user_id, NEW.id, 1, 'CREATED', NEW.approval_status,
                    'system', 'USER_ACTION_LIFECYCLE', NEW.proposed_at
                );
            END IF;
            IF new_length > old_length THEN
                SELECT COALESCE(MAX(event_sequence), 0) + 1 INTO next_sequence
                FROM automation_job_record WHERE action_id = NEW.id;
                FOR item_index IN old_length..new_length - 1 LOOP
                    item := (NEW.audit_trail::jsonb -> item_index);
                    item_event := COALESCE(NULLIF(item ->> 'event', ''), 'UNKNOWN');
                    item_status := CASE
                        WHEN item_event = 'REJECTED' THEN 'CANCELLED'
                        WHEN item_event IN (
                            'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
                            'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
                            'EXECUTED', 'OUTCOME_RECORDED', 'CANCELLED', 'STALE',
                            'FAILED', 'EXPIRED'
                        ) THEN item_event
                        ELSE NEW.approval_status
                    END;
                    actor_value := lower(COALESCE(item ->> 'by', ''));
                    item_actor := CASE
                        WHEN actor_value = 'system' THEN 'system'
                        WHEN actor_value = 'user' OR actor_value LIKE 'user:%' THEN 'user'
                        WHEN actor_value IN ('action_queue_worker', 'worker') THEN 'worker'
                        WHEN actor_value IN ('workspace_reviewer', 'reviewer') THEN 'reviewer'
                        ELSE 'other'
                    END;
                    item_time := COALESCE(
                        NULLIF(item ->> 'at', '')::timestamptz AT TIME ZONE 'UTC',
                        NEW.proposed_at
                    );
                    INSERT INTO automation_job_record (
                        user_id, action_id, event_sequence, event_type, event_status,
                        actor_label, source_label, occurred_at
                    ) VALUES (
                        NEW.user_id, NEW.id, next_sequence,
                        LEFT(item_event, 80), LEFT(item_status, 30), item_actor,
                        'USER_ACTION_LIFECYCLE', item_time
                    );
                    next_sequence := next_sequence + 1;
                END LOOP;
            END IF;
            RETURN NEW;
        END;
        $$;
    """))


def downgrade():
    # The repaired definition matches the parent migration's intended contract.
    # Keep it when downgrading; restoring a NULL-sequence failure is unsafe.
    pass
