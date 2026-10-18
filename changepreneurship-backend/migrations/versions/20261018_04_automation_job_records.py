"""Add append-only lifecycle records for canonical user actions.

Revision ID: automation_job_records
Revises: idea_record_history
"""

import json
from datetime import datetime, timezone

from alembic import op
import sqlalchemy as sa


revision = 'automation_job_records'
down_revision = 'idea_record_history'
branch_labels = None
depends_on = None


def _parse_datetime(value, fallback):
    if value is None:
        return fallback
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        except (TypeError, ValueError):
            return fallback
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def _event_status(event_type, fallback):
    if event_type == 'REJECTED':
        return 'CANCELLED'
    if event_type in {
        'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
        'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
        'EXECUTED', 'OUTCOME_RECORDED', 'CANCELLED', 'STALE', 'FAILED',
        'EXPIRED',
    }:
        return event_type
    return fallback or 'UNKNOWN'


def _actor_label(value):
    actor = str(value or '').casefold()
    if actor == 'system':
        return 'system'
    if actor == 'user' or actor.startswith('user:'):
        return 'user'
    if actor in {'action_queue_worker', 'worker'}:
        return 'worker'
    if actor in {'workspace_reviewer', 'reviewer'}:
        return 'reviewer'
    return 'other'


def _backfill(bind):
    record_table = sa.Table(
        'automation_job_record', sa.MetaData(), autoload_with=bind,
    )
    result = bind.execute(sa.text(
        'SELECT id, user_id, action_type, approval_status, proposed_at, audit_trail '
        'FROM user_action ORDER BY id'
    ))
    created_at = datetime.now(timezone.utc).replace(tzinfo=None)
    batch = []

    def flush():
        if batch:
            bind.execute(record_table.insert(), list(batch))
            batch.clear()

    for action in result.mappings():
        trail = action.get('audit_trail')
        if isinstance(trail, str):
            try:
                trail = json.loads(trail)
            except (TypeError, ValueError):
                trail = []
        if not isinstance(trail, list):
            trail = []
        proposed_at = _parse_datetime(action.get('proposed_at'), created_at)
        status = action.get('approval_status') or 'UNKNOWN'
        for index, event in enumerate(trail, start=1):
            if not isinstance(event, dict):
                continue
            event_type = str(event.get('event') or 'UNKNOWN')[:80]
            actor = event.get('by')
            batch.append({
                'user_id': action['user_id'],
                'action_id': action['id'],
                'event_sequence': index,
                'event_type': event_type,
                'event_status': _event_status(event_type, status)[:30],
                'actor_label': _actor_label(actor),
                'source_label': 'LEGACY_AUDIT_BACKFILL',
                'occurred_at': _parse_datetime(event.get('at'), proposed_at),
                'created_at': created_at,
            })
        batch.append({
            'user_id': action['user_id'],
            'action_id': action['id'],
            'event_sequence': len(trail) + 1,
            'event_type': 'MIGRATED_BASELINE',
            'event_status': str(status)[:30],
            'actor_label': 'system',
            'source_label': 'MIGRATION_BASELINE',
            'occurred_at': created_at,
            'created_at': created_at,
        })
        if len(batch) >= 1000:
            flush()
    flush()


def _install_postgres_triggers():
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
    op.execute(sa.text("""
        CREATE OR REPLACE FUNCTION enforce_automation_job_record_immutable()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP = 'TRUNCATE' THEN
                RAISE EXCEPTION 'automation_job_record is append-only; truncation is forbidden'
                    USING ERRCODE = '55000';
            END IF;
            IF TG_OP = 'UPDATE' THEN
                RAISE EXCEPTION 'automation_job_record is append-only; updates are forbidden'
                    USING ERRCODE = '55000';
            END IF;
            IF current_setting('app.automation_job_erasure_user_id', true)
                IS DISTINCT FROM OLD.user_id::text THEN
                RAISE EXCEPTION 'automation_job_record deletion requires matching account erasure context'
                    USING ERRCODE = '55000';
            END IF;
            RETURN OLD;
        END;
        $$;
    """))
    op.execute(sa.text(
        'CREATE TRIGGER user_action_automation_job_insert AFTER INSERT ON user_action '
        'FOR EACH ROW EXECUTE FUNCTION capture_automation_job_lifecycle()'
    ))
    op.execute(sa.text(
        'CREATE TRIGGER user_action_automation_job_update AFTER UPDATE OF audit_trail ON user_action '
        'FOR EACH ROW EXECUTE FUNCTION capture_automation_job_lifecycle()'
    ))
    op.execute(sa.text(
        'CREATE TRIGGER automation_job_record_append_only_guard '
        'BEFORE UPDATE OR DELETE ON automation_job_record '
        'FOR EACH ROW EXECUTE FUNCTION enforce_automation_job_record_immutable()'
    ))
    op.execute(sa.text(
        'CREATE TRIGGER automation_job_record_truncate_guard '
        'BEFORE TRUNCATE ON automation_job_record '
        'FOR EACH STATEMENT EXECUTE FUNCTION enforce_automation_job_record_immutable()'
    ))


def _install_sqlite_triggers():
    op.execute(sa.text("""
        CREATE TRIGGER user_action_automation_job_insert
        AFTER INSERT ON user_action
        BEGIN
            INSERT INTO automation_job_record (
                user_id, action_id, event_sequence, event_type, event_status,
                actor_label, source_label, occurred_at, created_at
            ) VALUES (
                NEW.user_id, NEW.id, 1, 'CREATED', NEW.approval_status,
                'system', 'USER_ACTION_LIFECYCLE', COALESCE(NEW.proposed_at, CURRENT_TIMESTAMP), CURRENT_TIMESTAMP
            );
            INSERT INTO automation_job_record (
                user_id, action_id, event_sequence, event_type, event_status,
                actor_label, source_label, occurred_at, created_at
            )
            SELECT NEW.user_id, NEW.id,
                (SELECT COALESCE(MAX(event_sequence), 0) FROM automation_job_record WHERE action_id = NEW.id)
                    + ROW_NUMBER() OVER (ORDER BY CAST(event.key AS INTEGER)),
                COALESCE(json_extract(event.value, '$.event'), 'UNKNOWN'),
                CASE
                    WHEN json_extract(event.value, '$.event') = 'REJECTED' THEN 'CANCELLED'
                    WHEN json_extract(event.value, '$.event') IN (
                        'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
                        'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
                        'EXECUTED', 'OUTCOME_RECORDED', 'CANCELLED', 'STALE', 'FAILED', 'EXPIRED'
                    ) THEN json_extract(event.value, '$.event')
                    ELSE NEW.approval_status
                END,
                CASE
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'system' THEN 'system'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'user'
                      OR lower(COALESCE(json_extract(event.value, '$.by'), '')) LIKE 'user:%' THEN 'user'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('action_queue_worker', 'worker') THEN 'worker'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('workspace_reviewer', 'reviewer') THEN 'reviewer'
                    ELSE 'other'
                END,
                'USER_ACTION_LIFECYCLE',
                COALESCE(json_extract(event.value, '$.at'), NEW.proposed_at, CURRENT_TIMESTAMP), CURRENT_TIMESTAMP
            FROM json_each(COALESCE(NEW.audit_trail, '[]')) AS event;
        END
    """))
    op.execute(sa.text("""
        CREATE TRIGGER user_action_automation_job_delete
        AFTER DELETE ON user_action
        BEGIN
            DELETE FROM automation_job_record WHERE action_id = OLD.id;
        END
    """))
    op.execute(sa.text("""
        CREATE TRIGGER user_action_automation_job_update
        AFTER UPDATE OF audit_trail ON user_action
        WHEN json_array_length(COALESCE(NEW.audit_trail, '[]')) > json_array_length(COALESCE(OLD.audit_trail, '[]'))
        BEGIN
            INSERT INTO automation_job_record (
                user_id, action_id, event_sequence, event_type, event_status,
                actor_label, source_label, occurred_at, created_at
            )
            SELECT NEW.user_id, NEW.id,
                (SELECT COALESCE(MAX(event_sequence), 0) FROM automation_job_record WHERE action_id = NEW.id)
                    + ROW_NUMBER() OVER (ORDER BY CAST(event.key AS INTEGER)),
                COALESCE(json_extract(event.value, '$.event'), 'UNKNOWN'),
                CASE
                    WHEN json_extract(event.value, '$.event') = 'REJECTED' THEN 'CANCELLED'
                    WHEN json_extract(event.value, '$.event') IN (
                        'PROPOSED', 'REVIEWED', 'APPROVED', 'QUEUED', 'EXECUTING',
                        'MANUAL_SEND_REQUIRED', 'CONNECTION_REQUIRED', 'DRAFT_ONLY',
                        'EXECUTED', 'OUTCOME_RECORDED', 'CANCELLED', 'STALE', 'FAILED', 'EXPIRED'
                    ) THEN json_extract(event.value, '$.event')
                    ELSE NEW.approval_status
                END,
                CASE
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'system' THEN 'system'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) = 'user'
                      OR lower(COALESCE(json_extract(event.value, '$.by'), '')) LIKE 'user:%' THEN 'user'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('action_queue_worker', 'worker') THEN 'worker'
                    WHEN lower(COALESCE(json_extract(event.value, '$.by'), '')) IN ('workspace_reviewer', 'reviewer') THEN 'reviewer'
                    ELSE 'other'
                END,
                'USER_ACTION_LIFECYCLE',
                COALESCE(json_extract(event.value, '$.at'), CURRENT_TIMESTAMP), CURRENT_TIMESTAMP
            FROM json_each(COALESCE(NEW.audit_trail, '[]')) AS event
            WHERE CAST(event.key AS INTEGER) >= json_array_length(COALESCE(OLD.audit_trail, '[]'));
        END
    """))
    op.execute(sa.text("""
        CREATE TRIGGER automation_job_record_update_guard
        BEFORE UPDATE ON automation_job_record
        BEGIN
            SELECT RAISE(ABORT, 'automation_job_record is append-only');
        END
    """))


def upgrade():
    op.create_table(
        'automation_job_record',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('user.id', ondelete='CASCADE'), nullable=False),
        sa.Column('action_id', sa.Integer(), sa.ForeignKey('user_action.id', ondelete='CASCADE'), nullable=False),
        sa.Column('event_sequence', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(80), nullable=False),
        sa.Column('event_status', sa.String(30), nullable=False),
        sa.Column('actor_label', sa.String(80), nullable=True),
        sa.Column('source_label', sa.String(40), nullable=False),
        sa.Column('occurred_at', sa.DateTime(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.CheckConstraint('event_sequence > 0', name='ck_automation_job_event_sequence'),
        sa.UniqueConstraint('action_id', 'event_sequence', name='uq_automation_job_action_sequence'),
    )
    op.create_index(
        'ix_automation_job_owner_action_sequence',
        'automation_job_record',
        ['user_id', 'action_id', 'event_sequence'],
    )
    _backfill(op.get_bind())
    if op.get_bind().dialect.name == 'postgresql':
        _install_postgres_triggers()
    elif op.get_bind().dialect.name == 'sqlite':
        _install_sqlite_triggers()


def downgrade():
    count = op.get_bind().execute(
        sa.text('SELECT COUNT(*) FROM automation_job_record')
    ).scalar_one()
    if count:
        raise RuntimeError('Cannot remove automation job history while lifecycle records exist.')
    if op.get_bind().dialect.name == 'postgresql':
        op.execute(sa.text('DROP TRIGGER IF EXISTS automation_job_record_truncate_guard ON automation_job_record'))
        op.execute(sa.text('DROP TRIGGER IF EXISTS automation_job_record_append_only_guard ON automation_job_record'))
        op.execute(sa.text('DROP TRIGGER IF EXISTS user_action_automation_job_update ON user_action'))
        op.execute(sa.text('DROP TRIGGER IF EXISTS user_action_automation_job_insert ON user_action'))
        op.execute(sa.text('DROP FUNCTION IF EXISTS enforce_automation_job_record_immutable()'))
        op.execute(sa.text('DROP FUNCTION IF EXISTS capture_automation_job_lifecycle()'))
    elif op.get_bind().dialect.name == 'sqlite':
        op.execute(sa.text('DROP TRIGGER IF EXISTS automation_job_record_update_guard'))
        op.execute(sa.text('DROP TRIGGER IF EXISTS user_action_automation_job_update'))
        op.execute(sa.text('DROP TRIGGER IF EXISTS user_action_automation_job_delete'))
        op.execute(sa.text('DROP TRIGGER IF EXISTS user_action_automation_job_insert'))
    op.drop_index('ix_automation_job_owner_action_sequence', table_name='automation_job_record')
    op.drop_table('automation_job_record')
