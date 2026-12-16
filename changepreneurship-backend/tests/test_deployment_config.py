import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = ROOT / 'changepreneurship-backend'
TEST_FERNET_KEY = base64.urlsafe_b64encode(
    b'ci-only-fernet-key-not-prod-0001'
).decode('ascii')
REMINDER_WORKER_ENVIRONMENT_KEYS = {
    'ALLOWED_ORIGINS',
    'DATABASE_URL',
    'ENCRYPTION_KEY',
    'FLASK_ENV',
    'OPERATOR_SAFETY_STOP',
    'PYTHONDONTWRITEBYTECODE',
    'PYTHONUNBUFFERED',
    'REDIS_URL',
    'SECRET_KEY',
    'UPLOAD_MALWARE_SCANNER',
    'UPLOAD_MALWARE_SCANNER_HOST',
    'UPLOAD_MALWARE_SCANNER_PORT',
    'UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS',
}
RENDER_PROTECTED_ENVIRONMENT_KEYS = {
    'ALLOWED_ORIGINS',
    'DATABASE_URL',
    'ENCRYPTION_KEY',
    'OPERATOR_SAFETY_STOP',
    'REDIS_URL',
    'SECRET_KEY',
    'UPLOAD_MALWARE_SCANNER_HOST',
}


def _resolved_production_compose():
    environment = os.environ.copy()
    environment.pop('COMPOSE_ENV_FILES', None)
    environment.pop('REDISINSIGHT_ENCRYPTION_KEY', None)
    environment.update({
        'COMPOSE_DISABLE_ENV_FILE': 'true',
        'POSTGRES_PASSWORD': 'ci-postgres-password',
        'REDIS_PASSWORD': 'ci-redis-password',
        'SECRET_KEY': 'ci-secret-key-not-for-production',
        'ENCRYPTION_KEY': TEST_FERNET_KEY,
        'OPERATOR_SAFETY_STOP': 'external_actions',
        'ALLOWED_ORIGINS': 'https://changepreneurship.example.test',
        'CADDY_ADMIN_HASH': (
            '$2a$14$KjI0n7NUORLNQIYRVQO6OuqOATGKXpuLOtNfjr0D0jmdtBRJNSAuG'
        ),
        'E2E_POSTGRES_PASSWORD': 'ci-e2e-postgres-password',
        'E2E_REDIS_PASSWORD': 'ci-e2e-redis-password',
        'E2E_SECRET_KEY': 'ci-e2e-secret-key-not-for-production',
        'E2E_ENCRYPTION_KEY': TEST_FERNET_KEY,
        'E2E_SANDBOX_WEBHOOK_SECRET': (
            'ci-e2e-sandbox-webhook-secret-not-for-production'
        ),
    })
    result = subprocess.run(
        ['docker', 'compose', '-f', 'docker-compose.yml', 'config', '--format', 'json'],
        cwd=ROOT,
        env=environment,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_caddy_hostname_is_configurable_through_compose():
    caddyfile = (ROOT / 'Caddyfile').read_text(encoding='utf-8')
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')

    assert '{$CADDY_SITE_ADDRESS:changepreneurship.duckdns.org}' in caddyfile
    assert 'CADDY_SITE_ADDRESS: ${CADDY_SITE_ADDRESS:-changepreneurship.duckdns.org}' in compose


def test_production_backend_requires_encryption_key_from_environment():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    backend_block = compose.split('  backend:', 1)[1].split('  e2e-config-guard:', 1)[0]

    assert 'ENCRYPTION_KEY: ${ENCRYPTION_KEY:?' in backend_block


def test_canonical_compose_injects_only_the_reachable_groq_ai_path():
    resolved_services = _resolved_production_compose()['services']
    provider_prefixes = (
        'LLM_',
        'GROQ_',
        'OPENAI_',
        'ANTHROPIC_',
        'GEMINI_',
        'MISTRAL_',
        'OLLAMA_',
        'AZURE_OPENAI_',
    )
    expected_provider_settings = {
        'LLM_PROVIDER',
        'LLM_MODEL',
        'LLM_INPUT_EUR_PER_M_TOKEN',
        'LLM_OUTPUT_EUR_PER_M_TOKEN',
        'GROQ_API_KEY',
    }

    for service_name in ('backend', 'action-worker'):
        environment = resolved_services[service_name]['environment']
        provider_settings = {
            name for name in environment
            if name == 'USE_LLM' or name.startswith(provider_prefixes)
        }
        assert provider_settings == expected_provider_settings
        assert environment['LLM_PROVIDER'] == 'groq'


def test_production_postgres_healthcheck_uses_configured_database_identity():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    postgres_block = compose.split('  postgres:', 1)[1].split('  # Redis Cache', 1)[0]

    assert '$${POSTGRES_USER}' in postgres_block
    assert '$${POSTGRES_DB}' in postgres_block
    assert 'pg_isready -U admin -d changepreneurship' not in postgres_block


def test_render_blocks_every_service_rollout_on_migrations_and_required_checks():
    render = (ROOT / 'changepreneurship-backend' / 'render.yaml').read_text(
        encoding='utf-8'
    )
    dockerfile = (ROOT / 'changepreneurship-backend' / 'Dockerfile').read_text(
        encoding='utf-8'
    )
    operator_runbook = (ROOT / 'docs' / 'OPERATOR_RUNBOOK.md').read_text(
        encoding='utf-8'
    )
    release_runbook = (ROOT / 'docs' / 'RELEASE_CANARY_ROLLBACK.md').read_text(
        encoding='utf-8'
    )
    deployment_runbook = (
        ROOT / 'docs' / 'DEPLOYMENT_VERIFICATION_RUNBOOK.md'
    ).read_text(encoding='utf-8')

    stripe_identity_gate = (
        'python migrate_upgrade.py && python -m flask --app src.main '
        'backfill-stripe-purchase-identities'
    )
    assert render.count(f'preDeployCommand: "{stripe_identity_gate}"') == 3
    assert render.count('autoDeployTrigger: checksPass') == 3
    assert 'startCommand: "gunicorn src.main:app"' in render
    assert 'startCommand: "python -m src.services.action_queue_worker"' in render
    assert (
        'startCommand: "python -m src.services.notification_reminder_worker"'
        in render
    )
    assert render.count('type: worker') == 2
    assert render.count('plan: starter') == 3
    assert render.count('fromGroup: changepreneurship-production') == 3
    group_block = render.split('envVarGroups:', 1)[1].split('\nservices:', 1)[0]
    assert 'sync: false' not in group_block

    service_blocks = {}
    for block in re.split(r'(?m)(?=^  - type: )', render.split('\nservices:', 1)[1]):
        name = re.search(r'(?m)^    name: ([^\s]+)\s*$', block)
        if name:
            service_blocks[name.group(1)] = block

    assert set(service_blocks) == {
        'changepreneurship-backend',
        'changepreneurship-action-worker',
        'changepreneurship-notification-reminder-worker',
    }
    for service_name, service_block in service_blocks.items():
        assert f'preDeployCommand: "{stripe_identity_gate}"' in service_block
        assert 'autoDeployTrigger: checksPass' in service_block
        for key in RENDER_PROTECTED_ENVIRONMENT_KEYS:
            declaration = rf'(?m)^      - key: {re.escape(key)}\n        sync: false$'
            assert len(re.findall(declaration, service_block)) == 1, (
                f'{service_name} must declare protected Render value {key} exactly once'
            )
    assert 'healthCheckPath: /api/readiness' in service_blocks[
        'changepreneurship-backend'
    ]
    for worker_name in (
        'changepreneurship-action-worker',
        'changepreneurship-notification-reminder-worker',
    ):
        assert 'healthCheckPath:' not in service_blocks[worker_name]
    gunicorn_conf = (ROOT / 'changepreneurship-backend' / 'gunicorn.conf.py').read_text(
        encoding='utf-8'
    )
    assert f'{stripe_identity_gate} && gunicorn -c gunicorn.conf.py wsgi:app' in dockerfile
    assert 'bind = "0.0.0.0:5000"' in gunicorn_conf
    operator_runbook_flat = ' '.join(operator_runbook.split())
    release_runbook_flat = ' '.join(release_runbook.split())
    assert 'web service and both workers' in operator_runbook_flat
    assert 'PostgreSQL advisory' in operator_runbook_flat
    assert 'concurrent Render hooks' in operator_runbook_flat
    assert 'web service and both workers each run' in release_runbook_flat
    assert 'advisory-lock-serialized migrator' in release_runbook_flat
    identity_command = (
        'python -m flask --app src.main backfill-stripe-purchase-identities'
    )
    for runbook in (
        operator_runbook,
        release_runbook,
        deployment_runbook,
    ):
        assert identity_command in runbook
        assert 'STRIPE_VERIFICATION_RUNBOOK.md' in runbook


def test_production_compose_runs_clamav_and_the_action_worker_after_readiness():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    backend_block = compose.split('  backend:', 1)[1].split('  action-worker:', 1)[0]
    worker_block = compose.split('  action-worker:', 1)[1].split('  # The Playwright profile', 1)[0]

    clamav_block = compose.split('  clamav:', 1)[1].split('  # Flask Backend', 1)[0]
    assert 'context: ./clamav' in clamav_block
    assert 'clamav_data:/var/lib/clamav' in clamav_block
    assert '"clamdscan", "--config-file=/etc/clamav/clamd.conf", "--ping", "1"' in clamav_block
    assert '    ports:' not in clamav_block
    assert 'UPLOAD_MALWARE_SCANNER: clamav' in backend_block
    assert 'UPLOAD_MALWARE_SCANNER_HOST: clamav' in backend_block
    assert '      clamav:\n        condition: service_healthy' in backend_block
    assert 'command: ["python", "-m", "src.services.action_queue_worker"]' in worker_block
    assert 'environment: *backend-environment' in worker_block
    for smtp_guardrail in (
        'SMTP_SUPPRESSION_LIST_SHA256',
        'SMTP_RECIPIENT_DAILY_LIMIT',
        'SMTP_CONNECTION_DAILY_LIMIT',
    ):
        assert f'{smtp_guardrail}: ${{{smtp_guardrail}:-}}' in backend_block
    assert '      backend:\n        condition: service_healthy' in worker_block
    assert '      redis:\n        condition: service_healthy' in worker_block
    assert "changepreneurship:action_worker_heartbeat" in worker_block


def test_production_compose_runs_reminder_worker_after_migrated_backend_readiness():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    reminder_block = compose.split('  notification-reminder-worker:', 1)[1].split(
        '  # The Playwright profile', 1,
    )[0]
    reminder_environment = _resolved_production_compose()['services'][
        'notification-reminder-worker'
    ]['environment']

    assert 'command: ["python", "-m", "src.services.notification_reminder_worker"]' in reminder_block
    assert set(reminder_environment) == REMINDER_WORKER_ENVIRONMENT_KEYS
    assert reminder_environment['FLASK_ENV'] == 'production'
    assert reminder_environment['OPERATOR_SAFETY_STOP'] == 'external_actions'
    assert '      backend:\n        condition: service_healthy' in reminder_block

    startup_environment = {
        key: str(value) for key, value in reminder_environment.items()
    }
    for key in (
        'COMSPEC', 'PATH', 'PATHEXT', 'PYTHONPATH', 'SYSTEMROOT', 'TEMP', 'TMP',
        'WINDIR',
    ):
        if value := os.environ.get(key):
            startup_environment[key] = value
    startup_environment['FLASK_SKIP_DOTENV'] = '1'
    result = subprocess.run(
        [sys.executable, '-c', 'import src.main'],
        cwd=BACKEND_ROOT,
        env=startup_environment,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        # Importing the complete Flask application is intentionally exercised
        # under the production Compose environment; allow slower Windows/CI
        # workers more than the 15s local startup observed under load.
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr + result.stdout


def test_optional_operator_and_dev_images_are_immutable_and_profile_scoped():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    redisinsight_block = compose.split('  redisinsight:', 1)[1].split(
        '  # Mailpit', 1,
    )[0]
    mailpit_block = compose.split('  mailhog:', 1)[1].split(
        '  # Playwright E2E', 1,
    )[0]

    assert 'context: ./redisinsight' in redisinsight_block
    assert 'RI_PROXY_PATH: /redis-ui' in redisinsight_block
    redisinsight_environment = _resolved_production_compose()['services']['redisinsight']['environment']
    assert redisinsight_environment['RI_ENCRYPTION_KEY'] == f'{TEST_FERNET_KEY}:redisinsight'
    recipe = (ROOT / 'redisinsight/Dockerfile').read_text(encoding='utf-8')
    assert len(re.findall(r'^FROM alpine:\S+@sha256:[0-9a-f]{64}', recipe, re.MULTILINE)) == 2
    assert len(re.findall(r'^ADD --checksum=sha256:[0-9a-f]{64} https://', recipe, re.MULTILINE)) == 2
    caddy = (ROOT / 'Caddyfile').read_text(encoding='utf-8')
    assert 'uri strip_prefix /redis-ui' not in caddy
    admin = caddy.split('handle /redis-ui/* {', 1)[1].split('    }\n\n', 1)[0]
    assert 'basicauth' in admin and 'reverse_proxy redisinsight:5540' in admin
    assert ':latest' not in redisinsight_block
    assert (
        'image: axllent/mailpit:v1.35.1@sha256:'
        '1f1a10999bb1ff72519f4d2693b1e08d878dd90f3beeb6abb5ecf1889f960721'
    ) in mailpit_block
    assert 'profiles: ["dev-tools"]' in mailpit_block
    assert '"127.0.0.1:8025:8025"' in mailpit_block
    assert 'MP_DISABLE_VERSION_CHECK: "true"' in mailpit_block
    assert ':latest' not in mailpit_block
    assert re.search(
        r'^\s+image:\s+\S+:latest(?:\s|$)',
        compose,
        re.MULTILINE,
    ) is None


def test_playwright_fixture_stack_isolated_from_production_and_artifacts_are_redirected():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')

    assert 'postgres-e2e:' in compose
    assert 'redis-e2e:' in compose
    assert 'backend-e2e:' in compose
    assert 'action-worker-e2e:' in compose
    assert 'frontend-e2e:' in compose
    assert 'DATABASE_URL: postgresql://e2e@postgres-e2e:5432/changepreneurship_e2e' in compose
    fixture_block = compose.split('  fixture-seed:', 1)[1].split('  # React Frontend', 1)[0]
    assert '@postgres-e2e:' in fixture_block
    assert '@postgres:' not in fixture_block
    assert 'target: e2e-fixtures' in fixture_block
    assert 'python /app/seed_demo_full.py' in fixture_block
    assert 'python /app/seed_draft_phase3.py' in fixture_block
    assert 'python /app/seed_action_lifecycle.py' in fixture_block
    e2e_block = compose.split('  e2e-config-guard:', 1)[1].split('  # React Frontend', 1)[0]
    assert 'e2e-network' in e2e_block
    assert '- changepreneurship-network' not in e2e_block
    assert 'BASE_URL: http://frontend-e2e' in compose
    assert './graphify-out/playwright-report:/app/playwright-report' in compose
    assert './graphify-out/test-results:/app/test-results' in compose
    assert './graphify-out/screenshots:/app/screenshots' in compose
    assert 'SANDBOX_RECEIVE_URL: http://backend-e2e:5000/api/v1/sandbox/receive' in compose
    playwright_block = compose.split('  playwright:', 1)[1].split(
        '\nnetworks:', 1,
    )[0]
    assert 'profiles: ["e2e"]' in playwright_block
    assert '      - e2e-network' in playwright_block
    assert 'changepreneurship-network' not in playwright_block
    assert './playwright/tests:/app/tests:ro' in playwright_block
    assert './playwright/tests/__snapshots__' not in playwright_block
    assert './playwright/tests/visual.spec.js-snapshots' not in playwright_block
    assert (
        './changepreneurship-backend:/workspace/changepreneurship-backend:ro'
        not in playwright_block
    )
    for mount in (
        './changepreneurship-backend/src:/workspace/changepreneurship-backend/src:ro',
        './changepreneurship-backend/tests/test_value_zone_service.py:'
        '/workspace/changepreneurship-backend/tests/test_value_zone_service.py:ro',
        './changepreneurship-backend/migrations/versions:'
        '/workspace/changepreneurship-backend/migrations/versions:ro',
        './changepreneurship-backend/canonical_state_contract.md:'
        '/workspace/changepreneurship-backend/canonical_state_contract.md:ro',
        './changepreneurship-backend/migrate_upgrade.py:'
        '/workspace/changepreneurship-backend/migrate_upgrade.py:ro',
        './changepreneurship-backend/PHASE_GATE_MATRIX.md:'
        '/workspace/changepreneurship-backend/PHASE_GATE_MATRIX.md:ro',
    ):
        assert mount in playwright_block
    assert './changepreneurship-backend/tests:/workspace/changepreneurship-backend/tests:ro' not in playwright_block
    assert './changepreneurship-backend/migrations:/workspace/changepreneurship-backend/migrations:ro' not in playwright_block
    assert '      action-worker-e2e:\n        condition: service_healthy' in playwright_block
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')
    assert 'build fixture-seed action-worker-e2e playwright' in wrapper
    assert 'docker exec changepreneurship-backend' not in wrapper
    assert "@('run', '--rm')" in wrapper
    snapshot_override = re.search(
        r'(?ms)^    if \(\$UpdateSnapshots\) \{\n'
        r'(?:(?!^    \}).)*visual\.spec\.js-snapshots:rw'
        r'(?:(?!^    \}).)*^    \}$',
        wrapper,
    )
    assert snapshot_override, 'writable snapshot mount must stay update-only'
    assert 'docker @composeArgs @playwrightRunArgs' in wrapper


def test_sandbox_signing_secret_is_wired_without_a_committed_value():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')

    assert 'SANDBOX_WEBHOOK_SECRET: ${SANDBOX_WEBHOOK_SECRET:-}' in compose
    assert compose.count(
        '\n      SANDBOX_WEBHOOK_SECRET: ${E2E_SANDBOX_WEBHOOK_SECRET}'
    ) == 2
    assert 'E2E_SANDBOX_WEBHOOK_SECRET must contain at least 32 bytes' in compose
    assert (
        'E2E_SANDBOX_WEBHOOK_SECRET: '
        'ci-e2e-sandbox-webhook-secret-not-for-production'
    ) in ci
    assert 'E2E_SANDBOX_WEBHOOK_SECRET' in wrapper


def test_dependency_updates_are_reviewed_on_main_every_calendar_day():
    import yaml
    updates = yaml.safe_load((ROOT / '.github/dependabot.yml').read_text(encoding='utf-8'))['updates']
    assert len(updates) == 8
    assert {update['package-ecosystem'] for update in updates} == {'docker', 'docker-compose', 'npm', 'pip', 'github-actions'}
    assert len({(update['package-ecosystem'], update['directory']) for update in updates}) == len(updates)
    for update in updates:
        assert update['target-branch'] == 'main'
        assert update['schedule'] == {'interval': 'cron', 'cronjob': '0 7 * * *', 'timezone': 'Europe/Amsterdam'}
        assert update['open-pull-requests-limit'] >= 0


def test_frontend_shipping_and_ci_runtimes_satisfy_locked_router_engine():
    import yaml

    lockfile = (ROOT / 'changepreneurship-enhanced' / 'pnpm-lock.yaml').read_text(encoding='utf-8')
    manifest = json.loads((ROOT / 'changepreneurship-enhanced' / 'package.json').read_text(encoding='utf-8'))
    dockerfile = (ROOT / 'changepreneurship-enhanced' / 'Dockerfile').read_text(encoding='utf-8')
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    mvp_ci = (ROOT / '.github' / 'workflows' / 'mvp-infra-checks.yml').read_text(encoding='utf-8')

    # pnpm 12 also locks its own toolchain in a separate YAML document. Resolve
    # the actual application importer instead of accepting any engine anywhere
    # in the file or hard-coding a router release that becomes stale on update.
    application_lock = next(
        document for document in yaml.safe_load_all(lockfile)
        if 'react-router' in document.get('importers', {}).get('.', {}).get('dependencies', {})
    )
    router = application_lock['importers']['.']['dependencies']['react-router']
    assert router['specifier'] == manifest['dependencies']['react-router']
    router_version = router['version'].split('(', 1)[0]
    router_engine = application_lock['packages'][f'react-router@{router_version}']['engines']['node']
    minimum_node = re.fullmatch(r'>=(\d+\.\d+\.\d+)', router_engine)
    assert minimum_node, f'Explicitly review unsupported Node engine expression: {router_engine}'
    shipping_node = re.search(r'\bnodejs-current=(\d+\.\d+\.\d+)-r\d+\b', dockerfile)
    assert shipping_node
    assert tuple(map(int, shipping_node.group(1).split('.'))) >= tuple(map(int, minimum_node.group(1).split('.')))
    assert re.search(
        r'^FROM alpine:3\.25\.0@sha256:[0-9a-f]{64} AS frontend-toolchain$',
        dockerfile,
        re.MULTILINE,
    )
    # Upstream calls 1.31 mainline, not stable. Keep the reviewed stable
    # release, Alpine series and verified multi-platform index together.
    assert (
        'FROM nginx:1.30.9-alpine3.24-slim@sha256:'
        '2192246648c6f5e77d39051cc572201eca0eb006a4bad0347eeab4768415b682'
        ' AS runtime'
    ) in dockerfile.splitlines()
    assert 'apk upgrade --no-cache' not in dockerfile
    for package_pin in (
        'alpine-release=3.24.4-r0',
        'apk-tools=3.0.12-r0',
        'ca-certificates-bundle=20261020-r0',
        'libapk=3.0.12-r0',
        'libcrypto3=3.5.10-r0',
        'libssl3=3.5.10-r0',
        'tzdata=2026f-r0',
    ):
        assert package_pin in dockerfile
    pnpm_version = manifest['packageManager'].removeprefix('pnpm@').split('+', 1)[0]
    assert f'exe.$platform-{pnpm_version}.tgz' in dockerfile
    assert f'test "$(pnpm --version)" = "{pnpm_version}"' in dockerfile
    assert 'sha512sum -c -' in dockerfile
    assert 'FROM frontend-toolchain AS build' in dockerfile
    import yaml
    for workflow_name in ('ci.yml', 'compliance.yml', 'mvp-infra-checks.yml'):
        workflow = yaml.safe_load((ROOT / '.github/workflows' / workflow_name).read_text(encoding='utf-8'))
        setups = [step for job in workflow['jobs'].values() for step in job.get('steps', [])
                  if step.get('uses', '').startswith('pnpm/action-setup@')]
        assert setups, f'{workflow_name} must install the declared package manager'
        for step in setups:
            assert step['with']['package_json_file'] == 'changepreneurship-enhanced/package.json'
            assert 'version' not in step['with'], f'{workflow_name} must not override packageManager'
    assert f"node-version: '{shipping_node.group(1)}'" in ci
    assert f"node-version: '{shipping_node.group(1)}'" in mvp_ci


def test_compliance_node_setup_and_base_match_the_shipping_frontend():
    """Guard the host audit and materialized-image provenance against drift."""
    import yaml

    dockerfile = (ROOT / 'changepreneurship-enhanced' / 'Dockerfile').read_text(encoding='utf-8')
    shipping = re.search(
        r'^FROM (alpine:3\.25\.0@sha256:[0-9a-f]{64}) AS frontend-toolchain$',
        dockerfile,
        re.MULTILINE,
    )
    assert shipping
    reference = shipping.group(1)
    version = re.search(r'\bnodejs-current=(\d+\.\d+\.\d+)-r\d+\b', dockerfile).group(1)
    workflow = yaml.safe_load((ROOT / '.github/workflows/compliance.yml').read_text(encoding='utf-8'))
    steps = [step for job in workflow['jobs'].values() for step in job.get('steps', [])]
    setups = [step for step in steps if step.get('uses', '').startswith('actions/setup-node@')]
    materializations = [step for step in steps if step.get('name') == 'Materialize canonical Alpine release inputs']
    assert setups and materializations
    assert all(step['with']['node-version'] == version for step in setups)
    assert all(step['env']['NODE_BASE_IMAGE'] == reference for step in materializations)


def test_ci_compose_key_is_valid_and_e2e_suite_uses_isolated_wrapper():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    compose_job = ci.split('  compose-config:', 1)[1].split('\n\n  e2e-smoke:', 1)[0]
    compose_step = ci.split(
        '      - name: Validate pinned production Compose configuration', 1,
    )[1].split('\n\n  e2e-smoke:', 1)[0]
    e2e_job = ci.split('  e2e-smoke:', 1)[1]
    expected_literal = '{' + ', '.join(
        repr(key) for key in sorted(REMINDER_WORKER_ENVIRONMENT_KEYS)
    ) + '}'

    assert len(base64.urlsafe_b64decode(TEST_FERNET_KEY)) == 32
    assert 'Generate disposable Compose encryption key' in compose_job
    assert 'urlsafe_b64encode(secrets.token_bytes(32))' in compose_job
    assert "os.environ['GITHUB_ENV']" in compose_job
    assert not re.search(
        r'(?m)^\s+ENCRYPTION_KEY:\s+[A-Za-z0-9_-]{40,}={0,2}\s*$',
        ci,
    )
    assert 'docker compose -f docker-compose.yml config --format json' in ci
    assert "'backend', 'action-worker', 'notification-reminder-worker'" in ci
    assert f'expected_reminder_environment = {expected_literal}' in compose_step
    assert (
        "set(services['notification-reminder-worker']['environment']) == "
        'expected_reminder_environment'
    ) in compose_step
    assert 'run: ./run-e2e.ps1 -Suite ci' in ci
    assert 'graphify-out/playwright-report' in ci
    assert 'timeout-minutes: 40' in e2e_job


def test_mvp_import_smoke_references_existing_canonical_modules():
    import ast
    import yaml
    workflow = yaml.safe_load((ROOT / '.github/workflows/mvp-infra-checks.yml').read_text(encoding='utf-8'))
    run = next(step['run'] for step in workflow['jobs']['backend-import-check']['steps']
               if step.get('name') == 'Import Flask app and MVP modules')
    modules = ast.literal_eval(re.search(r'modules = (\[[\s\S]*?\])', run)[1])
    assert 'src.services.user_action_service' in modules
    for module in modules:
        source = BACKEND_ROOT.joinpath(*module.split('.'))
        assert source.with_suffix('.py').is_file() or (source / '__init__.py').is_file(), module


def test_container_scanners_pin_the_binary_and_keep_the_critical_gate_closed():
    import yaml
    workflow = yaml.safe_load((ROOT / '.github/workflows/docker-publish.yml').read_text(encoding='utf-8'))
    scanners = [step['with'] for job in workflow['jobs'].values() for step in job.get('steps', [])
                if step.get('uses', '').startswith('aquasecurity/trivy-action@')]
    assert len(scanners) == 3
    for scanner in scanners:
        assert re.fullmatch(r'v\d+\.\d+\.\d+', scanner['version'])
        assert scanner['exit-code'] == '1'
        assert scanner['ignore-unfixed'] is False
        assert scanner['severity'] == 'CRITICAL'


def test_frontend_compose_and_mvp_jobs_have_bounded_timeouts():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    mvp = (ROOT / '.github' / 'workflows' / 'mvp-infra-checks.yml').read_text(
        encoding='utf-8'
    )

    frontend_job = ci.split('  frontend:', 1)[1].split(
        '\n\n  compose-config:', 1
    )[0]
    compose_job = ci.split('  compose-config:', 1)[1].split(
        '\n\n  e2e-smoke:', 1
    )[0]
    backend_import_job = mvp.split('  backend-import-check:', 1)[1].split(
        '\n\n  frontend-build-check:', 1
    )[0]
    frontend_build_job = mvp.split('  frontend-build-check:', 1)[1]

    assert 'timeout-minutes: 30' in frontend_job
    assert 'timeout-minutes: 10' in compose_job
    assert 'timeout-minutes: 20' in backend_import_job
    assert 'timeout-minutes: 20' in frontend_build_job


def test_default_compose_path_cannot_be_weakened_by_a_tracked_local_override():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    gitignore = (ROOT / '.gitignore').read_text(encoding='utf-8').splitlines()
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')
    override_name = 'docker-compose.override.yml'
    tracked = subprocess.run(
        ['git', 'ls-files', '--error-unmatch', '--', override_name],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        check=False,
    )
    pending_deletion = subprocess.run(
        ['git', 'diff', '--name-only', '--diff-filter=D', '--', override_name],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        check=False,
    )
    ignored = subprocess.run(
        ['git', 'check-ignore', '--no-index', '--', override_name],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        check=False,
    )

    assert 'FLASK_ENV: production' in compose
    assert tracked.returncode != 0 or pending_deletion.stdout.splitlines() == [
        override_name
    ]
    assert ignored.returncode == 0
    assert override_name in gitignore
    assert (
        "$composeArgs = @('compose', '-f', $composeFile, '--profile', 'e2e')"
        in wrapper
    )


def test_primary_production_launch_docs_pin_the_tracked_compose_file():
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    runbook = (ROOT / 'docs' / 'LIVE_LAUNCH_RUNBOOK.md').read_text(
        encoding='utf-8'
    )
    installer = (ROOT / 'install-changepreneurship.ps1').read_text(
        encoding='utf-8'
    )

    assert 'docker compose -f docker-compose.yml up -d --build' in readme
    assert 'docker compose -f docker-compose.yml config --quiet' in runbook
    assert 'docker compose -f docker-compose.yml up -d' in runbook
    assert "$composeArgs = @('compose', '-f', 'docker-compose.yml')" in installer
    assert 'docker @composeArgs up -d --build' in installer


def test_container_dependency_inputs_and_playwright_runtime_are_guarded():
    playwright_dir = ROOT / 'playwright'
    frontend_dir = ROOT / 'changepreneurship-enhanced'
    backend_dir = ROOT / 'changepreneurship-backend'
    playwright_dockerfile = (playwright_dir / 'Dockerfile').read_text(
        encoding='utf-8'
    )
    dockerignore = (playwright_dir / '.dockerignore').read_text(
        encoding='utf-8'
    ).splitlines()
    package_lock = json.loads(
        (playwright_dir / 'package-lock.json').read_text(encoding='utf-8')
    )
    frontend_dockerignore = (frontend_dir / '.dockerignore').read_text(
        encoding='utf-8'
    ).splitlines()
    backend_dockerignore = (backend_dir / '.dockerignore').read_text(
        encoding='utf-8'
    ).splitlines()

    assert 'COPY package.json package-lock.json ./' in playwright_dockerfile
    assert 'RUN npm ci' in playwright_dockerfile
    assert re.search(
        r'^FROM ubuntu:26\.04@sha256:[0-9a-f]{64}$',
        playwright_dockerfile,
        re.MULTILINE,
    )
    assert 'snapshot.ubuntu.com' not in playwright_dockerfile
    assert 'apt-get upgrade' not in playwright_dockerfile
    assert 'node node_modules/@playwright/test/cli.js install --with-deps chromium firefox webkit' in playwright_dockerfile
    assert 'apt-get purge --yes' in playwright_dockerfile
    purge_block = playwright_dockerfile.split('apt-get purge --yes', 1)[1].split(
        '&&',
        1,
    )[0]
    assert 'gstreamer1.0-plugins-bad' in purge_block
    assert 'libgstreamer-plugins-bad1.0-0' not in purge_block
    retained_library_check = (
        '''test "$(dpkg-query -W -f='${Status}' '''
        '''libgstreamer-plugins-bad1.0-0)" = "install ok installed"'''
    )
    assert retained_library_check in playwright_dockerfile
    assert 'dpkg-query --show libgstreamer-plugins-bad1.0-0' not in (
        playwright_dockerfile
    )
    assert 'rm -rf /usr/lib/node_modules/npm' in playwright_dockerfile
    assert '/usr/local/lib/node_modules/npm' in playwright_dockerfile
    assert '/usr/bin/npm' in playwright_dockerfile
    assert '/usr/bin/npx' in playwright_dockerfile
    assert '/usr/local/bin/npm' in playwright_dockerfile
    assert '/usr/local/bin/npx' in playwright_dockerfile
    assert (
        'CMD ["node", "node_modules/@playwright/test/cli.js", "test"]'
        in playwright_dockerfile
    )
    assert 'node_modules' in dockerignore
    assert '.env' in dockerignore
    assert '.env.*' in dockerignore
    assert 'screenshots' in dockerignore
    assert '.env' in frontend_dockerignore
    assert '.env.*' in frontend_dockerignore
    assert '.pytest_cache' in frontend_dockerignore
    assert '.*' not in frontend_dockerignore
    assert '.env' in backend_dockerignore
    assert '.env.*' in backend_dockerignore
    assert '.flaskenv' in backend_dockerignore
    assert package_lock['packages']['node_modules/@playwright/test']['version'] == (
        '1.66.0'
    )
    for package in (
        'node_modules/@playwright/test',
        'node_modules/playwright',
        'node_modules/playwright-core',
    ):
        assert package_lock['packages'][package]['resolved'].startswith(
            'https://registry.npmjs.org/'
        )
        assert package_lock['packages'][package]['integrity'].startswith('sha512-')


def test_ci_pins_postgres_clients_and_preserves_playwright_evidence():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    evidence_tail = ci.split('      - name: Upload Playwright evidence', 1)[1]
    evidence_block = evidence_tail.split('\n      - ', 1)[0]

    assert 'postgresql-client-19' in ci
    assert 'postgres:19.0-alpine@sha256:5ff02674c0b20dbb699e58729e56619dec69c9f3f691f303b629c0326f552c89' in ci
    assert "pg_dump --version | grep -E '^pg_dump \\(PostgreSQL\\) 19\\.'" in ci
    assert 'if: always()' in evidence_block
    assert 'graphify-out/screenshots' in evidence_block
    assert 'if-no-files-found: error' in evidence_block


def test_ci_scans_full_history_with_a_pinned_gitleaks_image():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    secret_scan = ci.split('  secret-scan:', 1)[1].split('\n\n  backend:', 1)[0]

    assert 'timeout-minutes: 10' in secret_scan
    assert 'fetch-depth: 0' in secret_scan
    assert (
        'zricethezav/gitleaks@sha256:'
        'c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f'
    ) in secret_scan
    assert 'git --redact --no-banner --timeout 300 /repo' in secret_scan
    assert (ROOT / '.gitleaksignore').is_file()
    tracked_ignore = subprocess.run(
        ['git', 'ls-files', '--error-unmatch', '--', '.gitleaksignore'],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert tracked_ignore.returncode == 0, tracked_ignore.stderr


def test_bounded_ci_monitor_is_executable_and_documented():
    script_path = ROOT / 'scripts' / 'ci_monitor.cjs'
    test_path = ROOT / 'scripts' / 'ci_monitor.test.cjs'
    traceability = (ROOT / 'docs' / 'REQUIREMENTS_TRACEABILITY.md').read_text(
        encoding='utf-8'
    )

    assert script_path.is_file()
    assert test_path.is_file()
    result = subprocess.run(
        ['node', str(script_path), '--help'],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert '--repo OWNER/REPO' in result.stdout
    assert '--pr NUMBER' in result.stdout
    assert '--timeout-seconds' in result.stdout
    assert (
        'node scripts/ci_monitor.cjs --repo OWNER/REPO --pr NUMBER '
        '--timeout-seconds 1800'
    ) in traceability
    assert 'gh pr checks' not in traceability
    assert 'gh run watch' not in traceability


def test_bounded_ci_monitor_unit_suite_is_part_of_the_backend_gate():
    test_path = ROOT / 'scripts' / 'ci_monitor.test.cjs'
    result = subprocess.run(
        ['node', '--test', str(test_path)],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_ci_checkouts_do_not_persist_repository_credentials():
    workflow_root = ROOT / '.github' / 'workflows'
    for workflow_path in workflow_root.glob('*.yml'):
        workflow = workflow_path.read_text(encoding='utf-8')
        checkout_count = workflow.count('uses: actions/checkout@')
        if checkout_count:
            assert workflow.count('persist-credentials: false') == checkout_count


def test_ci_enforces_cross_image_onboarding_taxonomy_parity():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')

    assert 'python ../scripts/check_onboarding_taxonomy_parity.py' in ci


def test_ci_checks_untracked_frontend_build_outputs_and_postgres_retention():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')

    runtime_step = ci.split(
        '      - name: Exercise PostgreSQL concurrency and SMTP boundaries',
        1,
    )[1].split(
        '      - name: Exercise isolated PostgreSQL retention apply and legal hold',
        1,
    )[0]

    assert 'git status --porcelain --untracked-files=all -- dist' in ci
    # Host builds must remain exercised without replacing the reference assets.
    # Shipping freshness compares against the same musl builder as deployment,
    # not host-native color conversion that can change only floating-point text.
    assert 'pnpm run build --outDir "$RUNNER_TEMP/host-frontend-build"' in ci
    assert 'docker build --target build --tag "$image" .' in ci
    assert 'docker cp "$container:/app/dist/." "$RUNNER_TEMP/canonical-frontend-dist"' in ci
    assert 'diff -qr dist "$RUNNER_TEMP/canonical-frontend-dist"' in ci
    assert "FLASK_SKIP_DOTENV: '1'" in runtime_step
    assert "POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE: 'true'" in runtime_step
    assert (
        'POSTGRES_RUNTIME_DATABASE_URL: '
        'postgresql://postgres:ci-backup-restore-password@127.0.0.1:5432/'
        'changepreneurship_ci_source'
    ) in runtime_step
    for postgres_suite in (
        (
            'test_current_record_invariants.py::'
            'test_latest_profile_creation_serializes_on_postgres'
        ),
        'test_postgres_ai_boundaries.py',
        'test_postgres_assumption_provenance_forward_migration.py',
        'test_postgres_assumption_provenance_migration.py',
        'test_postgres_billing_action_boundaries.py',
        'test_postgres_consent_append_only.py',
        'test_postgres_core_state_boundaries.py',
        'test_postgres_owner_audit_append_only.py',
        'test_postgres_phase_assumption_concurrency.py',
        'test_postgres_smtp_boundaries.py',
    ):
        assert f'tests/{postgres_suite}' in runtime_step
    retention_step = ci.split(
        '      - name: Exercise isolated PostgreSQL retention apply and legal hold',
        1,
    )[1].split('      - name: Seed deterministic non-sensitive restore fixture', 1)[0]
    assert (
        'tests/test_data_retention.py::test_retention_apply_and_hold_on_postgres'
        in retention_step
    )
    assert (
        'POSTGRES_RETENTION_TEST_ADMIN_URL: '
        'postgresql://postgres:ci-backup-restore-password@127.0.0.1:5432/postgres'
    ) in retention_step
    assert (
        'POSTGRES_RETENTION_TEST_CONFIRM: '
        'CREATE-AND-DROP-ISOLATED-RETENTION-DATABASE'
    ) in retention_step
    assert 'POSTGRES_RUNTIME_DATABASE_URL' not in retention_step


def test_compliance_gate_uses_wheel_backed_python_and_audits_all_lockfiles():
    requirements = (
        ROOT / 'changepreneurship-backend' / 'requirements.txt'
    ).read_text(encoding='utf-8')
    workflow = (
        ROOT / '.github' / 'workflows' / 'compliance.yml'
    ).read_text(encoding='utf-8')
    audit_step = workflow.split(
        '      - name: Audit locked dependency graphs',
        1,
    )[1].split('      - name: Generate artifacts and enforce license policy', 1)[0]

    assert 'Flask-Limiter==4.1.1' in requirements.splitlines()
    assert 'Flask-Limiter==3.9.0' not in requirements
    assert '--only-binary=:all:' in workflow
    assert 'pip==26.3.1' in workflow
    assert 'pip-audit==2.10.1' in workflow
    assert (
        '--path "$RUNNER_TEMP/compliance-venv/lib/python3.15/site-packages"'
        in workflow
    )
    assert '--strict' in audit_step
    assert (
        'pnpm --dir changepreneurship-enhanced audit --prod --audit-level low'
        in workflow
    )
    assert (
        'pnpm --dir changepreneurship-enhanced audit --audit-level high'
        in workflow
    )
    assert 'npm --prefix playwright audit --audit-level high' in workflow
    assert 'continue-on-error' not in audit_step
    assert '|| true' not in audit_step


def test_playwright_ci_forbids_only_and_requires_seeded_fixtures():
    playwright_dir = ROOT / 'playwright'
    config = (playwright_dir / 'playwright.config.js').read_text(encoding='utf-8')
    landing_config = (playwright_dir / 'landing.config.js').read_text(
        encoding='utf-8'
    )
    compat_config = (playwright_dir / 'compat.config.js').read_text(
        encoding='utf-8'
    )
    setup = (playwright_dir / 'global-setup.js').read_text(encoding='utf-8')
    action_lifecycle = (
        playwright_dir / 'tests' / 'action-lifecycle.spec.js'
    ).read_text(encoding='utf-8')
    package = json.loads(
        (playwright_dir / 'package.json').read_text(encoding='utf-8')
    )

    assert 'forbidOnly: Boolean(process.env.CI)' in config
    assert 'forbidOnly: Boolean(process.env.CI)' in landing_config
    assert "path.join(artifactRoot, 'compat')" in compat_config
    assert "path.join(resultsRoot, 'compat')" in compat_config
    assert 'required ${label} fixture login failed' in setup
    assert 'required ${label} fixture returned no session_token' in setup
    assert "label: 'draft_phase3'" in setup
    assert "label: 'action_lifecycle'" in setup
    assert "'/tmp/playwright-action-token.txt'" in setup
    assert "'/tmp/playwright-action-token.txt'" in action_lifecycle
    assert "'/tmp/playwright-draft-token.txt'" not in action_lifecycle
    assert '@smoke|@phase116|@queue|@critical' in package['scripts']['test:ci']


def test_ci_selects_every_critical_flow_and_none_can_silently_return():
    critical_flows = (
        ROOT / 'playwright' / 'tests' / 'critical-flows.spec.js'
    ).read_text(encoding='utf-8')
    suite_names = re.findall(
        r"test\.describe\('([^']*Suite CF-[^']*)'",
        critical_flows,
    )

    assert len(suite_names) == 9
    assert all('@critical' in name for name in suite_names)
    assert 'if (res.status() === 403 || res.status() === 404) return' not in (
        critical_flows
    )
    assert 'if (!proposeRes.ok()) return' not in critical_flows


def test_ci_selects_strengthened_action_value_zone_and_export_invariants():
    playwright_tests = ROOT / 'playwright' / 'tests'
    action_lifecycle = (playwright_tests / 'action-lifecycle.spec.js').read_text(
        encoding='utf-8'
    )
    ecosystem = (
        playwright_tests / 'ecosystem-source-of-truth.spec.js'
    ).read_text(encoding='utf-8')

    assert "test.describe('@critical P2-1:" in action_lifecycle
    assert "test.describe('@critical Suite 6" in ecosystem
    assert "test('@critical GET /api/v1/onboarding/export" in ecosystem
    assert "test('@critical Export blockers cannot be external_ready" in ecosystem


def test_seeded_e2e_contracts_fail_instead_of_silently_returning():
    critical_flows = (
        ROOT / 'playwright' / 'tests' / 'critical-flows.spec.js'
    ).read_text(encoding='utf-8')
    ecosystem = (
        ROOT / 'playwright' / 'tests' / 'ecosystem-source-of-truth.spec.js'
    ).read_text(encoding='utf-8')
    action_lifecycle = (
        ROOT / 'playwright' / 'tests' / 'action-lifecycle.spec.js'
    ).read_text(encoding='utf-8')

    for stale_bypass in (
        'if (!vzRes.ok()) return',
        'if (!dlvRes.ok()) return',
        'if (!proposeRes.ok()) return',
        'if (!res.ok()) return',
    ):
        assert stale_bypass not in ecosystem
    assert 'if (!actionId) { test.skip(); return }' not in action_lifecycle
    assert 'if (!execRes.ok()) { test.skip(); return }' not in action_lifecycle
    assert 'if (!policy) { test.skip(); return }' not in action_lifecycle
    assert 'test.skip(!ledgerEntryId' not in critical_flows
    assert 'if (body.report === null)' not in critical_flows
    assert 'CF-G2 independent round-trip fixture' in critical_flows
    assert 'if (blockedCount > 0)' not in ecosystem
    assert 'if (body.blockers.length > 0)' not in ecosystem
    assert ecosystem.count(
        'draft_phase3 fixture must contain blocked downstream phases'
    ) >= 2


def test_e2e_wrapper_invokes_only_the_locked_local_playwright_cli():
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')
    runtime_section = wrapper.split(
        "# The image removes its global npm/npx toolchain",
        1,
    )[1].split('    Write-Host "==> Running: $cmd"', 1)[0]

    assert "$playwrightCli = 'node node_modules/@playwright/test/cli.js'" in (
        runtime_section
    )
    assert 'npm run' not in runtime_section
    assert 'npm test' not in runtime_section
    assert 'npx playwright' not in runtime_section
    assert (
        '$playwrightCli test --grep `"@smoke|@phase116|@queue|@critical|@first-value|@builder-modules`" && '
        in runtime_section
    )
    assert runtime_section.count(
        '$playwrightCli test --config=compat.config.js'
    ) >= 2


def test_real_first_value_journey_is_in_the_isolated_ci_gate():
    package = json.loads((ROOT / 'playwright/package.json').read_text(encoding='utf-8'))
    assert '@first-value' in package['scripts']['test:ci']
    assert '@builder-modules' in package['scripts']['test:ci']
    services = _resolved_production_compose()['services']
    # Profile resolution excludes Playwright by default. Inspect the declared
    # E2E service and ensure no regular service gains the opt-in flag.
    import yaml
    declared = yaml.safe_load((ROOT / 'docker-compose.yml').read_text(encoding='utf-8'))
    browser = declared['services']['playwright']
    assert browser['profiles'] == ['e2e']
    assert browser['environment']['BASE_URL'] == 'http://frontend-e2e'
    assert browser['environment']['CP_FIRST_VALUE_QA_DISPOSABLE'] == 'true'
    assert browser['environment']['CP_BUILDER_MODULE_QA_DISPOSABLE'] == 'true'
    assert all('CP_BUILDER_MODULE_QA_DISPOSABLE' not in service.get('environment', {})
               for name, service in services.items() if name != 'playwright')
    assert all('CP_FIRST_VALUE_QA_DISPOSABLE' not in service.get('environment', {})
               for name, service in services.items() if name != 'playwright')


def test_e2e_wrapper_supplies_and_restores_all_compose_interpolation_values():
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')

    for name in (
        'POSTGRES_PASSWORD',
        'REDIS_PASSWORD',
        'SECRET_KEY',
        'ENCRYPTION_KEY',
        'CADDY_ADMIN_HASH',
        'E2E_POSTGRES_PASSWORD',
        'E2E_REDIS_PASSWORD',
        'E2E_SECRET_KEY',
        'E2E_ENCRYPTION_KEY',
        'E2E_SANDBOX_WEBHOOK_SECRET',
    ):
        assert f'    {name} =' in wrapper

    assert 'foreach ($name in $composeEnvironmentDefaults.Keys)' in wrapper
    assert 'Set-Item -LiteralPath "Env:$name"' in wrapper
    assert 'Remove-Item -LiteralPath "Env:$name"' in wrapper


def test_e2e_fernet_key_is_guarded_and_shared_by_all_python_processes():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')
    guard_block = compose.split('  e2e-config-guard:', 1)[1].split(
        '  postgres-e2e:', 1,
    )[0]
    backend_block = compose.split('  backend-e2e:', 1)[1].split(
        '  action-worker-e2e:', 1,
    )[0]
    worker_block = compose.split('  action-worker-e2e:', 1)[1].split(
        '  frontend-e2e:', 1,
    )[0]
    fixture_block = compose.split('  fixture-seed:', 1)[1].split(
        '  # React Frontend', 1,
    )[0]

    assert 'E2E_ENCRYPTION_KEY = $e2eEncryptionKey' in wrapper
    assert 'E2E_ENCRYPTION_KEY: ${E2E_ENCRYPTION_KEY}' in guard_block
    assert 'E2E_ENCRYPTION_KEY must be a 32-byte Fernet key encoded as Base64' in (
        guard_block
    )
    assert 'ENCRYPTION_KEY: ${E2E_ENCRYPTION_KEY}' in backend_block
    assert '<<: *e2e-backend-environment' in worker_block
    assert 'ENCRYPTION_KEY: ${E2E_ENCRYPTION_KEY}' in fixture_block


def test_e2e_wrapper_removes_guid_images_and_prints_exact_recovery_command():
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')

    assert "$composeFile = Join-Path $root 'docker-compose.yml'" in wrapper
    assert "$composeArgs = @('compose', '-f', $composeFile, '--profile', 'e2e')" in (
        wrapper
    )
    assert 'docker @composeArgs down --volumes --remove-orphans --rmi local' in (
        wrapper
    )
    assert (
        'docker compose -f `"$composeFile`" -p `"$e2eProjectName`".'
        in wrapper
    )
    assert (
        'docker ps --all --filter '
        '`"label=com.docker.compose.project=$e2eProjectName`"'
        in wrapper
    )


def test_e2e_wrapper_restores_rate_limit_and_working_location_in_finally():
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')
    try_start = wrapper.index('try {')
    finally_start = wrapper.index('finally {')

    assert wrapper.index('$previousLocation = Get-Location') < try_start
    assert wrapper.index('$hadPreviousRateLimit = Test-Path Env:RATELIMIT_ENABLED') < try_start
    assert try_start < wrapper.index("$env:RATELIMIT_ENABLED = 'false'") < finally_start
    assert finally_start < wrapper.index('$env:RATELIMIT_ENABLED = $previousRateLimit')
    assert finally_start < wrapper.index('Remove-Item Env:RATELIMIT_ENABLED')
    assert finally_start < wrapper.index('Set-Location -LiteralPath $previousLocation.Path')
    assert 'if ($testRunFinished -and (Test-Path $reportSrc))' in wrapper


def test_e2e_wrapper_disables_repository_dotenv_for_full_compose_lifecycle():
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')
    try_start = wrapper.index('try {')
    finally_start = wrapper.index('finally {')
    disable_position = wrapper.index("$env:COMPOSE_DISABLE_ENV_FILE = 'true'")
    restore_guard_position = wrapper.index('if ($hadPreviousComposeDisableEnvFile)')

    assert wrapper.index(
        '$hadPreviousComposeDisableEnvFile = Test-Path Env:COMPOSE_DISABLE_ENV_FILE'
    ) < try_start
    assert wrapper.index(
        '$previousComposeDisableEnvFile = $env:COMPOSE_DISABLE_ENV_FILE'
    ) < try_start
    assert try_start < disable_position < finally_start

    compose_calls = [
        match.start() for match in re.finditer(r'docker @composeArgs\b', wrapper)
    ]
    assert compose_calls
    assert all(disable_position < call < restore_guard_position for call in compose_calls)

    assert finally_start < restore_guard_position
    assert restore_guard_position < wrapper.index(
        '$env:COMPOSE_DISABLE_ENV_FILE = $previousComposeDisableEnvFile'
    )
    assert restore_guard_position < wrapper.index(
        'Remove-Item Env:COMPOSE_DISABLE_ENV_FILE'
    )
