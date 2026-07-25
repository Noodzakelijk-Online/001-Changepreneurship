from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_caddy_hostname_is_configurable_through_compose():
    caddyfile = (ROOT / 'Caddyfile').read_text(encoding='utf-8')
    compose = (ROOT / 'docker-compose.yml').read_text(encoding='utf-8')

    assert '{$CADDY_SITE_ADDRESS:changepreneurship.duckdns.org}' in caddyfile
    assert 'CADDY_SITE_ADDRESS: ${CADDY_SITE_ADDRESS:-changepreneurship.duckdns.org}' in compose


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
