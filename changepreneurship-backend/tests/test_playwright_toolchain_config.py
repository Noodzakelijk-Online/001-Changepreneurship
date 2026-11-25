"""Source configuration contracts, not image-build or browser acceptance."""

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _dockerfile():
    return (ROOT / 'playwright' / 'Dockerfile').read_text(encoding='utf-8')


def _frontend_node_version():
    source = (ROOT / 'changepreneurship-enhanced' / 'Dockerfile').read_text(encoding='utf-8')
    return re.search(r'\bnodejs-current=(\d+\.\d+\.\d+)-r\d+\b', source).group(1)


def test_playwright_uses_immutable_glibc_node_matching_frontend_toolchain():
    source = _dockerfile()
    stage = re.search(
        r'^FROM ubuntu:26\.04@sha256:[0-9a-f]{64} AS node-toolchain$',
        source,
        re.MULTILINE,
    )
    assert stage
    assert f'archive="node-v{_frontend_node_version()}-$platform"' in source[:stage.start()]
    assert 'sha256sum -c -' in source[:stage.start()]
    assert source.index('AS node-toolchain') < source.rindex('FROM ubuntu:26.04@sha256:')


def test_playwright_copies_only_required_node_tooling_and_full_notice():
    source = _dockerfile()
    copies = re.findall(r'^COPY --from=node-toolchain (\S+) (\S+)$', source, re.MULTILINE)
    assert set(copies) == {
        ('/usr/local/bin/node', '/usr/local/bin/node'),
        ('/usr/local/lib/node_modules/npm', '/usr/local/lib/node_modules/npm'),
        ('/usr/local/share/doc/node/LICENSE', '/usr/local/share/doc/node/LICENSE'),
    }
    assert 'COPY --from=node-toolchain / /' not in source
    runtime = source.rsplit('FROM ubuntu:26.04@sha256:', 1)[1]
    assert not re.search(r'\b(?:curl|wget)\b', runtime)


def test_playwright_checks_native_libatomic_glibc_and_exact_runtime_versions():
    source = _dockerfile()
    assert 'apt-get install --yes --no-install-recommends libatomic1' in source
    assert 'ENV PATH="/usr/local/bin:${PATH}"' in source
    assert f'''test "$(node --version)" = "v{_frontend_node_version()}"''' in source
    assert 'node -e "if (!process.report.getReport().header.glibcVersionRuntime) process.exit(1)"' in source
    npm_pin = re.search(r'/npm/-/npm-(\d+\.\d+\.\d+)\.tgz', source).group(1)
    assert f'''test "$(npm --version)" = "{npm_pin}"''' in source
    assert 'ln -sf /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm' in source
    assert 'ln -sf /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx' in source


def test_playwright_bootstraps_tls_and_retains_the_webkit_shared_library():
    source = _dockerfile()
    purge = source.split('apt-get purge --yes', 1)[1].split('&&', 1)[0]
    assert set(purge.split()) == {'gstreamer1.0-plugins-bad'}
    certificates = 'apt-get install --yes --no-install-recommends ca-certificates'
    use_https = "sed -i 's|http://|https://|g' /etc/apt/sources.list.d/ubuntu.sources"
    assert source.index(certificates) < source.index(use_https) < source.index('install --with-deps')
    assert 'apt-get -o APT::Update::Error-Mode=any update' in source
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


def test_playwright_installs_all_browsers_from_the_locked_native_cli():
    source = _dockerfile()
    package = json.loads((ROOT / 'playwright' / 'package.json').read_text(encoding='utf-8'))
    lock = json.loads((ROOT / 'playwright' / 'package-lock.json').read_text(encoding='utf-8'))
    version = package['devDependencies']['@playwright/test']
    assert lock['packages']['node_modules/@playwright/test']['version'] == version
    assert re.search(r'^FROM ubuntu:26\.04@sha256:[0-9a-f]{64}$', source, re.MULTILINE)
    assert 'ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright' in source
    assert 'node node_modules/@playwright/test/cli.js --version' in source
    assert 'CMD ["node", "node_modules/@playwright/test/cli.js", "test"]' in source
    install = 'node node_modules/@playwright/test/cli.js install --with-deps chromium firefox webkit'
    assert source.index('RUN npm ci &&') < source.index(install) < source.index('rm -rf /usr/lib/node_modules/npm')
