import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from time import monotonic, sleep
from uuid import uuid4

import pytest
import sqlalchemy as sa

from migrate_upgrade import (
    MIGRATION_ADVISORY_LOCK_ID,
    MINIMUM_SUPPORTED_UPGRADE_REVISION,
    _script_directory,
    get_head_revision,
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
PRIOR_REVISION = MINIMUM_SUPPORTED_UPGRADE_REVISION
CONSENT_APPEND_ONLY_TRIGGERS = {
    'data_consent_log_append_only_guard',
    'data_consent_log_truncate_guard',
}
OWNER_AUDIT_APPEND_ONLY_TRIGGERS = {
    'owner_audit_event_append_only_guard',
    'owner_audit_event_truncate_guard',
}
ERASURE_RECEIPT_IMMUTABLE_TRIGGERS = {
    'account_erasure_receipt_immutable_guard',
    'account_erasure_receipt_truncate_guard',
}
LATER_TABLES = {
    'account_erasure_receipt',
    'credit_checkout_intent',
    'notification_reminder',
    'owner_audit_event',
    'workspace_invitation',
    'workspace_audit_event',
}
COLLECTION_INDEXES = {
    'credit_ledger_entry': {
        'ix_credit_ledger_entry_user_created_id': (
            'user_id',
            'created_at',
            'id',
        ),
    },
    'workspace_membership': {
        'ix_workspace_membership_user_active_created_id': (
            'user_id',
            'revoked_at',
            'created_at',
            'id',
        ),
        'ix_workspace_membership_workspace_active_created_id': (
            'workspace_id',
            'revoked_at',
            'created_at',
            'id',
        ),
    },
    'workspace_audit_event': {
        'ix_workspace_audit_event_workspace_id_id': ('workspace_id', 'id'),
    },
    'owner_audit_event': {
        'ix_owner_audit_event_user_id_id': ('user_id', 'id'),
    },
    'evidence_ledger_entry': {
        'ix_evidence_ledger_entry_user_venture_created_id': (
            'user_id',
            'venture_id',
            'created_at',
            'id',
        ),
    },
    'competitor_entry': {
        'ix_competitor_entry_user_venture_created_id': (
            'user_id',
            'venture_id',
            'created_at',
            'id',
        ),
    },
    'assessment': {
        'ix_assessment_user_id_id': ('user_id', 'id'),
    },
    'assessment_response': {
        'ix_assessment_response_assessment_updated_id': (
            'assessment_id',
            'updated_at',
            'id',
        ),
    },
}
POST_BASELINE_INDEXES = {
    **COLLECTION_INDEXES,
    'notification_reminder': {
        'ix_notification_reminder_user_id': ('user_id',),
        'ix_notification_reminder_due': ('status', 'due_at'),
        'ix_notification_reminder_user_due_id_status': (
            'user_id',
            'due_at',
            'id',
            'status',
        ),
    },
    'workspace_invitation': {
        'ix_workspace_invitation_workspace_id': ('workspace_id',),
        'ix_workspace_invitation_email_digest': ('email_digest',),
        'ix_workspace_invitation_status': ('status',),
    },
    'workspace_audit_event': {
        'ix_workspace_audit_event_workspace_id': ('workspace_id',),
        'ix_workspace_audit_event_created_at': ('created_at',),
        **COLLECTION_INDEXES['workspace_audit_event'],
    },
    'assessment_response': {
        **COLLECTION_INDEXES['assessment_response'],
        'ix_assessment_response_assessment_created_id': (
            'assessment_id',
            'created_at',
            'id',
        ),
    },
    'founder_readiness_profile': {
        'uq_founder_readiness_profile_user_version': (
            'user_id',
            'version',
        ),
    },
    'credit_checkout_intent': {
        'ix_credit_checkout_intent_user_status': ('user_id', 'status'),
    },
}
REQUIRED_CHECKS = {
    'account_erasure_receipt': {
        'ck_account_erasure_receipt_id_format',
        'ck_account_erasure_receipt_operation_hash_length',
        'ck_account_erasure_receipt_user_id_positive',
    },
    'owner_audit_event': {
        'ck_owner_audit_event_actor_kind',
    },
    'notification_reminder': {
        'ck_notification_reminder_status',
        'ck_notification_reminder_recurrence',
    },
    'workspace_invitation': {
        'ck_workspace_invitation_role',
        'ck_workspace_invitation_status',
        'ck_workspace_invitation_pending_secrets',
    },
    'credit_checkout_intent': {
        'ck_credit_checkout_intent_positive_credits',
        'ck_credit_checkout_intent_positive_amount',
        'ck_credit_checkout_intent_status',
    },
}
REQUIRED_UNIQUES = {
    'account_erasure_receipt': {
        'uq_account_erasure_receipt_anonymized_user',
        'uq_account_erasure_receipt_operation_token_hash',
    },
    'assessment': {'uq_assessment_user_phase'},
    'assessment_response': {'uq_assessment_response_question'},
    'workspace_invitation': {
        'uq_workspace_invitation_email_digest',
        'uq_workspace_invitation_token_hash',
    },
    'credit_checkout_intent': {
        'uq_credit_checkout_intent_checkout_key',
        'uq_credit_checkout_intent_provider_session_id',
    },
    'notification_reminder': {
        'uq_notification_reminder_user_operation',
    },
}
REQUIRED_FOREIGN_KEYS = (
    ('user_action', 'workspace_id', 'workspace', 'SET NULL'),
    ('notification_reminder', 'user_id', 'user', 'CASCADE'),
    ('workspace_invitation', 'workspace_id', 'workspace', 'CASCADE'),
    ('workspace_invitation', 'invited_by_user_id', 'user', 'SET NULL'),
    ('workspace_invitation', 'accepted_by_user_id', 'user', 'SET NULL'),
    ('workspace_audit_event', 'workspace_id', 'workspace', 'CASCADE'),
    ('workspace_audit_event', 'actor_user_id', 'user', 'SET NULL'),
    ('workspace_audit_event', 'subject_user_id', 'user', 'SET NULL'),
    ('owner_audit_event', 'user_id', 'user', 'CASCADE'),
    (
        'account_erasure_receipt',
        'anonymized_user_id',
        'user',
        'RESTRICT',
    ),
    ('assessment', 'user_id', 'user', 'CASCADE'),
    ('assessment_response', 'assessment_id', 'assessment', 'CASCADE'),
    ('credit_checkout_intent', 'user_id', 'user', 'RESTRICT'),
)


def _process_env(database_url):
    environment = os.environ.copy()
    environment.update(
        {
            'AUTO_CREATE_SQLITE_SCHEMA': 'false',
            'DATABASE_URL': database_url,
            'ENABLE_TEST_HELPERS': 'false',
            'FLASK_ENV': 'development',
            'FLASK_SKIP_DOTENV': '1',
            'RATELIMIT_ENABLED': 'false',
            'SECRET_KEY': 'ci-migration-secret-not-for-production',
        }
    )
    return environment


def _run(database_url, *arguments, check=True):
    return subprocess.run(
        [sys.executable, *arguments],
        cwd=BACKEND_ROOT,
        env=_process_env(database_url),
        stdin=subprocess.DEVNULL,
        check=check,
    )


def _revision_set(connection):
    return set(
        connection.execute(
            sa.text('SELECT version_num FROM alembic_version')
        ).scalars()
    )


def _index_columns(inspector, table_name):
    return {
        index['name']: tuple(index['column_names'])
        for index in inspector.get_indexes(table_name)
    }


def _unique_names(inspector, table_name):
    return {
        constraint['name']
        for constraint in inspector.get_unique_constraints(table_name)
    }


def _check_names(inspector, table_name):
    return {
        constraint['name']
        for constraint in inspector.get_check_constraints(table_name)
    }


def _trigger_names(connection, table_name):
    return set(
        connection.execute(
            sa.text(
                """
                SELECT trigger.tgname
                FROM pg_catalog.pg_trigger AS trigger
                JOIN pg_catalog.pg_class AS relation
                  ON relation.oid = trigger.tgrelid
                JOIN pg_catalog.pg_namespace AS namespace
                  ON namespace.oid = relation.relnamespace
                WHERE namespace.nspname = current_schema()
                  AND relation.relname = :table_name
                  AND trigger.tgisinternal = false
                """
            ),
            {'table_name': table_name},
        ).scalars()
    )


def _has_foreign_key(
    inspector,
    table_name,
    constrained_column,
    referred_table,
    ondelete,
):
    return any(
        foreign_key['constrained_columns'] == [constrained_column]
        and foreign_key['referred_table'] == referred_table
        and (foreign_key.get('options') or {}).get('ondelete', '').upper()
        == ondelete
        for foreign_key in inspector.get_foreign_keys(table_name)
    )


def _assert_head_schema(connection):
    inspector = sa.inspect(connection)
    assert _revision_set(connection) == {get_head_revision()}
    assert LATER_TABLES.issubset(inspector.get_table_names())

    for table_name, expected_indexes in POST_BASELINE_INDEXES.items():
        actual_indexes = _index_columns(inspector, table_name)
        assert expected_indexes.items() <= actual_indexes.items()

    for table_name, expected_constraints in REQUIRED_CHECKS.items():
        assert expected_constraints <= _check_names(inspector, table_name)

    for table_name, expected_constraints in REQUIRED_UNIQUES.items():
        assert expected_constraints <= _unique_names(inspector, table_name)

    for (
        table_name,
        constrained_column,
        referred_table,
        ondelete,
    ) in REQUIRED_FOREIGN_KEYS:
        assert _has_foreign_key(
            inspector,
            table_name,
            constrained_column,
            referred_table,
            ondelete,
        )

    assert CONSENT_APPEND_ONLY_TRIGGERS <= _trigger_names(
        connection,
        'data_consent_log',
    )
    assert OWNER_AUDIT_APPEND_ONLY_TRIGGERS <= _trigger_names(
        connection,
        'owner_audit_event',
    )
    assert ERASURE_RECEIPT_IMMUTABLE_TRIGGERS <= _trigger_names(
        connection,
        'account_erasure_receipt',
    )


def _seed_duplicate_assessments(connection):
    metadata = sa.MetaData()
    user = sa.Table('user', metadata, autoload_with=connection)
    assessment = sa.Table('assessment', metadata, autoload_with=connection)
    response = sa.Table(
        'assessment_response',
        metadata,
        autoload_with=connection,
    )

    user_id = connection.execute(
        user.insert()
        .values(
            username='migration-path-founder',
            email='migration-path-founder@example.test',
            password_hash='not-a-real-password-hash',
            user_type_confirmed=False,
        )
        .returning(user.c.id)
    ).scalar_one()
    first_assessment_id = connection.execute(
        assessment.insert()
        .values(
            user_id=user_id,
            phase_id='migration-path',
            phase_name='Migration path',
            progress_percentage=10,
            assessment_data='{"source":"older"}',
        )
        .returning(assessment.c.id)
    ).scalar_one()
    second_assessment_id = connection.execute(
        assessment.insert()
        .values(
            user_id=user_id,
            phase_id='migration-path',
            phase_name='Migration path updated',
            progress_percentage=80,
            assessment_data='{"source":"newer"}',
        )
        .returning(assessment.c.id)
    ).scalar_one()

    connection.execute(
        response.insert(),
        (
            {
                'assessment_id': first_assessment_id,
                'section_id': 'migration',
                'question_id': 'duplicate-question',
                'question_text': 'Older response',
                'response_type': 'text',
                'response_value': 'older',
                'created_at': datetime(2026, 1, 1, 10, 0),
                'updated_at': datetime(2026, 1, 1, 10, 0),
            },
            {
                'assessment_id': second_assessment_id,
                'section_id': 'migration',
                'question_id': 'duplicate-question',
                'question_text': 'Newer response',
                'response_type': 'text',
                'response_value': 'newer',
                'created_at': datetime(2026, 1, 2, 10, 0),
                'updated_at': datetime(2026, 1, 2, 10, 0),
            },
        ),
    )
    return user_id


def test_postgres_upgrade_from_representative_prior_schema_to_head():
    database_url = os.environ.get('POSTGRES_MIGRATION_DATABASE_URL')
    if not database_url:
        pytest.skip('POSTGRES_MIGRATION_DATABASE_URL is required')

    engine = sa.create_engine(database_url, pool_pre_ping=True)
    assert not sa.inspect(engine).get_table_names()

    probe_metadata = sa.MetaData()
    partial_probe = sa.Table(
        'bootstrap_partial_probe',
        probe_metadata,
        sa.Column('id', sa.Integer, primary_key=True),
    )
    partial_probe.create(engine)
    failed_bootstrap = _run(
        database_url,
        'migrate_upgrade.py',
        check=False,
    )
    assert failed_bootstrap.returncode != 0
    assert set(sa.inspect(engine).get_table_names()) == {
        'bootstrap_partial_probe'
    }
    partial_probe.drop(engine)

    _run(database_url, 'migrate_upgrade.py')

    # A second replica must wait on the process-wide migration fence rather
    # than inspecting or invoking Alembic concurrently with the lock holder.
    contender_name = f"p116-migration-contender-{uuid4().hex}"
    contender_env = _process_env(database_url)
    contender_env['PGAPPNAME'] = contender_name
    with engine.connect() as lock_owner:
        lock_owner.execute(
            sa.text('SELECT pg_advisory_lock(:lock_id)'),
            {'lock_id': MIGRATION_ADVISORY_LOCK_ID},
        )
        lock_owner.commit()
        contender = subprocess.Popen(
            [sys.executable, 'migrate_upgrade.py'],
            cwd=BACKEND_ROOT,
            env=contender_env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        waiting = False
        deadline = monotonic() + 10
        try:
            while monotonic() < deadline and contender.poll() is None:
                with engine.connect() as observer:
                    waiting = bool(observer.execute(
                        sa.text(
                            """
                            SELECT EXISTS (
                                SELECT 1
                                FROM pg_catalog.pg_locks AS lock
                                JOIN pg_catalog.pg_stat_activity AS activity
                                  ON activity.pid = lock.pid
                                WHERE activity.datname = current_database()
                                  AND activity.application_name = :application_name
                                  AND lock.locktype = 'advisory'
                                  AND lock.granted = false
                            )
                            """
                        ),
                        {'application_name': contender_name},
                    ).scalar_one())
                if waiting:
                    break
                sleep(0.02)
        finally:
            lock_owner.execute(
                sa.text('SELECT pg_advisory_unlock(:lock_id)'),
                {'lock_id': MIGRATION_ADVISORY_LOCK_ID},
            )
            lock_owner.commit()
    stdout, stderr = contender.communicate(timeout=60)
    assert waiting, (
        'Concurrent migration process did not wait on the advisory lock; '
        f'stdout={stdout!r} stderr={stderr!r}'
    )
    assert contender.returncode == 0, (
        f'Concurrent migration failed: stdout={stdout!r} stderr={stderr!r}'
    )

    with engine.connect() as connection:
        _assert_head_schema(connection)
        inspector = sa.inspect(connection)
        assumption_indexes = _index_columns(inspector, 'assumption_record')
        assert assumption_indexes[
            'ix_assumption_record_user_venture_updated_at'
        ] == ('user_id', 'venture_id', 'updated_at')
        assert assumption_indexes[
            'ix_assumption_record_user_updated_at'
        ] == ('user_id', 'updated_at')

    _run(
        database_url,
        '-m',
        'flask',
        '--app',
        'src.main',
        'db',
        'check',
    )

    _run(
        database_url,
        '-m',
        'flask',
        '--app',
        'src.main',
        'db',
        'downgrade',
        PRIOR_REVISION,
    )

    with engine.begin() as connection:
        inspector = sa.inspect(connection)
        assert _revision_set(connection) == {PRIOR_REVISION}
        assert LATER_TABLES.isdisjoint(inspector.get_table_names())
        for table_name, expected_indexes in POST_BASELINE_INDEXES.items():
            if table_name in LATER_TABLES:
                continue
            actual_indexes = _index_columns(inspector, table_name)
            assert expected_indexes.keys().isdisjoint(actual_indexes)
        assert 'uq_assessment_user_phase' not in _unique_names(
            inspector,
            'assessment',
        )
        assert 'uq_assessment_response_question' not in _unique_names(
            inspector,
            'assessment_response',
        )
        assert CONSENT_APPEND_ONLY_TRIGGERS.isdisjoint(_trigger_names(
            connection,
            'data_consent_log',
        ))
        assert (
            'ix_assessment_response_assessment_created_id'
            not in _index_columns(inspector, 'assessment_response')
        )
        assert (
            'uq_founder_readiness_profile_user_version'
            not in _index_columns(inspector, 'founder_readiness_profile')
        )
        assert _has_foreign_key(
            inspector,
            'user_action',
            'workspace_id',
            'workspace',
            'SET NULL',
        )
        assert _index_columns(inspector, 'user_action')[
            'ix_user_action_workspace_id'
        ] == ('workspace_id',)
        user_id = _seed_duplicate_assessments(connection)

    _run(database_url, 'migrate_upgrade.py')

    with engine.connect() as connection:
        _assert_head_schema(connection)

        assessment = sa.Table(
            'assessment',
            sa.MetaData(),
            autoload_with=connection,
        )
        response = sa.Table(
            'assessment_response',
            sa.MetaData(),
            autoload_with=connection,
        )
        assessment_ids = connection.execute(
            sa.select(assessment.c.id).where(
                assessment.c.user_id == user_id,
                assessment.c.phase_id == 'migration-path',
            )
        ).scalars().all()
        assert len(assessment_ids) == 1
        response_values = connection.execute(
            sa.select(response.c.response_value).where(
                response.c.assessment_id == assessment_ids[0],
                response.c.question_id == 'duplicate-question',
            )
        ).scalars().all()
        assert response_values == ['newer']

    # Every revision that the guarded runner accepts is exercised against
    # PostgreSQL, not merely accepted by a lineage-only unit test.
    supported_revisions = [
        PRIOR_REVISION,
        *(
            revision.revision
            for revision in reversed(
                list(
                    _script_directory().iterate_revisions(
                        'heads',
                        PRIOR_REVISION,
                    )
                )
            )
        ),
    ]
    assert supported_revisions[-1] == get_head_revision()
    for revision in supported_revisions[1:]:
        _run(
            database_url,
            '-m',
            'flask',
            '--app',
            'src.main',
            'db',
            'downgrade',
            revision,
        )
        with engine.connect() as connection:
            assert _revision_set(connection) == {revision}
        _run(database_url, 'migrate_upgrade.py')
        with engine.connect() as connection:
            _assert_head_schema(connection)

    _run(
        database_url,
        '-m',
        'flask',
        '--app',
        'src.main',
        'db',
        'check',
    )
