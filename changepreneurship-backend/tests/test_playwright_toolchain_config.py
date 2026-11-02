"""Source configuration contracts, not image-build or browser acceptance."""

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _dockerfile():
    return (ROOT / 'playwright' / 'Dockerfile').read_text(encoding='utf-8')


def _frontend_node_version():
    source = (ROOT / 'changepreneurship-enhanced' / 'Dockerfile').read_text(encoding='utf-8')
    return re.search(r'^FROM node:(\d+\.\d+\.\d+)-alpine@sha256:', source, re.MULTILINE).group(1)


def test_playwright_uses_immutable_glibc_node_matching_frontend_toolchain():
    source = _dockerfile()
    stage = re.search(
        r'^FROM node:(\d+\.\d+\.\d+)-bookworm-slim@sha256:([0-9a-f]{64}) AS node-toolchain$',
        source,
        re.MULTILINE,
    )
    assert stage, 'Playwright needs an immutable glibc Node toolchain stage, not inherited Node 24'
    assert stage.group(1) == _frontend_node_version()
    assert '-alpine' not in source
    assert source.index('AS node-toolchain') < source.index('FROM mcr.microsoft.com/playwright:')


def test_playwright_copies_only_required_node_tooling_and_full_notice():
    source = _dockerfile()
    copies = re.findall(r'^COPY --from=node-toolchain (\S+) (\S+)$', source, re.MULTILINE)
    assert set(copies) == {
        ('/usr/local/bin/node', '/usr/local/bin/node'),
        ('/usr/local/lib/node_modules/npm', '/usr/local/lib/node_modules/npm'),
        ('/usr/local/LICENSE', '/usr/local/share/doc/node/LICENSE'),
    }
    assert 'COPY --from=node-toolchain / /' not in source
    assert not re.search(r'\b(?:curl|wget)\b', source)


def test_playwright_checks_native_libatomic_glibc_and_exact_runtime_versions():
    source = _dockerfile()
    assert '''test "$(dpkg-query -W -f='${Status}' libatomic1)" = "install ok installed"''' in source
    assert 'ENV PATH="/usr/local/bin:${PATH}"' in source
    assert f'''test "$(node --version)" = "v{_frontend_node_version()}"''' in source
    assert 'node -e "if (!process.report.getReport().header.glibcVersionRuntime) process.exit(1)"' in source
    npm_pin = re.search(r'npm install -g npm@(\d+\.\d+\.\d+)', source).group(1)
    assert f'''test "$(npm --version)" = "{npm_pin}"''' in source
    assert 'ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm' in source
    assert 'ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx' in source


def test_playwright_removes_old_distro_node_without_broad_package_changes():
    source = _dockerfile()
    purge = source.split('apt-get purge --yes', 1)[1].split('&&', 1)[0]
    assert set(purge.split()) == {'nodejs', 'gstreamer1.0-plugins-bad'}
    assert 'apt-get update' not in source
    assert 'apt-get upgrade' not in source
    assert '--auto-remove' not in source
    assert '''test "$(dpkg-query -W -f='${Status}' libgstreamer-plugins-bad1.0-0)" = "install ok installed"''' in source


def test_playwright_retains_locked_npm_ci_and_removes_build_only_npm():
    source = _dockerfile()
    assert 'COPY package.json package-lock.json ./' in source
    assert 'RUN npm ci &&' in source
    assert source.index('test "$(npm --version)"') < source.index('RUN npm ci &&')
    assert source.index('RUN npm ci &&') < source.index('rm -rf /usr/lib/node_modules/npm')
    for path in ('/usr/lib/node_modules/npm', '/usr/local/lib/node_modules/npm',
                 '/usr/bin/npm', '/usr/bin/npx', '/usr/local/bin/npm', '/usr/local/bin/npx'):
        assert path in source.split('rm -rf /usr/lib/node_modules/npm', 1)[1] or path == '/usr/lib/node_modules/npm'
    assert 'npm update' not in source
    assert 'npm install @playwright' not in source


def test_playwright_browser_image_matches_locked_package_and_native_cli():
    source = _dockerfile()
    package = json.loads((ROOT / 'playwright' / 'package.json').read_text(encoding='utf-8'))
    lock = json.loads((ROOT / 'playwright' / 'package-lock.json').read_text(encoding='utf-8'))
    version = package['devDependencies']['@playwright/test']
    assert lock['packages']['node_modules/@playwright/test']['version'] == version
    assert re.search(
        rf'^FROM mcr\.microsoft\.com/playwright:v{re.escape(version)}-noble@sha256:[0-9a-f]{{64}}$',
        source,
        re.MULTILINE,
    )
    assert 'ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright' in source
    assert 'node node_modules/@playwright/test/cli.js --version' in source
    assert 'CMD ["node", "node_modules/@playwright/test/cli.js", "test"]' in source
    assert 'playwright install' not in source
