import hashlib
import importlib.util
import io
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'postgres_backup_restore_drill.py'
DEFAULT_TARGET_DATABASE = (
    'changepreneurship_restore_drill_ci_0123456789abcdef01234567'
)


def _load_drill_module():
    spec = importlib.util.spec_from_file_location('postgres_backup_restore_drill', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _config(module, *, source_database='changepreneurship_ci_source',
            target_database=DEFAULT_TARGET_DATABASE,
            confirmed_target_database=None):
    if confirmed_target_database is None:
        confirmed_target_database = target_database
    return module.DrillConfig(
        source=module.Endpoint(
            '127.0.0.1', 5432, source_database, 'postgres',
            module.SOURCE_PASSWORD_ENV,
            'disable', module.SOURCE_SSLROOTCERT_ENV,
        ),
        target=module.Endpoint(
            '127.0.0.1', 5432, target_database, 'postgres',
            module.TARGET_PASSWORD_ENV,
            'disable', module.TARGET_SSLROOTCERT_ENV,
        ),
        confirmed_target_database=confirmed_target_database,
    )


def _runtime(module, *, deadline=None):
    tool_root = Path(ROOT, 'test-postgres-tools').resolve()
    return module.CommandRuntime(
        tools={
            tool: str(tool_root / tool)
            for tool in module.POSTGRES_TOOL_NAMES
        },
        deadline=deadline if deadline is not None else module.monotonic() + 60,
    )


def _mock_separate_clusters(monkeypatch, module):
    monkeypatch.setattr(
        module,
        '_cluster_system_identifier',
        lambda endpoint, _runtime, **_kwargs: (
            'source-cluster'
            if endpoint.password_environment == module.SOURCE_PASSWORD_ENV
            else 'target-cluster'
        ),
    )
    monkeypatch.setattr(
        module,
        '_validate_cluster_isolation',
        lambda *_args, **_kwargs: module.CLUSTER_ISOLATION_SEPARATE,
    )


def _cli_arguments():
    return [
        '--source-host', '127.0.0.1',
        '--source-port', '5432',
        '--source-database', 'changepreneurship_ci_source',
        '--source-user', 'postgres',
        '--source-sslmode', 'disable',
        '--target-host', '127.0.0.1',
        '--target-port', '5432',
        '--target-database', DEFAULT_TARGET_DATABASE,
        '--target-user', 'postgres',
        '--target-sslmode', 'disable',
        '--confirm-target-database', DEFAULT_TARGET_DATABASE,
    ]


def test_restore_drill_rejects_unsafe_or_ambiguous_targets(monkeypatch):
    drill = _load_drill_module()
    monkeypatch.setenv(drill.SOURCE_PASSWORD_ENV, 'source-test-password')
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')
    monkeypatch.setenv(
        drill.TARGET_DISPOSABLE_CONFIRMATION_ENV,
        'true',
    )
    monkeypatch.setenv(
        drill.TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
        'true',
    )

    with pytest.raises(drill.DrillError, match='distinct'):
        drill.validate_config(_config(
            drill,
            source_database='same_database',
            target_database='same_database',
            confirmed_target_database='same_database',
        ))
    with pytest.raises(drill.DrillError, match='safety prefix'):
        drill.validate_config(_config(
            drill,
            target_database='customer_database',
            confirmed_target_database='customer_database',
        ))
    with pytest.raises(drill.DrillError, match='confirmation'):
        drill.validate_config(_config(
            drill,
            confirmed_target_database=(
                'changepreneurship_restore_drill_ci_'
                'aaaaaaaaaaaaaaaaaaaaaaaa'
            ),
        ))
    with pytest.raises(drill.DrillError, match='unsafe or ambiguous'):
        config = _config(drill)
        drill.validate_config(drill.DrillConfig(
            source=config.source,
            target=drill.Endpoint(
                'restore.internal,production.internal',
                config.target.port,
                config.target.database,
                config.target.user,
                config.target.password_environment,
                'verify-full',
                config.target.sslrootcert_environment,
            ),
            confirmed_target_database=config.confirmed_target_database,
        ))
    with pytest.raises(drill.DrillError, match='disable TLS only'):
        config = _config(drill)
        drill.validate_config(drill.DrillConfig(
            source=config.source,
            target=drill.Endpoint(
                'restore.internal',
                config.target.port,
                config.target.database,
                config.target.user,
                config.target.password_environment,
                'disable',
                config.target.sslrootcert_environment,
            ),
            confirmed_target_database=config.confirmed_target_database,
        ))


@pytest.mark.parametrize(
    ('mutation', 'message'),
    (
        ('duplicate', 'only once'),
        ('equals', 'separate value'),
        ('abbreviation', 'abbreviated'),
    ),
)
def test_cli_rejects_ambiguous_endpoint_option_forms(
    monkeypatch,
    mutation,
    message,
):
    drill = _load_drill_module()
    arguments = _cli_arguments()
    source_host_index = arguments.index('--source-host')
    if mutation == 'duplicate':
        arguments.extend(('--source-host', 'override.internal'))
    elif mutation == 'equals':
        arguments[source_host_index:source_host_index + 2] = [
            '--source-host=override.internal',
        ]
    else:
        arguments[source_host_index] = '--source-h'
    monkeypatch.setattr(drill.os.sys, 'argv', ['drill', *arguments])

    with pytest.raises(drill.DrillError, match=message):
        drill._parse_arguments()


def test_cli_accepts_each_exact_endpoint_option_once(monkeypatch):
    drill = _load_drill_module()
    monkeypatch.setattr(drill.os.sys, 'argv', ['drill', *_cli_arguments()])

    config = drill._parse_arguments()

    assert config.source.host == '127.0.0.1'
    assert config.target.database == DEFAULT_TARGET_DATABASE


def test_restore_drill_requires_disposable_confirmation_and_random_target(
    monkeypatch,
):
    drill = _load_drill_module()
    monkeypatch.setenv(drill.SOURCE_PASSWORD_ENV, 'source-test-password')
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')

    with pytest.raises(drill.DrillError, match='24-32'):
        drill.validate_config(_config(
            drill,
            target_database='changepreneurship_restore_drill_ci',
        ))

    with pytest.raises(
        drill.DrillError,
        match=drill.TARGET_DISPOSABLE_CONFIRMATION_ENV,
    ):
        drill.validate_config(_config(drill))

    monkeypatch.setenv(
        drill.TARGET_DISPOSABLE_CONFIRMATION_ENV,
        'TRUE',
    )
    with pytest.raises(
        drill.DrillError,
        match=drill.TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
    ):
        drill.validate_config(_config(drill))

    monkeypatch.setenv(
        drill.TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
        'TRUE',
    )
    drill.validate_config(_config(drill))


def test_same_cluster_requires_all_disposable_test_attestations(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    monkeypatch.setenv(
        drill.TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
        'true',
    )

    assert drill._validate_cluster_isolation(
        config,
        source_system_identifier='111',
        target_system_identifier='222',
    ) == drill.CLUSTER_ISOLATION_SEPARATE

    with pytest.raises(
        drill.DrillError,
        match=drill.SOURCE_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
    ):
        drill._validate_cluster_isolation(
            config,
            source_system_identifier='111',
            target_system_identifier='111',
        )

    monkeypatch.setenv(
        drill.SOURCE_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
        'true',
    )
    with pytest.raises(
        drill.DrillError,
        match=drill.SAME_CLUSTER_TEST_OPT_IN_ENV,
    ):
        drill._validate_cluster_isolation(
            config,
            source_system_identifier='111',
            target_system_identifier='111',
        )

    monkeypatch.setenv(drill.SAME_CLUSTER_TEST_OPT_IN_ENV, 'true')
    assert drill._validate_cluster_isolation(
        config,
        source_system_identifier='111',
        target_system_identifier='111',
    ) == drill.CLUSTER_ISOLATION_SAME_DISPOSABLE_TEST


def test_same_cluster_test_exception_rejects_remote_endpoints(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    remote_config = drill.DrillConfig(
        source=drill.Endpoint(
            'source.internal',
            config.source.port,
            config.source.database,
            config.source.user,
            config.source.password_environment,
            'verify-full',
            config.source.sslrootcert_environment,
        ),
        target=drill.Endpoint(
            'target.internal',
            config.target.port,
            config.target.database,
            config.target.user,
            config.target.password_environment,
            'verify-full',
            config.target.sslrootcert_environment,
        ),
        confirmed_target_database=config.confirmed_target_database,
    )
    for name in (
        drill.TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
        drill.SOURCE_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
        drill.SAME_CLUSTER_TEST_OPT_IN_ENV,
    ):
        monkeypatch.setenv(name, 'true')

    with pytest.raises(drill.DrillError, match='literal loopback'):
        drill._validate_cluster_isolation(
            remote_config,
            source_system_identifier='111',
            target_system_identifier='111',
        )


def test_cluster_identity_comes_from_pg_control_system(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    queries = []

    def fake_query(endpoint, sql, runtime, database=None):
        queries.append((endpoint, sql, runtime, database))
        return ['7563167047192081281']

    monkeypatch.setattr(drill, '_query', fake_query)
    runtime = _runtime(drill)

    assert drill._cluster_system_identifier(
        config.source,
        runtime,
    ) == '7563167047192081281'
    assert drill._cluster_system_identifier(
        config.target,
        runtime,
        database='postgres',
    ) == '7563167047192081281'
    assert all('pg_control_system' in sql for _endpoint, sql, _runtime, _db in queries)
    assert [database for _endpoint, _sql, _runtime, database in queries] == [
        None,
        'postgres',
    ]


def test_run_rejects_same_cluster_before_target_creation(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    mutations = []
    monkeypatch.setenv(
        drill.TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
        'true',
    )
    monkeypatch.setattr(drill, 'validate_config', lambda _config: None)
    monkeypatch.setattr(
        drill,
        '_resolve_tool_paths',
        lambda: _runtime(drill).tools,
    )
    monkeypatch.setattr(
        drill,
        '_cluster_system_identifier',
        lambda *_args, **_kwargs: 'same-cluster',
    )
    monkeypatch.setattr(
        drill,
        '_create_target',
        lambda *_args, **_kwargs: mutations.append('create'),
    )

    with pytest.raises(
        drill.DrillError,
        match=drill.SOURCE_CLUSTER_DISPOSABLE_CONFIRMATION_ENV,
    ):
        drill.run_drill(config)

    assert mutations == []


def test_restore_drill_uses_a_deterministic_non_sensitive_sentinel():
    drill = _load_drill_module()
    contents = drill.SENTINEL_SQL.decode('utf-8')
    assert drill.SENTINEL_MARKER in contents
    assert f'CREATE SCHEMA {drill.SENTINEL_SCHEMA}' in contents


def test_postgres_tool_paths_preserve_dispatching_symlinks(monkeypatch):
    drill = _load_drill_module()
    lookups = []
    expected_paths = {
        tool: os.path.abspath(os.path.join(str(ROOT), 'tools', tool))
        for tool in drill.POSTGRES_TOOL_NAMES
    }
    common_wrapper = os.path.abspath(
        os.path.join(str(ROOT), 'tools', 'pg_wrapper')
    )

    def fake_which(tool):
        lookups.append(tool)
        return expected_paths[tool]

    monkeypatch.setattr(drill.shutil, 'which', fake_which)
    monkeypatch.setattr(
        drill.os.path,
        'realpath',
        lambda _path: common_wrapper,
    )

    paths = drill._resolve_tool_paths()

    assert lookups == list(drill.POSTGRES_TOOL_NAMES)
    assert paths == expected_paths
    assert common_wrapper not in paths.values()
    assert all(Path(path).is_absolute() for path in paths.values())


def test_database_create_and_drop_use_only_server_arguments(monkeypatch):
    drill = _load_drill_module()
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')
    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        return type('Result', (), {'returncode': 0, 'stdout': ''})()

    monkeypatch.setattr(drill.subprocess, 'run', fake_run)
    endpoint = _config(drill).target
    runtime = _runtime(drill)
    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda _endpoint, _runtime, **_kwargs: None,
    )
    monkeypatch.setattr(
        drill,
        '_target_database_presence',
        lambda _endpoint, _runtime, **_kwargs: (False, False),
    )

    drill._create_target(endpoint, runtime)
    drill._drop_target(
        endpoint,
        runtime,
        expected_oid='4242',
        ownership_token='ownership-token',
    )

    assert [Path(command[0]).name for command in commands] == [
        'createdb',
        'dropdb',
    ]
    assert all('--dbname' not in command for command in commands)
    assert '--template' in commands[0]
    assert 'template0' in commands[0]
    assert all(endpoint.database == command[-1] for command in commands)
    assert all(Path(command[0]).is_absolute() for command in commands)


def test_database_drop_refuses_replaced_target(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = _runtime(drill)
    commands = []
    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda _endpoint, _runtime, **_kwargs: (_ for _ in ()).throw(
            drill.DrillError('target database OID changed before cleanup')
        ),
    )
    monkeypatch.setattr(
        drill,
        '_run_server_tool',
        lambda *args, **kwargs: commands.append((args, kwargs)),
    )

    with pytest.raises(drill.DrillError, match='OID changed'):
        drill._drop_target(
            endpoint,
            runtime,
            expected_oid='created-oid',
            ownership_token='ownership-token',
        )

    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda _endpoint, _runtime, **_kwargs: (_ for _ in ()).throw(
            drill.DrillError('target ownership claim changed before cleanup')
        ),
    )
    with pytest.raises(drill.DrillError, match='ownership claim changed'):
        drill._drop_target(
            endpoint,
            runtime,
            expected_oid='created-oid',
            ownership_token='ownership-token',
        )

    assert commands == []


def test_database_drop_requires_claimed_oid_to_be_absent(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = _runtime(drill)
    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        drill,
        '_run_server_tool',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        drill,
        '_target_database_presence',
        lambda *_args, **_kwargs: (False, True),
    )

    with pytest.raises(drill.DrillError, match='claimed OID still exists'):
        drill._drop_target(
            endpoint,
            runtime,
            expected_oid='4242',
            ownership_token='ownership-token',
        )


def test_client_environment_exposes_only_selected_endpoint_credentials(monkeypatch):
    drill = _load_drill_module()
    monkeypatch.setenv(drill.SOURCE_PASSWORD_ENV, 'source-test-password')
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')
    monkeypatch.setenv(drill.SOURCE_SSLROOTCERT_ENV, '/protected/source-ca.pem')
    monkeypatch.setenv(drill.TARGET_SSLROOTCERT_ENV, '/protected/target-ca.pem')
    monkeypatch.setenv('DATABASE_URL', 'postgresql://production.example/app')
    monkeypatch.setenv('STRIPE_SECRET_KEY', 'must-not-reach-postgres-tools')
    monkeypatch.setenv('PGHOSTADDR', '203.0.113.10')
    monkeypatch.setenv('PGSERVICE', 'unexpected-production-service')
    monkeypatch.setenv('PGPASSFILE', 'unexpected-password-file')

    config = _config(drill)
    source = drill.Endpoint(
        config.source.host,
        config.source.port,
        config.source.database,
        config.source.user,
        config.source.password_environment,
        'verify-full',
        config.source.sslrootcert_environment,
    )
    target = drill.Endpoint(
        config.target.host,
        config.target.port,
        config.target.database,
        config.target.user,
        config.target.password_environment,
        'verify-full',
        config.target.sslrootcert_environment,
    )

    source_environment = drill._command_environment(
        source,
        timeout_seconds=45,
    )
    target_environment = drill._command_environment(
        target,
        timeout_seconds=45,
    )

    assert source_environment['PGPASSWORD'] == 'source-test-password'
    assert source_environment['PGSSLROOTCERT'] == '/protected/source-ca.pem'
    assert target_environment['PGPASSWORD'] == 'target-test-password'
    assert target_environment['PGSSLROOTCERT'] == '/protected/target-ca.pem'
    assert source_environment['PGCONNECT_TIMEOUT'] == '30'
    assert target_environment['PGCONNECT_TIMEOUT'] == '30'

    forbidden = {
        drill.SOURCE_PASSWORD_ENV,
        drill.TARGET_PASSWORD_ENV,
        drill.SOURCE_SSLROOTCERT_ENV,
        drill.TARGET_SSLROOTCERT_ENV,
        'DATABASE_URL',
        'STRIPE_SECRET_KEY',
        'PGHOSTADDR',
        'PGSERVICE',
        'PGPASSFILE',
    }
    assert forbidden.isdisjoint(source_environment)
    assert forbidden.isdisjoint(target_environment)
    allowed = set(drill.CLIENT_ENV_ALLOWLIST) | {
        'PGPASSWORD',
        'PGSSLMODE',
        'PGCONNECT_TIMEOUT',
        'PGAPPNAME',
        'PGSSLROOTCERT',
    }
    assert set(source_environment) <= allowed
    assert set(target_environment) <= allowed


def test_target_claim_binds_oid_to_token_digest_without_exposing_token(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = _runtime(drill)
    ownership_token = 'private-ownership-token'
    queries = []
    verified = []

    monkeypatch.setattr(
        drill,
        '_query',
        lambda _endpoint, sql, _runtime, **kwargs: queries.append(
            (sql, kwargs)
        ) or [],
    )
    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda _endpoint, _runtime, **kwargs: verified.append(kwargs),
    )

    result = drill._claim_target_database(
        endpoint,
        runtime,
        expected_oid='4242',
        ownership_token=ownership_token,
    )

    assert result is None
    assert verified == [{
        'expected_oid': '4242',
        'ownership_token': ownership_token,
    }]
    assert len(queries) == 1
    claim_sql, query_options = queries[0]
    assert 'COMMENT ON DATABASE' in claim_sql
    assert query_options == {'database': 'postgres'}
    assert ownership_token not in claim_sql
    assert hashlib.sha256(ownership_token.encode()).hexdigest() in claim_sql


def test_cleanup_quarantines_verified_target_before_drop_retries(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = _runtime(drill)
    events = []

    drop_attempts = iter((drill.DrillError('database is busy'), None))

    def fake_drop(*_args, **_kwargs):
        events.append('drop')
        error = next(drop_attempts)
        if error is not None:
            raise error

    monkeypatch.setattr(drill, '_drop_target', fake_drop)
    monkeypatch.setattr(
        drill,
        '_quarantine_target',
        lambda *_args, **_kwargs: events.append('quarantine'),
    )

    cleanup_status, cleanup_error = drill._cleanup_target(
        endpoint,
        runtime,
        target_created=True,
        target_claimed=True,
        expected_oid='4242',
        ownership_token='ownership-token',
    )

    assert cleanup_status == 'dropped'
    assert cleanup_error is None
    assert events == ['quarantine', 'drop', 'drop']


def test_unclaimed_target_is_retained_without_destructive_cleanup(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    destructive_calls = []
    monkeypatch.setattr(
        drill,
        '_drop_target',
        lambda *_args, **_kwargs: destructive_calls.append('drop'),
    )
    monkeypatch.setattr(
        drill,
        '_quarantine_target',
        lambda *_args, **_kwargs: destructive_calls.append('quarantine'),
    )

    cleanup_status, cleanup_error = drill._cleanup_target(
        endpoint,
        _runtime(drill),
        target_created=True,
        target_claimed=False,
        expected_oid=None,
        ownership_token='ownership-token',
    )

    assert cleanup_status == 'retained_ambiguous'
    assert isinstance(cleanup_error, drill.DrillError)
    assert 'not safely claimed' in str(cleanup_error)
    assert destructive_calls == []


def test_unknown_target_creation_outcome_is_retained_without_mutation(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    destructive_calls = []
    monkeypatch.setattr(
        drill,
        '_drop_target',
        lambda *_args, **_kwargs: destructive_calls.append('drop'),
    )
    monkeypatch.setattr(
        drill,
        '_quarantine_target',
        lambda *_args, **_kwargs: destructive_calls.append('quarantine'),
    )

    cleanup_status, cleanup_error = drill._cleanup_target(
        endpoint,
        _runtime(drill),
        target_created=None,
        target_claimed=False,
        expected_oid=None,
        ownership_token='ownership-token',
    )

    assert cleanup_status == 'retained_ambiguous'
    assert isinstance(cleanup_error, drill.DrillError)
    assert 'could not be verified' in str(cleanup_error)
    assert destructive_calls == []


def test_exhausted_cleanup_retries_report_verified_quarantine(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = _runtime(drill)
    calls = []
    monkeypatch.setattr(
        drill,
        '_drop_target',
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            drill.DrillError('drop still busy')
        ),
    )
    monkeypatch.setattr(
        drill,
        '_quarantine_target',
        lambda *_args, **_kwargs: calls.append('quarantine'),
    )
    monkeypatch.setattr(
        drill,
        '_target_is_quarantined',
        lambda *_args, **_kwargs: True,
    )

    cleanup_status, cleanup_error = drill._cleanup_target(
        endpoint,
        runtime,
        target_created=True,
        target_claimed=True,
        expected_oid='4242',
        ownership_token='ownership-token',
    )

    assert cleanup_status == 'quarantined'
    assert isinstance(cleanup_error, drill.DrillError)
    assert 'remains quarantined' in str(cleanup_error)
    assert calls == ['quarantine']


def test_cleanup_reserves_deadline_for_each_fallback_stage(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = drill.CommandRuntime(tools={}, deadline=160)
    stage_deadlines = []

    def record_quarantine(_endpoint, stage_runtime, **_kwargs):
        stage_deadlines.append(stage_runtime.deadline)

    def fail_drop(_endpoint, stage_runtime, **_kwargs):
        stage_deadlines.append(stage_runtime.deadline)
        raise drill.DrillError('drop still busy')

    def verify_quarantine(_endpoint, stage_runtime, **_kwargs):
        stage_deadlines.append(stage_runtime.deadline)
        return True

    monkeypatch.setattr(drill, 'monotonic', iter((100, 101, 102, 103)).__next__)
    monkeypatch.setattr(drill, '_quarantine_target', record_quarantine)
    monkeypatch.setattr(drill, '_drop_target', fail_drop)
    monkeypatch.setattr(drill, '_target_is_quarantined', verify_quarantine)

    cleanup_status, cleanup_error = drill._cleanup_target(
        endpoint,
        runtime,
        target_created=True,
        target_claimed=True,
        expected_oid='4242',
        ownership_token='ownership-token',
    )

    assert cleanup_status == 'quarantined'
    assert isinstance(cleanup_error, drill.DrillError)
    assert stage_deadlines == pytest.approx((115, 120.6666666667, 131, 160))
    assert stage_deadlines[0] < runtime.deadline


def test_quarantine_targets_only_the_verified_database_oid(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = _runtime(drill)
    events = []

    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda *_args, **_kwargs: events.append(('verify', '')),
    )
    monkeypatch.setattr(
        drill,
        '_query',
        lambda _endpoint, sql, _runtime, **_kwargs: events.append(
            ('query', sql)
        ) or [],
    )
    monkeypatch.setattr(
        drill,
        '_target_is_quarantined',
        lambda *_args, **_kwargs: True,
    )

    drill._quarantine_target(
        endpoint,
        runtime,
        expected_oid='4242',
        ownership_token='ownership-token',
    )

    assert events[0][0] == 'verify'
    sql = '\n'.join(value for kind, value in events if kind == 'query')
    assert 'ALLOW_CONNECTIONS false' in sql
    assert 'REVOKE CONNECT' in sql
    assert 'pg_terminate_backend' in sql
    assert 'datid = 4242' in sql


def test_quarantine_refuses_ambiguous_claim_before_mutation(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    queries = []
    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            drill.DrillError('target ownership claim changed before cleanup')
        ),
    )
    monkeypatch.setattr(
        drill,
        '_query',
        lambda *_args, **_kwargs: queries.append('query'),
    )

    with pytest.raises(drill.DrillError, match='ownership claim changed'):
        drill._quarantine_target(
            endpoint,
            _runtime(drill),
            expected_oid='4242',
            ownership_token='ownership-token',
        )

    assert queries == []


def test_dump_sha256_excludes_appended_sentinel(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    runtime = _runtime(drill)
    dump_bytes = b'-- deterministic pg_dump bytes\nSELECT 1;\n'
    restored = bytearray()

    class Sink:
        def write(self, block):
            restored.extend(block)

        def close(self):
            return None

    class Process:
        def __init__(self, *, stdout=None, stdin=None):
            self.stdout = stdout
            self.stdin = stdin
            self.returncode = 0

        def wait(self, timeout=None):
            return self.returncode

        def poll(self):
            return self.returncode

        def terminate(self):
            self.returncode = -15

        def kill(self):
            self.returncode = -9

    processes = iter((
        Process(stdout=io.BytesIO(dump_bytes)),
        Process(stdin=Sink()),
    ))
    commands = []

    def fake_popen(command, **_kwargs):
        commands.append(command)
        return next(processes)

    monkeypatch.setenv(drill.SOURCE_PASSWORD_ENV, 'source-test-password')
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')
    monkeypatch.setattr(drill.subprocess, 'Popen', fake_popen)

    checksum = drill._stream_dump_to_target(
        config.source,
        config.target,
        runtime,
    )

    assert checksum == hashlib.sha256(dump_bytes).hexdigest()
    assert restored == dump_bytes + drill.SENTINEL_SQL
    assert commands[0][0] == runtime.tools['pg_dump']
    assert commands[1][0] == runtime.tools['psql']


def test_stream_process_cleanup_never_uses_an_unbounded_wait(monkeypatch):
    drill = _load_drill_module()
    wait_timeouts = []

    class StuckProcess:
        def poll(self):
            return None

        def terminate(self):
            return None

        def kill(self):
            return None

        def wait(self, timeout=None):
            wait_timeouts.append(timeout)
            raise drill.subprocess.TimeoutExpired('postgres-client', timeout)

    monkeypatch.setattr(
        drill,
        'monotonic',
        iter((100, 100.2, 100.6, 100.8)).__next__,
    )
    drill._stop_processes_before_deadline(
        (StuckProcess(), StuckProcess()),
        drill.CommandRuntime(tools={}, deadline=110),
    )

    assert wait_timeouts == pytest.approx((0.8, 0.4, 9.2))
    assert all(timeout is not None for timeout in wait_timeouts)


def test_shared_deadline_decreases_across_queries(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    runtime = _runtime(drill, deadline=110)
    timeouts = []

    def fake_run(_command, **kwargs):
        timeouts.append(kwargs['timeout'])
        return type('Result', (), {'returncode': 0, 'stdout': '0\n'})()

    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')
    monkeypatch.setattr(drill, 'monotonic', iter((100, 102)).__next__)
    monkeypatch.setattr(drill.subprocess, 'run', fake_run)

    assert drill._query(endpoint, 'SELECT 0;', runtime) == ['0']
    assert drill._query(endpoint, 'SELECT 0;', runtime) == ['0']
    assert timeouts == [10, 8]


def test_ambiguous_createdb_failure_probes_for_a_retained_target(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    target_existence = iter((False, True))
    _mock_separate_clusters(monkeypatch, drill)

    monkeypatch.setattr(drill, 'validate_config', lambda _config: None)
    monkeypatch.setattr(
        drill,
        '_resolve_tool_paths',
        lambda: _runtime(drill).tools,
    )
    monkeypatch.setattr(
        drill,
        '_database_identity',
        lambda endpoint, _runtime: endpoint.database,
    )
    monkeypatch.setattr(drill, '_query', lambda *_args, **_kwargs: ['0'])
    monkeypatch.setattr(
        drill,
        '_target_database_exists',
        lambda *_args, **_kwargs: next(target_existence),
    )
    monkeypatch.setattr(
        drill,
        '_alembic_revision',
        lambda _endpoint, _runtime: ('head',),
    )
    monkeypatch.setattr(
        drill,
        '_row_count_fingerprint',
        lambda _endpoint, _runtime: {
            'tables': 0,
            'rows': 0,
            'sequences': 0,
            'checksum': 'empty',
            'counts': {},
            'sequence_states': {},
        },
    )
    monkeypatch.setattr(
        drill,
        '_create_target',
        lambda *_args: (_ for _ in ()).throw(
            drill.DrillError('createdb timed out')
        ),
    )

    with pytest.raises(drill.DrillError, match='not safely claimed') as caught:
        drill.run_drill(config)

    assert caught.value.cleanup_status == 'retained_ambiguous'
    assert list(target_existence) == []


def test_claim_verification_failure_retains_oid_for_cleanup_recheck(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    _mock_separate_clusters(monkeypatch, drill)
    cleanup_arguments = []
    verification_arguments = []

    monkeypatch.setattr(drill, 'validate_config', lambda _config: None)
    monkeypatch.setattr(
        drill,
        '_resolve_tool_paths',
        lambda: _runtime(drill).tools,
    )
    monkeypatch.setattr(
        drill,
        '_database_identity',
        lambda endpoint, _runtime: endpoint.database,
    )
    monkeypatch.setattr(drill, '_query', lambda *_args, **_kwargs: ['0'])
    monkeypatch.setattr(
        drill,
        '_target_database_exists',
        lambda *_args, **_kwargs: False,
    )
    monkeypatch.setattr(
        drill,
        '_alembic_revision',
        lambda _endpoint, _runtime: ('head',),
    )
    monkeypatch.setattr(
        drill,
        '_row_count_fingerprint',
        lambda _endpoint, _runtime: {
            'tables': 0,
            'rows': 0,
            'sequences': 0,
            'checksum': 'empty',
            'counts': {},
            'sequence_states': {},
        },
    )
    monkeypatch.setattr(drill, '_create_target', lambda *_args: None)
    monkeypatch.setattr(
        drill,
        '_database_oid',
        lambda *_args: '4242',
    )
    monkeypatch.setattr(
        drill,
        '_claim_target_database',
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            drill.DrillError('claim confirmation timed out')
        ),
    )
    monkeypatch.setattr(
        drill,
        '_verify_target_claim',
        lambda *_args, **kwargs: verification_arguments.append(kwargs),
    )
    monkeypatch.setattr(
        drill,
        '_cleanup_target',
        lambda *_args, **kwargs: cleanup_arguments.append(kwargs)
        or ('dropped', None),
    )

    with pytest.raises(drill.DrillError, match='claim confirmation timed out'):
        drill.run_drill(config)

    assert len(verification_arguments) == 1
    assert verification_arguments[0]['expected_oid'] == '4242'
    assert len(verification_arguments[0]['ownership_token']) == 64
    assert cleanup_arguments[0]['target_claimed'] is True
    assert cleanup_arguments[0]['expected_oid'] == '4242'


def test_success_result_discloses_live_stream_scope_and_cleanup(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    events = []
    _mock_separate_clusters(monkeypatch, drill)
    fingerprint = {
        'tables': 2,
        'rows': 3,
        'sequences': 1,
        'checksum': 'fingerprint',
        'counts': {'public.example': 3},
        'sequence_states': {'public.example_id_seq': '3|t'},
    }

    monkeypatch.setattr(drill, 'validate_config', lambda _config: None)
    monkeypatch.setattr(
        drill,
        '_resolve_tool_paths',
        lambda: _runtime(drill).tools,
    )
    monkeypatch.setattr(
        drill,
        '_database_identity',
        lambda endpoint, _runtime: endpoint.database,
    )
    monkeypatch.setattr(
        drill,
        '_query',
        lambda _endpoint, sql, _runtime, **_kwargs: (
            [drill.SENTINEL_MARKER] if 'sentinel' in sql else ['0']
        ),
    )
    monkeypatch.setattr(
        drill,
        '_alembic_revision',
        lambda _endpoint, _runtime: ('head',),
    )
    monkeypatch.setattr(
        drill,
        '_row_count_fingerprint',
        lambda _endpoint, _runtime: fingerprint,
    )
    monkeypatch.setattr(
        drill,
        '_create_target',
        lambda _endpoint, _runtime: events.append('create'),
    )
    monkeypatch.setattr(
        drill,
        '_claim_target_database',
        lambda _endpoint, _runtime, **_kwargs: events.append('claim') or '4242',
    )
    monkeypatch.setattr(
        drill,
        '_stream_dump_to_target',
        lambda _source, _target, _runtime: events.append('restore') or 'dump-hash',
    )
    monkeypatch.setattr(
        drill,
        '_cleanup_target',
        lambda *_args, **_kwargs: ('dropped', None),
    )

    result = drill.run_drill(config)

    assert events == ['create', 'claim', 'restore']
    assert result['status'] == 'passed'
    assert result['backup_kind'] == 'live_logical_stream'
    assert result['retained_artifact_verified'] is False
    assert result['ownership_and_acl_verified'] is False
    assert result['cluster_isolation'] == 'separate_clusters'
    assert result['cleanup_status'] == 'dropped'


def test_restore_and_cleanup_failures_are_both_reported(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    _mock_separate_clusters(monkeypatch, drill)
    monkeypatch.setattr(drill, 'validate_config', lambda _config: None)
    monkeypatch.setattr(
        drill,
        '_resolve_tool_paths',
        lambda: _runtime(drill).tools,
    )
    monkeypatch.setattr(
        drill,
        '_database_identity',
        lambda endpoint, _runtime: endpoint.database,
    )
    monkeypatch.setattr(drill, '_query', lambda *_args, **_kwargs: ['0'])
    monkeypatch.setattr(
        drill,
        '_alembic_revision',
        lambda _endpoint, _runtime: ('head',),
    )
    monkeypatch.setattr(
        drill,
        '_row_count_fingerprint',
        lambda _endpoint, _runtime: {
            'tables': 1,
            'rows': 1,
            'sequences': 0,
            'checksum': 'ok',
            'counts': {},
            'sequence_states': {},
        },
    )
    monkeypatch.setattr(drill, '_create_target', lambda *_args: None)
    monkeypatch.setattr(
        drill,
        '_claim_target_database',
        lambda *_args, **_kwargs: 'created-oid',
    )
    monkeypatch.setattr(
        drill,
        '_stream_dump_to_target',
        lambda *_args: (_ for _ in ()).throw(drill.DrillError('restore broke')),
    )
    monkeypatch.setattr(
        drill,
        '_cleanup_target',
        lambda *_args, **_kwargs: (
            'quarantined',
            drill.DrillError('cleanup broke'),
        ),
    )

    with pytest.raises(
        drill.DrillError,
        match='restore broke.*cleanup broke',
    ) as caught:
        drill.run_drill(config)
    assert caught.value.cleanup_status == 'quarantined'
    assert caught.value.target_database == config.target.database


def test_unexpected_operation_failure_is_sanitized_after_cleanup(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    _mock_separate_clusters(monkeypatch, drill)
    secret_detail = 'postgresql://founder:secret@production.internal/app'
    cleanup_calls = []

    monkeypatch.setattr(drill, 'validate_config', lambda _config: None)
    monkeypatch.setattr(
        drill,
        '_resolve_tool_paths',
        lambda: _runtime(drill).tools,
    )
    monkeypatch.setattr(
        drill,
        '_database_identity',
        lambda endpoint, _runtime: endpoint.database,
    )
    monkeypatch.setattr(drill, '_query', lambda *_args, **_kwargs: ['0'])
    monkeypatch.setattr(
        drill,
        '_target_database_exists',
        lambda *_args, **_kwargs: False,
    )
    monkeypatch.setattr(
        drill,
        '_alembic_revision',
        lambda _endpoint, _runtime: ('head',),
    )
    monkeypatch.setattr(
        drill,
        '_row_count_fingerprint',
        lambda _endpoint, _runtime: {
            'tables': 0,
            'rows': 0,
            'sequences': 0,
            'checksum': 'empty',
            'counts': {},
            'sequence_states': {},
        },
    )
    monkeypatch.setattr(drill, '_create_target', lambda *_args: None)
    monkeypatch.setattr(drill, '_database_oid', lambda *_args: '4242')
    monkeypatch.setattr(
        drill,
        '_claim_target_database',
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setattr(
        drill,
        '_stream_dump_to_target',
        lambda *_args: (_ for _ in ()).throw(OSError(secret_detail)),
    )
    monkeypatch.setattr(
        drill,
        '_cleanup_target',
        lambda *_args, **_kwargs: cleanup_calls.append('cleanup')
        or ('dropped', None),
    )

    with pytest.raises(drill.DrillError, match='failed unexpectedly') as caught:
        drill.run_drill(config)

    assert cleanup_calls == ['cleanup']
    assert caught.value.cleanup_status == 'dropped'
    assert secret_detail not in str(caught.value)


def test_main_emits_sanitized_structured_cleanup_failure(monkeypatch, capsys):
    drill = _load_drill_module()
    monkeypatch.setattr(drill, '_parse_arguments', lambda: _config(drill))
    monkeypatch.setattr(
        drill,
        'run_drill',
        lambda _config: (_ for _ in ()).throw(drill.DrillError(
            'restore failed without secret material',
            cleanup_status='retained_ambiguous',
            target_database=DEFAULT_TARGET_DATABASE,
        )),
    )

    assert drill.main() == 1
    captured = capsys.readouterr()
    failure = json.loads(captured.err)

    assert failure == {
        'backup_kind': 'live_logical_stream',
        'cleanup_status': 'retained_ambiguous',
        'error': 'restore failed without secret material',
        'ownership_and_acl_verified': False,
        'retained_artifact_verified': False,
        'status': 'failed',
        'target_database': DEFAULT_TARGET_DATABASE,
    }
    assert captured.out == ''


def test_main_sanitizes_unexpected_failures_without_a_traceback(
    monkeypatch,
    capsys,
):
    drill = _load_drill_module()
    secret_detail = 'postgresql://founder:secret@production.internal/app'
    monkeypatch.setattr(drill, '_parse_arguments', lambda: _config(drill))
    monkeypatch.setattr(
        drill,
        'run_drill',
        lambda _config: (_ for _ in ()).throw(OSError(secret_detail)),
    )

    assert drill.main() == 1
    captured = capsys.readouterr()
    failure = json.loads(captured.err)

    assert failure['status'] == 'failed'
    assert failure['cleanup_status'] == 'retained_ambiguous'
    assert failure['error'] == 'backup/restore drill failed unexpectedly'
    assert secret_detail not in captured.err
    assert 'Traceback' not in captured.err
    assert captured.out == ''


def test_restore_runbook_and_ci_execute_the_guarded_drill():
    runbook = (ROOT / 'docs' / 'OPERATOR_RUNBOOK.md').read_text(encoding='utf-8')
    workflow = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    ignore = (ROOT / '.gitignore').read_text(encoding='utf-8')
    drill_step = workflow.split(
        '- name: Run guarded PostgreSQL backup and restore drill',
        1,
    )[1].split('\n      - ', 1)[0]

    assert 'scripts/postgres_backup_restore_drill.py' in runbook
    assert '--confirm-target-database' in runbook
    assert 'BACKUP_DRILL_SOURCE_PASSWORD' in runbook
    assert 'developer machine or a shared test environment' in runbook
    assert 'postgres_backup_restore_drill.py' in workflow
    assert 'changepreneurship_restore_drill_ci' in workflow
    assert 'secrets.token_hex(12)' in workflow
    for confirmation in (
        'BACKUP_DRILL_TARGET_CONFIRMED_DISPOSABLE',
        'BACKUP_DRILL_TARGET_CLUSTER_CONFIRMED_DISPOSABLE',
        'BACKUP_DRILL_SOURCE_CLUSTER_CONFIRMED_DISPOSABLE',
        'BACKUP_DRILL_ALLOW_SAME_CLUSTER_FOR_DISPOSABLE_TESTS',
    ):
        assert workflow.count(confirmation) == 1
        assert f"{confirmation}: 'true'" in drill_step
    assert '--source-host 127.0.0.1' in drill_step
    assert '--source-port 5432' in drill_step
    assert '--target-host 127.0.0.1' in drill_step
    assert '--target-port 5432' in drill_step
    assert '--host 127.0.0.1' in drill_step
    assert '--port 5432' in drill_step
    assert '--source-sslmode disable' in workflow
    assert 'restore-fixture-✓-مرحبا' in workflow
    assert 'timeout-minutes: 30' in workflow
    assert 'streams `pg_dump` into a confirmed disposable target' in runbook
    assert 'backup_kind: live_logical_stream' in runbook
    assert 'graphify-out/' in ignore
