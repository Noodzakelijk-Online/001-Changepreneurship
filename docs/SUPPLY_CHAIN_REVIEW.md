# Supply-Chain And Dependency Review

**Review date:** 2026-07-30

## Results And Scope

- The exact working-tree frontend lockfile reports **0 vulnerabilities** in
  both the production selection and the complete development graph.
- The exact Playwright application lockfile reports **0 vulnerabilities**.
- The backend production requirements audit initially found 41 advisories in
  seven direct pins and an unavailable `psycopg[binary]==3.2.3` artifact.
- The requirement pins now resolve and Python 3.12 `pip-audit 2.10.1` reports
  **no known vulnerabilities** across all 97 pinned runtime and test/tool
  constraints.
- The frontend's complete development dependency graph initially reported 25
  advisories. Lockfile remediation now leaves **0 vulnerabilities** in both the
  production and complete development graphs.
- The backend runtime and test graphs now resolve through the same universal
  Python 3.12 constraints file. The reviewed `Flask-Limiter==3.9.2` release is
  wheel-backed, so the compliance inventory can retain its binary-only gate.

## Exact Working-Tree Container Verification

The 2026-07-30 no-cache builds used Docker Engine 29.5.2 and the digest-pinned
base images in each Dockerfile. Docker Scout 1.21.0 reported:

| Image | Local image digest | Packages | Critical | High |
| --- | --- | ---: | ---: | ---: |
| Backend `runtime` | `sha256:1caf3582d90a9c0e3de6e25015450ee250bcd584f3da73ba806cce83a8940388` | 111 | 0 | 0 |
| Frontend | `sha256:b1c9a05e58dd9c7be5f3b951ee1692888492dc7f2f0b9a2751601e3c28c8837c` | 26 | 0 | 0 |
| Playwright E2E | `sha256:717cac49d992be323989561ed345a406cd391368931fd2119ebfbc6240a6d582` | 827 | 0 | 1 |

The Playwright result is Ubuntu `CVE-2025-3887` in
`gst-plugins-bad1.0 1.24.2-1ubuntu4`. Docker Scout reports no fix from the
public Noble repositories consumed by this image. Canonical publishes
`1.24.2-1ubuntu4+esm1` through Ubuntu Pro/ESM Apps, which this build does not
consume; see the [Ubuntu CVE record](https://ubuntu.com/security/CVE-2025-3887).
WebKit will not launch without the affected shared library. The optional plugin
bundle is removed, but the required library is retained;
Chromium, Firefox, and WebKit all launch. This image is restricted to the
isolated E2E profile and is not a production application runtime. Retaining the
public-repository build is a time-bounded exception that must be re-reviewed
before every release and no later than 2026-08-30.

The backend image passed its offline wheel install, `pip check`, Python 3.12.13
application import, non-root-user, and production-content checks. Its final
`runtime` target excludes tests and fixture seeders; only the explicit
`e2e-fixtures` target contains the two deterministic seed scripts. The frontend
passed its frozen pnpm install, build, non-root launch, and HTTP health probe.
The Playwright image passed `npm ci`, local CLI 1.59.1 verification, removal of
global npm/npx, and all three browser launch probes. The ignored evidence
directory retains the three scan reports, Scout version, exact image IDs,
browser/package probes, and seven matching entries in
`SUPPLY_CHAIN_SHA256SUMS`.

The Playwright build is not bit-reproducible from its `FROM` digest alone:
`apt-get update && apt-get upgrade` resolves the public Noble repositories at
build time. The table and scan therefore bind this dated result to the exact
final image ID, not merely to source plus base digest. Prefer a newly reviewed
base carrying the required updates, or a repository snapshot with exact package
versions, then rebuild and rescan.

## Remediated Direct Pins

| Package | Old | Current |
| --- | --- | --- |
| click | 8.2.1 | 8.3.3 |
| Flask | 3.1.1 | 3.1.3 |
| gunicorn | 21.2.0 | 22.0.0 |
| Werkzeug | 3.1.3 | 3.1.6 |
| requests | 2.32.3 | 2.33.0 |
| cryptography | 46.0.5 | 48.0.1 |
| pypdf | 5.4.0 | 6.14.2 |
| python-dotenv | 1.0.0 | 1.2.2 |
| psycopg[binary] | 3.2.3 | 3.2.10 |

The only source use of `pypdf` is `PdfReader` in resume parsing, which keeps
the supported import/call shape. The resume regression suite passes; a clean
container install remains the deployment-level confirmation.

## Controls And Remaining Work

- Frontend dependencies are lockfile-based (`pnpm-lock.yaml`). Backend runtime
  declarations live in `requirements.txt`, test/tool declarations live in
  `requirements-test.txt`, and every resolved Python 3.12 version is pinned in
  `constraints-py312.txt`.
- The Python constraints are intentionally distribution-hash-free so one
  reviewed version graph works across Linux and Windows. CI, Docker, Render,
  local setup, and compliance installs must all pass the constraints file.
- Canonical Compose and Dockerfile images are immutable digest references,
  including PostgreSQL, Redis, Caddy, ClamAV, RedisInsight, MailHog, Alpine,
  nginx, Python, Node, and Playwright. The application SBOM does not inventory
  their image layers, so release evidence must retain the built image digests
  and fresh image-scan reports separately.
- Production Compose builds the final backend `runtime` target; only
  `fixture-seed` selects `e2e-fixtures`. Production and E2E services remain on
  different networks and the wrapper disables repository dotenv loading.
- Current CI blocks High/Critical findings in the full frontend-development and
  Playwright graphs; those thresholds do not prove that Low/Moderate findings
  are absent. The zero-advisory statements above come from the retained
  unfiltered reference audits. Final release evidence must retain unfiltered
  reports, or CI must lower those thresholds to enforce zero findings.
- License and third-party service terms are intentionally tracked in Phase 067;
  they are not inferred from vulnerability tooling.
- Keep production and full-development audits distinct in CI, re-run them after
  every lockfile or requirements change, and review provider/Stripe/service
  terms before enabling each processor.

## Evidence

The Python audit uses an isolated Python 3.12 tool environment so the host's
default interpreter cannot change marker evaluation. Run the block with
PowerShell 7.3 or newer so native-command failures terminate the evidence run.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$evidenceRoot = Join-Path 'graphify-out/supply-chain' (
  'scan-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
)
if (Test-Path -LiteralPath $evidenceRoot) { throw "Refusing stale output: $evidenceRoot" }
New-Item -ItemType Directory -Path $evidenceRoot | Out-Null

$expectedImageIds = [ordered]@{
  'changepreneurship-backend:phase116-verified' = 'sha256:1caf3582d90a9c0e3de6e25015450ee250bcd584f3da73ba806cce83a8940388'
  'changepreneurship-frontend:phase116-verified' = 'sha256:b1c9a05e58dd9c7be5f3b951ee1692888492dc7f2f0b9a2751601e3c28c8837c'
  'changepreneurship-playwright:phase116-verified' = 'sha256:717cac49d992be323989561ed345a406cd391368931fd2119ebfbc6240a6d582'
}
foreach ($entry in $expectedImageIds.GetEnumerator()) {
  $actual = (docker image inspect $entry.Key --format '{{.Id}}').Trim()
  if ($actual -ne $entry.Value) { throw "Image ID mismatch for $($entry.Key)" }
}

pnpm --dir changepreneurship-enhanced audit --prod --json |
  Tee-Object (Join-Path $evidenceRoot 'frontend-production-audit.json') | Out-Null
pnpm --dir changepreneurship-enhanced audit --json |
  Tee-Object (Join-Path $evidenceRoot 'frontend-full-audit.json') | Out-Null
npm --prefix playwright audit --json |
  Tee-Object (Join-Path $evidenceRoot 'playwright-audit.json') | Out-Null
uvx --python 3.12 --from pip-audit==2.10.1 pip-audit --strict --no-deps `
  -r changepreneurship-backend/constraints-py312.txt |
  Tee-Object (Join-Path $evidenceRoot 'python312-audit.txt') | Out-Null

docker scout version | Out-File (Join-Path $evidenceRoot 'docker-scout-version.txt')
docker scout cves --exit-code --only-severity critical,high `
  --output (Join-Path $evidenceRoot 'backend-critical-high.txt') `
  local://changepreneurship-backend:phase116-verified
docker scout cves --exit-code --only-severity critical,high `
  --output (Join-Path $evidenceRoot 'frontend-critical-high.txt') `
  local://changepreneurship-frontend:phase116-verified
docker scout cves --only-severity critical,high `
  --output (Join-Path $evidenceRoot 'playwright-critical-high.txt') `
  local://changepreneurship-playwright:phase116-verified

$playwrightScan = Get-Content -Raw (
  Join-Path $evidenceRoot 'playwright-critical-high.txt'
)
$cves = @(
  [regex]::Matches($playwrightScan, 'CVE-\d{4}-\d+').Value |
    Sort-Object -Unique
)
if (
  $playwrightScan -notmatch '0C\s+1H' -or
  $playwrightScan -notmatch 'gst-plugins-bad1\.0 1\.24\.2-1ubuntu4' -or
  $cves.Count -ne 1 -or $cves[0] -ne 'CVE-2025-3887'
) { throw 'Playwright Critical/High result is outside the approved exception' }

$browserProbe = @'
const { chromium, firefox, webkit } = require('playwright');
(async () => {
  for (const [name, type] of Object.entries({ chromium, firefox, webkit })) {
    const browser = await type.launch({ headless: true });
    console.log(`${name}: launched`);
    await browser.close();
  }
})().catch(error => { console.error(error); process.exit(1); });
'@
docker run --rm --entrypoint node changepreneurship-playwright:phase116-verified `
  -e $browserProbe |
  Tee-Object (Join-Path $evidenceRoot 'playwright-browser-launches.txt')
docker run --rm --entrypoint sh changepreneurship-playwright:phase116-verified `
  -lc 'set -eu; command -v npm >/dev/null && exit 1 || true; command -v npx >/dev/null && exit 1 || true; dpkg -s libgstreamer-plugins-bad1.0-0 | grep -Fx "Status: install ok installed"; ! dpkg -s gstreamer1.0-plugins-bad >/dev/null 2>&1' |
  Tee-Object (Join-Path $evidenceRoot 'playwright-runtime-packages.txt')

python -c "import sys; assert sys.version_info[:2] == (3, 12), sys.version"
python -m pytest changepreneurship-backend/tests/test_supply_chain_pins.py changepreneurship-backend/tests/test_python_dependency_lock.py changepreneurship-backend/tests/test_deployment_config.py -q
Get-ChildItem -LiteralPath $evidenceRoot -File |
  Get-FileHash -Algorithm SHA256
```

Regenerate the Python constraints only with Python 3.12 compatibility:

```powershell
uv pip compile changepreneurship-backend/requirements.txt changepreneurship-backend/requirements-test.txt --python-version 3.12 --universal --upgrade --no-annotate --output-file changepreneurship-backend/constraints-py312.txt
```
