import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts' / 'postgres_backup_restore_drill.py'


def _load_drill_module():
    spec = importlib.util.spec_from_file_location('postgres_backup_restore_drill', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _config(module, *, source_database='changepreneurship_ci_source',
            target_database='changepreneurship_restore_drill_ci',
            confirmed_target_database='changepreneurship_restore_drill_ci'):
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


def test_restore_drill_rejects_unsafe_or_ambiguous_targets(monkeypatch):
    drill = _load_drill_module()
    monkeypatch.setenv(drill.SOURCE_PASSWORD_ENV, 'source-test-password')
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')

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
            confirmed_target_database='changepreneurship_restore_drill_wrong',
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


def test_restore_drill_uses_a_deterministic_non_sensitive_sentinel():
    drill = _load_drill_module()
    contents = drill.SENTINEL_SQL.decode('utf-8')
    assert drill.SENTINEL_MARKER in contents
    assert f'CREATE SCHEMA {drill.SENTINEL_SCHEMA}' in contents


def test_database_create_and_drop_use_only_server_arguments(monkeypatch):
    drill = _load_drill_module()
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')
    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        return type('Result', (), {'returncode': 0, 'stdout': ''})()

    monkeypatch.setattr(drill.subprocess, 'run', fake_run)
    endpoint = _config(drill).target
    monkeypatch.setattr(
        drill, '_database_identity', lambda _endpoint: endpoint.database,
    )
    monkeypatch.setattr(drill, '_database_oid', lambda _endpoint: '4242')
    monkeypatch.setattr(
        drill, '_ownership_marker', lambda _endpoint: 'ownership-token',
    )

    drill._create_target(endpoint)
    drill._drop_target(
        endpoint,
        expected_oid='4242',
        ownership_token='ownership-token',
    )

    assert [command[0] for command in commands] == ['createdb', 'dropdb']
    assert all('--dbname' not in command for command in commands)
    assert '--template' in commands[0]
    assert 'template0' in commands[0]
    assert all(endpoint.database == command[-1] for command in commands)


def test_database_drop_refuses_replaced_target(monkeypatch):
    drill = _load_drill_module()
    endpoint = _config(drill).target
    commands = []
    monkeypatch.setattr(
        drill, '_database_identity', lambda _endpoint: endpoint.database,
    )
    monkeypatch.setattr(drill, '_database_oid', lambda _endpoint: 'replacement-oid')
    monkeypatch.setattr(
        drill, '_ownership_marker', lambda _endpoint: 'ownership-token',
    )
    monkeypatch.setattr(
        drill,
        '_run_server_tool',
        lambda *args, **kwargs: commands.append((args, kwargs)),
    )

    with pytest.raises(drill.DrillError, match='OID changed'):
        drill._drop_target(
            endpoint,
            expected_oid='created-oid',
            ownership_token='ownership-token',
        )

    monkeypatch.setattr(drill, '_database_oid', lambda _endpoint: 'created-oid')
    monkeypatch.setattr(
        drill, '_ownership_marker', lambda _endpoint: 'replacement-token',
    )
    with pytest.raises(drill.DrillError, match='ownership marker changed'):
        drill._drop_target(
            endpoint,
            expected_oid='created-oid',
            ownership_token='ownership-token',
        )

    assert commands == []


def test_client_environment_discards_ambient_libpq_routing(monkeypatch):
    drill = _load_drill_module()
    monkeypatch.setenv(drill.TARGET_PASSWORD_ENV, 'target-test-password')
    monkeypatch.setenv('PGHOSTADDR', '203.0.113.10')
    monkeypatch.setenv('PGSERVICE', 'unexpected-production-service')
    monkeypatch.setenv('PGPASSFILE', 'unexpected-password-file')
    monkeypatch.setenv(drill.COMMAND_TIMEOUT_ENV, '45')

    environment = drill._command_environment(_config(drill).target)

    assert environment['PGPASSWORD'] == 'target-test-password'
    assert environment['PGSSLMODE'] == 'disable'
    assert environment['PGCONNECT_TIMEOUT'] == '30'
    assert 'PGHOSTADDR' not in environment
    assert 'PGSERVICE' not in environment
    assert 'PGPASSFILE' not in environment


def test_restore_and_cleanup_failures_are_both_reported(monkeypatch):
    drill = _load_drill_module()
    config = _config(drill)
    monkeypatch.setattr(drill, 'validate_config', lambda _config: None)
    monkeypatch.setattr(drill.shutil, 'which', lambda _tool: 'available')
    monkeypatch.setattr(
        drill, '_database_identity', lambda endpoint: endpoint.database,
    )
    monkeypatch.setattr(drill, '_database_oid', lambda _endpoint: 'created-oid')
    monkeypatch.setattr(drill, '_create_ownership_marker', lambda *_args: None)
    monkeypatch.setattr(drill, '_query', lambda *_args, **_kwargs: ['0'])
    monkeypatch.setattr(drill, '_alembic_revision', lambda _endpoint: ('head',))
    monkeypatch.setattr(
        drill,
        '_row_count_fingerprint',
        lambda _endpoint: {'tables': 1, 'rows': 1, 'checksum': 'ok', 'counts': {}},
    )
    monkeypatch.setattr(drill, '_create_target', lambda _endpoint: None)
    monkeypatch.setattr(
        drill,
        '_stream_dump_to_target',
        lambda *_args: (_ for _ in ()).throw(drill.DrillError('restore broke')),
    )
    monkeypatch.setattr(
        drill,
        '_drop_target',
        lambda _endpoint, **_kwargs: (
            _ for _ in ()
        ).throw(drill.DrillError('cleanup broke')),
    )

    with pytest.raises(drill.DrillError, match='restore broke.*cleanup broke'):
        drill.run_drill(config)


def test_restore_runbook_and_ci_execute_the_guarded_drill():
    runbook = (ROOT / 'docs' / 'OPERATOR_RUNBOOK.md').read_text(encoding='utf-8')
    workflow = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    ignore = (ROOT / '.gitignore').read_text(encoding='utf-8')

    assert 'scripts/postgres_backup_restore_drill.py' in runbook
    assert '--confirm-target-database' in runbook
    assert 'BACKUP_DRILL_SOURCE_PASSWORD' in runbook
    assert 'developer machine or a shared test environment' in runbook
    assert 'postgres_backup_restore_drill.py' in workflow
    assert 'changepreneurship_restore_drill_ci' in workflow
    assert '--source-sslmode disable' in workflow
    assert 'restore-fixture-✓-مرحبا' in workflow
    assert 'timeout-minutes: 30' in workflow
    assert 'streams the dump directly' in runbook
    assert 'graphify-out/' in ignore
