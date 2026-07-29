import base64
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


def test_production_compose_runs_clamav_and_the_action_worker_after_readiness():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')
    backend_block = compose.split('  backend:', 1)[1].split('  action-worker:', 1)[0]
    worker_block = compose.split('  action-worker:', 1)[1].split('  # The Playwright profile', 1)[0]

    assert 'clamav:' in compose
    assert 'image: clamav/clamav:1.4-debian13-slim' in compose
    assert 'clamav_data:/var/lib/clamav' in compose
    assert 'UPLOAD_MALWARE_SCANNER: clamav' in backend_block
    assert 'UPLOAD_MALWARE_SCANNER_HOST: clamav' in backend_block
    assert '      clamav:\n        condition: service_healthy' in backend_block
    assert 'command: ["python", "-m", "src.services.action_queue_worker"]' in worker_block
    assert 'environment: *backend-environment' in worker_block
    assert '      backend:\n        condition: service_healthy' in worker_block
    assert '      redis:\n        condition: service_healthy' in worker_block


def test_playwright_fixture_stack_isolated_from_production_and_artifacts_are_redirected():
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')

    assert 'postgres-e2e:' in compose
    assert 'redis-e2e:' in compose
    assert 'backend-e2e:' in compose
    assert 'frontend-e2e:' in compose
    assert 'DATABASE_URL: postgresql://e2e@postgres-e2e:5432/changepreneurship_e2e' in compose
    fixture_block = compose.split('  fixture-seed:', 1)[1].split('  # React Frontend', 1)[0]
    assert '@postgres-e2e:' in fixture_block
    assert '@postgres:' not in fixture_block
    e2e_block = compose.split('  e2e-config-guard:', 1)[1].split('  # React Frontend', 1)[0]
    assert 'e2e-network' in e2e_block
    assert '- changepreneurship-network' not in e2e_block
    assert 'BASE_URL: http://frontend-e2e' in compose
    assert './graphify-out/playwright-report:/app/playwright-report' in compose
    assert './graphify-out/test-results:/app/test-results' in compose
    assert './graphify-out/screenshots:/app/screenshots' in compose
    assert 'docker exec changepreneurship-backend' not in (ROOT / 'run-e2e.ps1').read_text(encoding='utf-8')


def test_frontend_shipping_and_ci_runtimes_satisfy_locked_router_engine():
    lockfile = (ROOT / 'changepreneurship-enhanced' / 'pnpm-lock.yaml').read_text(encoding='utf-8')
    dockerfile = (ROOT / 'changepreneurship-enhanced' / 'Dockerfile').read_text(encoding='utf-8')
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    mvp_ci = (ROOT / '.github' / 'workflows' / 'mvp-infra-checks.yml').read_text(encoding='utf-8')

    assert "react-router@8.3.0:" in lockfile
    assert "engines: {node: '>=22.22.0'}" in lockfile
    assert 'FROM node:22.22.0-alpine AS build' in dockerfile
    assert "node-version: '22.22.0'" in ci
    assert "node-version: '22.22.0'" in mvp_ci


def test_ci_compose_key_is_valid_and_e2e_smoke_uses_isolated_wrapper():
    ci = (ROOT / '.github' / 'workflows' / 'ci.yml').read_text(encoding='utf-8')
    ci_fernet_key = 'Y2ktb25seS1mZXJuZXQta2V5LW5vdC1wcm9kLTAwMDE='

    assert len(base64.urlsafe_b64decode(ci_fernet_key)) == 32
    assert f'ENCRYPTION_KEY: {ci_fernet_key}' in ci
    assert 'run: ./run-e2e.ps1 -Suite smoke' in ci
    assert 'graphify-out/playwright-report' in ci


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
