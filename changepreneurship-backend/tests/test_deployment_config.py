import base64
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_caddy_hostname_is_configurable_through_compose():
    caddyfile = (ROOT / 'Caddyfile').read_text(encoding='utf-8')
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')

    assert '{$CADDY_SITE_ADDRESS:changepreneurship.duckdns.org}' in caddyfile
    assert 'CADDY_SITE_ADDRESS: ${CADDY_SITE_ADDRESS:-changepreneurship.duckdns.org}' in compose


def test_production_backend_requires_encryption_key_from_environment():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    backend_block = compose.split('  backend:', 1)[1].split('  e2e-config-guard:', 1)[0]

    assert 'ENCRYPTION_KEY: ${ENCRYPTION_KEY:?' in backend_block


def test_production_postgres_healthcheck_uses_configured_database_identity():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    postgres_block = compose.split('  postgres:', 1)[1].split('  # Redis Cache', 1)[0]

    assert '$${POSTGRES_USER}' in postgres_block
    assert '$${POSTGRES_DB}' in postgres_block
    assert 'pg_isready -U admin -d changepreneurship' not in postgres_block


def test_render_runs_migrations_once_and_declares_required_workers():
    render = (ROOT / 'changepreneurship-backend' / 'render.yaml').read_text(
        encoding='utf-8'
    )
    web_block, worker_blocks = render.split('  - type: web', 1)[1].split(
        '  - type: worker', 1
    )

    assert render.count('python migrate_upgrade.py') == 1
    assert 'preDeployCommand: "python migrate_upgrade.py"' in web_block
    assert 'preDeployCommand:' not in worker_blocks
    assert 'startCommand: "gunicorn src.main:app"' in render
    assert 'startCommand: "python -m src.services.action_queue_worker"' in render
    assert (
        'startCommand: "python -m src.services.notification_reminder_worker"'
        in render
    )
    assert render.count('type: worker') == 2
    assert render.count('plan: starter') == 3
    assert render.count('fromGroup: changepreneurship-production') == 3
    for key in (
        'DATABASE_URL',
        'REDIS_URL',
        'SECRET_KEY',
        'ENCRYPTION_KEY',
        'ALLOWED_ORIGINS',
        'UPLOAD_MALWARE_SCANNER_HOST',
    ):
        assert f'- key: {key}\n        sync: false' in render


def test_production_compose_runs_clamav_and_the_action_worker_after_readiness():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    backend_block = compose.split('  backend:', 1)[1].split('  action-worker:', 1)[0]
    worker_block = compose.split('  action-worker:', 1)[1].split('  # The Playwright profile', 1)[0]

    assert 'clamav:' in compose
    assert 'image: clamav/clamav:1.4-debian13-slim' in compose
    assert 'clamav_data:/var/lib/clamav' in compose
    clamav_block = compose.split('  clamav:', 1)[1].split('  # Flask Backend', 1)[0]
    assert 'clamdscan --ping 1' in clamav_block
    assert 'UPLOAD_MALWARE_SCANNER: clamav' in backend_block
    assert 'UPLOAD_MALWARE_SCANNER_HOST: clamav' in backend_block
    assert '      clamav:\n        condition: service_healthy' in backend_block
    assert 'command: ["python", "-m", "src.services.action_queue_worker"]' in worker_block
    assert 'environment: *backend-environment' in worker_block
    assert '      backend:\n        condition: service_healthy' in worker_block
    assert '      redis:\n        condition: service_healthy' in worker_block
    assert "changepreneurship:action_worker_heartbeat" in worker_block


def test_production_compose_runs_reminder_worker_after_migrated_backend_readiness():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    reminder_block = compose.split('  notification-reminder-worker:', 1)[1].split(
        '  # The Playwright profile', 1,
    )[0]
    environment_block = reminder_block.split('    environment:', 1)[1].split(
        '    depends_on:', 1,
    )[0]
    environment_keys = set(re.findall(r'^      ([A-Z0-9_]+):', environment_block, re.MULTILINE))

    assert 'command: ["python", "-m", "src.services.notification_reminder_worker"]' in reminder_block
    assert environment_keys == {
        'ALLOWED_ORIGINS',
        'DATABASE_URL',
        'ENCRYPTION_KEY',
        'FLASK_ENV',
        'REDIS_URL',
        'SECRET_KEY',
        'UPLOAD_MALWARE_SCANNER',
        'UPLOAD_MALWARE_SCANNER_HOST',
        'UPLOAD_MALWARE_SCANNER_PORT',
        'UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS',
    }
    assert '      backend:\n        condition: service_healthy' in reminder_block


def test_optional_operator_and_dev_images_are_immutable_and_profile_scoped():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    redisinsight_block = compose.split('  redisinsight:', 1)[1].split(
        '  # Mailhog', 1,
    )[0]
    mailhog_block = compose.split('  mailhog:', 1)[1].split(
        '  # Playwright E2E', 1,
    )[0]

    assert (
        'image: redis/redisinsight:3.8.0@sha256:'
        'b5e19ee240abef6edb435871b90ff8a210995422e8e018ab61c0339d318a1f84'
    ) in redisinsight_block
    assert ':latest' not in redisinsight_block
    assert (
        'image: mailhog/mailhog:v1.0.1@sha256:'
        '8d76a3d4ffa32a3661311944007a415332c4bb855657f4f6c57996405c009bea'
    ) in mailhog_block
    assert 'profiles: ["dev-tools"]' in mailhog_block
    assert ':latest' not in mailhog_block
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
    assert '      action-worker-e2e:\n        condition: service_healthy' in playwright_block
    wrapper = (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')
    assert 'build fixture-seed action-worker-e2e playwright' in wrapper
    assert 'docker exec changepreneurship-backend' not in wrapper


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


def test_frontend_shipping_and_ci_runtimes_satisfy_locked_router_engine():
    lockfile = (ROOT / 'changepreneurship-enhanced' / 'pnpm-lock.yaml').read_text(encoding='utf-8')
    dockerfile = (ROOT / 'changepreneurship-enhanced' / 'Dockerfile').read_text(encoding='utf-8')
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    mvp_ci = (ROOT / '.github' / 'workflows' / 'mvp-infra-checks.yml').read_text(encoding='utf-8')

    assert "react-router@8.3.0:" in lockfile
    assert "engines: {node: '>=22.22.0'}" in lockfile
    assert re.search(
        r'^FROM node:22\.22\.0-alpine@sha256:[0-9a-f]{64} AS build$',
        dockerfile,
        re.MULTILINE,
    )
    assert re.search(
        r'^FROM nginx:1\.29-alpine-slim@sha256:[0-9a-f]{64}$',
        dockerfile,
        re.MULTILINE,
    )
    assert 'apk upgrade --no-cache' not in dockerfile
    for package_pin in (
        'alpine-release=3.23.5-r0',
        'apk-tools=3.0.7-r0',
        'ca-certificates-bundle=20260611-r0',
        'libapk=3.0.7-r0',
        'libcrypto3=3.5.7-r0',
        'libssl3=3.5.7-r0',
        'tzdata=2026c-r0',
    ):
        assert package_pin in dockerfile
    assert 'npm install -g pnpm@10.4.1' in dockerfile
    assert "node-version: '22.22.0'" in ci
    assert "node-version: '22.22.0'" in mvp_ci


def test_ci_compose_key_is_valid_and_e2e_suite_uses_isolated_wrapper():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    ci_fernet_key = 'Y2ktb25seS1mZXJuZXQta2V5LW5vdC1wcm9kLTAwMDE='
    e2e_job = ci.split('  e2e-smoke:', 1)[1]

    assert len(base64.urlsafe_b64decode(ci_fernet_key)) == 32
    assert f'ENCRYPTION_KEY: {ci_fernet_key}' in ci
    assert 'docker compose -f docker-compose.yml config --format json' in ci
    assert "'backend', 'action-worker', 'notification-reminder-worker'" in ci
    assert 'run: ./run-e2e.ps1 -Suite ci' in ci
    assert 'graphify-out/playwright-report' in ci
    assert 'timeout-minutes: 40' in e2e_job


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
        r'^FROM mcr\.microsoft\.com/playwright:v1\.59\.1-noble'
        r'@sha256:[0-9a-f]{64}$',
        playwright_dockerfile,
        re.MULTILINE,
    )
    snapshot = 'https://snapshot.ubuntu.com/ubuntu/20260729T230000Z/'
    assert playwright_dockerfile.count(snapshot) == 2
    assert 'http://archive.ubuntu.com/ubuntu/' in playwright_dockerfile
    assert 'http://security.ubuntu.com/ubuntu/' in playwright_dockerfile
    assert 'Acquire::Check-Valid-Until=false' in playwright_dockerfile
    assert (
        playwright_dockerfile.index('mv /etc/apt/sources.list.d/nodesource.list')
        < playwright_dockerfile.index('apt-get -o Acquire::Check-Valid-Until=false update')
    )
    assert (
        playwright_dockerfile.index('apt-get -o Acquire::Check-Valid-Until=false upgrade')
        < playwright_dockerfile.index(
            'mv /tmp/nodesource.list /etc/apt/sources.list.d/nodesource.list'
        )
    )
    assert (
        'apt-get -o Acquire::Check-Valid-Until=false upgrade '
        '--yes --no-install-recommends'
    ) in playwright_dockerfile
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
        '1.59.1'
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

    assert 'postgresql-client-16' in ci
    assert "pg_dump --version | grep -E '^pg_dump \\(PostgreSQL\\) 16\\.'" in ci
    assert 'if: always()' in evidence_block
    assert 'graphify-out/screenshots' in evidence_block
    assert 'if-no-files-found: error' in evidence_block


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
    assert "POSTGRES_RUNTIME_DATABASE_CONFIRMED_DISPOSABLE: 'true'" in runtime_step
    for postgres_suite in (
        (
            'test_current_record_invariants.py::'
            'test_latest_profile_creation_serializes_on_postgres'
        ),
        'test_postgres_ai_boundaries.py',
        'test_postgres_billing_action_boundaries.py',
        'test_postgres_consent_append_only.py',
        'test_postgres_core_state_boundaries.py',
        'test_postgres_smtp_boundaries.py',
    ):
        assert postgres_suite in runtime_step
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

    assert 'Flask-Limiter==3.9.2' in requirements.splitlines()
    assert 'Flask-Limiter==3.9.0' not in requirements
    assert '--only-binary=:all:' in workflow
    assert 'pip==26.1.2' in workflow
    assert 'pip-audit==2.10.1' in workflow
    assert (
        '--path "$RUNNER_TEMP/compliance-venv/lib/python3.12/site-packages"'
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
    package = json.loads(
        (playwright_dir / 'package.json').read_text(encoding='utf-8')
    )

    assert 'forbidOnly: Boolean(process.env.CI)' in config
    assert 'forbidOnly: Boolean(process.env.CI)' in landing_config
    assert "path.join(artifactRoot, 'compat')" in compat_config
    assert "path.join(resultsRoot, 'compat')" in compat_config
    assert 'required draft_phase3 fixture login failed' in setup
    assert 'required draft_phase3 fixture returned no session_token' in setup
    assert '@smoke|@phase116|@queue' in package['scripts']['test:ci']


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
        '$playwrightCli test --grep `"@smoke|@phase116|@queue`" && '
        in runtime_section
    )
    assert runtime_section.count(
        '$playwrightCli test --config=compat.config.js'
    ) >= 2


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
