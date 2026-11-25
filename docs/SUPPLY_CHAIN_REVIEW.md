# Supply-Chain And Dependency Review

**Latest local dependency review:** 2026-09-19

Current 2026-10-20 source work and verification limits are recorded in the
[stable-version audit](verification/2026-10-20-current-stable-audit.md) and
[promotion gate](verification/2026-10-20-local-promotion-status.md). The dated
package/image findings below are historical, not the refreshed candidate's
current dependency versions or release acceptance.

The new [offline container-evidence workflow](OFFLINE_CONTAINER_VERIFICATION.md)
adds a read-only full-inventory planner/verifier and an explicitly invoked local
Trivy adapter. It requires all 17 roles, exact image/source/build identities,
fresh shared databases, native reports and successful stage receipts. Its
synthetic contract tests are **not** a real container scan; the new adapter has
not yet completed a real full-inventory run. No old waiver or historical scan
is carried forward as acceptance. The separate [snapshot exporter](VERIFICATION_SNAPSHOTS.md)
provides genuine sanitized Git context without copying host credentials or a
dirty working tree. Both workflows retain explicit resource and trust limits.

## Current local candidate

The fresh advisory queries identified the pinned Nano ID 3.3.17, pypdf 6.15.0
and pip 26.1.2. The candidate now pins Nano ID **3.3.18**, pypdf **6.16.1** and
pip **26.2.1**. Package declarations, the frontend lockfile, Python constraints,
Docker builds, Render build commands and CI installation commands are aligned.
The backend runtime also installs the patched pip from its offline wheelhouse;
upgrading only the separate wheel-builder stage would not update runtime pip.

The fresh frontend production and complete-graph audits, Playwright npm audit
and Python constraints audit report **no known vulnerabilities**. These are
point-in-time dependency-advisory checks, not a new container/OS scan, license
acceptance, proof of exploit absence or a published release.

The actual PostCSS build-tool caller uses a fixed six-character non-secure ID;
no founder-controlled custom-generator call was found. The Nano ID dependency
finding is therefore not a demonstrated remote application exploit. The
[upstream patch](https://github.com/ai/nanoid/commit/e10f8d4) addresses the residual
native async generator case. A new frontend regression follows the real
Vite/PostCSS dependency resolution, checks the patched version, and exercises
zero-size and ordinary Node generator behavior; it does not pretend to test a
React Native application.

Authenticated PDF uploads do reach `PdfReader` and `page.extract_text()` inside
the application's scanner, size, page and decoded-content limits. That is
relevant to the [upstream XForm extraction advisory](https://github.com/py-pdf/pypdf/security/advisories/GHSA-763m-79hh-57f2).
No application outline-reading or PDF-writing path was found, and no working
application exploit was demonstrated. Existing real valid/hostile PDF tests
remain required because the extraction guard uses private pypdf helpers.
The [pip correction](https://pip.pypa.io/en/stable/news/#v26-2) concerns package
installation from a malicious index, not a founder upload-to-pip path.

Use [the release plan](PRODUCT_RELEASE_PLAN.md) for the final containing-candidate
test results and remaining release gates. Existing image findings below are
historical and must not be carried forward as current image-scan evidence.
**Review date:** 2026-10-20

The dependency and image results below are retained as dated historical
evidence. The current runtime candidate uses Python 3.15.0 and the shared
`constraints-py315.txt` file; the older Python 3.12 results do not validate
this candidate.

## Dated Dependency Results

The numerical image findings below retain the 2026-07-30 reference. Earlier
dependency evidence is exact-head GitHub Actions at
`3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b`: CI `31232727902` and
License/SBOM `31232727899` both passed their locked dependency audits.

- The dated frontend lockfile reported **0 vulnerabilities** in
  both the production selection and the complete development graph.
- The dated Playwright application lockfile reported **0 vulnerabilities**.
- The backend production requirements audit initially found 41 advisories in
  seven direct pins and an unavailable `psycopg[binary]==3.2.3` artifact.
- The remediated requirement pins resolved and Python 3.12 `pip-audit 2.10.1`
  reported
  **no known vulnerabilities** across all 97 pinned runtime and test/tool
  constraints.
- The frontend's complete development dependency graph initially reported 25
  advisories. The dated remediated lockfile reported **0 vulnerabilities** in
  both the production and complete development graphs.
- The backend runtime and test graphs resolve through the same universal Python
  3.12 constraints file. The current local candidate uses
  `Flask-Limiter==4.1.1`; its application tests and binary-only runtime package
  installation passed in an isolated Python 3.12 container. Exact-head hosted
  CI is currently unavailable, and the historical compliance-artifact results
  below do not cover this dependency revision.

## Historical Partial Container Verification

The following 2026-07-30 result is retained as historical evidence only. It
covered three locally built images, not the `backend-e2e-fixtures` target or
any of the digest-pinned Dockerfile base and Compose service images. It is
therefore a partial scan, not current release evidence. Do not reuse these
image IDs after source, lockfile, Dockerfile, or base-image changes.

Those no-cache builds used Docker Engine 29.5.2 and Docker Scout 1.21.0:

| Image | Local image digest | Packages | Critical | High |
| --- | --- | ---: | ---: | ---: |
| Backend `runtime` | `sha256:1caf3582d90a9c0e3de6e25015450ee250bcd584f3da73ba806cce83a8940388` | 111 | 0 | 0 |
| Frontend | `sha256:b1c9a05e58dd9c7be5f3b951ee1692888492dc7f2f0b9a2751601e3c28c8837c` | 26 | 0 | 0 |
| Playwright E2E | `sha256:717cac49d992be323989561ed345a406cd391368931fd2119ebfbc6240a6d582` | 827 | 0 | 1 |

The historical Playwright result is Ubuntu `CVE-2025-3887` in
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
The prior Playwright 1.59.1 image passed `npm ci`, CLI version verification,
removal of global npm/npx, and all three browser launch probes. The ignored
historical evidence directory retains the three scan reports, Scout version,
exact image IDs, browser/package probes, and seven matching entries in
`SUPPLY_CHAIN_SHA256SUMS`. Those IDs remain unchanged in this dated record and
do not describe a later candidate. The prior Dockerfile froze Ubuntu
repositories to a dated snapshot; its image ID, complete scan, and browser
proof were required before release.

### 2026-10-15 Playwright Candidate

The current draft updates both `@playwright/test` and the MCR browser image to
Playwright 1.64.1, pinned to OCI index digest
`sha256:7852dc5a7d72f5fe458a597d690f6c42fbc8e9e26ddfa95f8e6ef552558d9bbf`.
It removes the separate Ubuntu apt update/upgrade step that failed in hosted CI
because snapshot file requests returned HTTP 500/502/503, while retaining the
GStreamer plugin purge and WebKit shared-library check. The official image is
documented to contain the matching Playwright browsers and system libraries
([Playwright Docker documentation](https://playwright.dev/docs/docker)). This
candidate has not yet passed an image build, browser launch, or complete scan;
exact-head hosted CI must provide that evidence before release.

## Historical Remediated Direct Pins (2026-10-15)

| Package | Old | Current |
| --- | --- | --- |
| click | 8.2.1 | 8.3.3 |
| Flask | 3.1.1 | 3.1.3 |
| gunicorn | 21.2.0 | 22.0.0 |
| Werkzeug | 3.1.3 | 3.1.6 |
| requests | 2.32.3 | 2.33.0 |
| cryptography | 46.0.5 | 48.0.1 |
| pypdf | 5.4.0 | 6.15.0 |
| python-dotenv | 1.0.0 | 1.2.2 |
| psycopg[binary] | 3.2.3 | 3.2.10 |

The only source use of `pypdf` is the bounded resume-PDF parser. `6.15.0`
replaces `6.14.2` after CI identified CVE-2026-71852 and CVE-2026-71870 in the
older pin. The bounded RTL extraction shim was updated for the 6.15.0 helper
contract, and all 16 focused resume/PDF tests passed before exact-head backend
CI completed successfully.

The frontend production graph also received a narrow `nanoid` override from
`3.3.16` to `3.3.17` after exact-head CI surfaced a HIGH advisory in the
`@tailwindcss/vite -> vite -> postcss -> nanoid` path. Local `pnpm audit --prod`
and all 184 frontend tests passed; the exact-head frontend and License/SBOM jobs
then passed in GitHub Actions.

## Controls And Remaining Work

- Frontend dependencies are lockfile-based (`pnpm-lock.yaml`). Backend runtime
  declarations live in `requirements.txt`, test/tool declarations live in
  `requirements-test.txt`, and every resolved Python 3.15 version is pinned in
  `constraints-py315.txt`.
- The Python constraints are intentionally distribution-hash-free so one
  reviewed version graph works across Linux and Windows. CI, Docker, Render,
  local setup, and compliance installs must all pass the constraints file.
- Canonical Compose and Dockerfile images are immutable digest references,
  including PostgreSQL, Redis, Caddy, ClamAV, RedisInsight, Mailpit, Alpine,
  nginx, Python, Node, and Playwright. Run the generator's
  `--container-inventory-only` mode at the frozen revision; its
  `container-images.json` is the authoritative release scan plan. The current
  source produces 17 `scan_status: required` targets: five canonical built
  artifacts and twelve unique source/base/service images, including the
  separate glibc Node toolchain for Playwright. Application provenance remains
  bound to the frontend/backend Dockerfiles, not the test runner's Node base.
  Distinct variants of a source repository have distinct scan receipt roles.
  The application SBOM
  does not inventory their image layers. The backend `wheels` stage is a
  transient build input rather than a releasable artifact; the compliance gate
  retains every wheel hash and the plan separately scans its pinned Python base.
- Production Compose builds the final backend `runtime` target; only
  `fixture-seed` selects the separately scanned `backend-e2e-fixtures` target.
  The production frontend and `frontend-e2e` are separate scan targets because
  `frontend-e2e` compiles a distinct artifact with the exact
  `VITE_APP_MODE=E2E` build argument. Reused backend artifacts are scanned once
  while the plan records every default, `e2e`, and `dev-tools` Compose
  consumer. Production and E2E services remain on different networks and the
  wrapper disables repository dotenv loading.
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

## Release Image Evidence

Run this block only from the frozen candidate revision with PowerShell 7.3 or
newer. It creates `container-images.json`, builds all five canonical local
artifacts, pulls every digest-pinned source image (including the Alpine E2E
configuration guard and every profile-gated service), and preserves four
artifacts per image: image metadata (ID, OS, architecture, and platform),
unfiltered CVEs, the Critical/High gate report, and a CycloneDX image-layer
SBOM. Every build and pull explicitly targets `linux/amd64`; a different local
image platform fails before vulnerability evidence is accepted. The plan starts at
`scan_status: required`; the files produced by the commands are the evidence.
No current scan result is asserted by this document.

Use a clean detached worktree for the candidate. The command refuses tracked,
staged, untracked, or ignored paths before it assigns `HEAD` to any build or
evidence artifact. This also covers ignored files that a `COPY . .` build stage
could include when its `.dockerignore` does not exclude them, so a working-tree
image cannot be mislabeled as a commit.
If the exact Playwright-only CVE exception is still needed, the accountable
reviewer must re-review it for the frozen revision and set
`PLAYWRIGHT_CVE_2025_3887_REVIEWED_REVISION` to that 40-character revision.
The executable gate never accepts that exception after
`2026-08-30T23:59:59Z`; renewal requires a reviewed source change. When the
exception is accepted, its CVE, frozen and reviewed revisions, deadline, UTC
gate time, and decision are retained in a hashed per-image JSON artifact.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$releasePlatform = 'linux/amd64'
$revision = (& git rev-parse HEAD).Trim()
if ($revision -notmatch '^[0-9a-f]{40}$') { throw 'Freeze an exact Git revision first' }
$playwrightExceptionDeadlineUtc = [DateTimeOffset]'2026-08-30T23:59:59Z'
$playwrightExceptionReviewedRevision = [Environment]::GetEnvironmentVariable(
  'PLAYWRIGHT_CVE_2025_3887_REVIEWED_REVISION',
  'Process'
)
$dirtyPaths = @(
  & git status --porcelain=v1 --untracked-files=all --ignored=matching --ignore-submodules=none
)
if ($dirtyPaths.Count -ne 0) {
  $dirtyPaths | ForEach-Object { Write-Error $_ -ErrorAction Continue }
  throw 'Refusing release evidence from a dirty, untracked, or ignored working tree'
}
$evidenceRoot = Join-Path 'graphify-out/supply-chain' (
  'release-' + $revision.Substring(0, 12) + '-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
)
if (Test-Path -LiteralPath $evidenceRoot) { throw "Refusing stale output: $evidenceRoot" }
$planRoot = Join-Path $evidenceRoot 'plan'
$imageEvidenceRoot = Join-Path $evidenceRoot 'images'
New-Item -ItemType Directory -Path $planRoot, $imageEvidenceRoot | Out-Null

python scripts/generate_compliance_artifacts.py `
  --container-inventory-only `
  --revision $revision `
  --release-tag $revision `
  --release-platform $releasePlatform `
  --output $planRoot
$planPath = Join-Path $planRoot 'container-images.json'
$plan = Get-Content -Raw -LiteralPath $planPath | ConvertFrom-Json
if (
  $plan.scan_status -ne 'required' -or
  [int]$plan.required_image_count -ne @($plan.images).Count -or
  $plan.release_platform.os -ne 'linux' -or
  $plan.release_platform.architecture -ne 'amd64' -or
  $plan.release_platform.platform -ne $releasePlatform
) { throw 'Container scan plan is incomplete' }

foreach ($image in @($plan.images | Where-Object kind -eq 'built')) {
  $command = @($image.build.command)
  $commandArguments = @($command | Select-Object -Skip 1)
  & $command[0] @commandArguments
}
foreach ($image in @($plan.images | Where-Object kind -eq 'source')) {
  docker pull --platform $releasePlatform $image.reference
}

docker scout version |
  Out-File (Join-Path $evidenceRoot 'docker-scout-version.txt')
$ordinal = 0
$gateFailures = @()
foreach ($image in @($plan.images)) {
  $ordinal++
  $slug = '{0:D2}-{1}' -f $ordinal, $image.role
  $reference = [string]$image.reference
  $localTarget = 'local://' + $reference
  $inspection = @(docker image inspect $reference | ConvertFrom-Json)
  if ($inspection.Count -ne 1) {
    throw "Expected one local image for $reference, found $($inspection.Count)"
  }
  $actualOs = [string]$inspection[0].Os
  $actualArchitecture = [string]$inspection[0].Architecture
  $actualPlatform = "$actualOs/$actualArchitecture"
  $imageMetadata = [ordered]@{
    reference = $reference
    image_id = [string]$inspection[0].Id
    os = $actualOs
    architecture = $actualArchitecture
    platform = $actualPlatform
    target_platform = $releasePlatform
  }
  $imageMetadata | ConvertTo-Json -Depth 3 |
    Set-Content -Encoding utf8 `
      (Join-Path $imageEvidenceRoot ($slug + '-image-metadata.json'))
  if ($actualPlatform -ne $releasePlatform) {
    throw "Unexpected local image platform for $reference: $actualPlatform"
  }
  docker scout cves `
    --output (Join-Path $imageEvidenceRoot ($slug + '-cves-unfiltered.txt')) `
    $localTarget

  $gatePath = Join-Path $imageEvidenceRoot ($slug + '-critical-high.txt')
  if ($image.kind -eq 'built' -and $image.role -eq 'playwright-e2e') {
    docker scout cves --only-severity critical,high `
      --output $gatePath $localTarget
    $gate = Get-Content -Raw -LiteralPath $gatePath
    $cves = @(
      [regex]::Matches($gate, 'CVE-\d{4}-\d+').Value | Sort-Object -Unique
    )
    $zeroCriticalHigh = $gate -match '0C\s+0H'
    $matchesKnownException = (
      $gate -match '0C\s+1H' -and
      $gate -match 'gst-plugins-bad1\.0 1\.24\.2-1ubuntu4' -and
      $cves.Count -eq 1 -and $cves[0] -eq 'CVE-2025-3887'
    )
    $exceptionGateTimestampUtc = [DateTimeOffset]::UtcNow
    $exceptionDecisionIsCurrent = (
      $exceptionGateTimestampUtc -le $playwrightExceptionDeadlineUtc -and
      $playwrightExceptionReviewedRevision -eq $revision
    )
    $exactException = $matchesKnownException -and $exceptionDecisionIsCurrent
    if ($exactException) {
      [ordered]@{
        schema_version = 1
        cve = 'CVE-2025-3887'
        image_reference = $reference
        frozen_revision = $revision
        reviewed_revision = $playwrightExceptionReviewedRevision
        reviewed_revision_matches = ($playwrightExceptionReviewedRevision -eq $revision)
        review_deadline_utc = $playwrightExceptionDeadlineUtc.ToString('o')
        gate_timestamp_utc = $exceptionGateTimestampUtc.ToString('o')
        accepted = $true
      } | ConvertTo-Json -Depth 3 |
        Set-Content -Encoding utf8 `
          (Join-Path $imageEvidenceRoot ($slug + '-exception-decision.json'))
    }
    if ($matchesKnownException -and -not $exceptionDecisionIsCurrent) {
      $gateFailures += (
        'Playwright CVE-2025-3887 exception expired or was not re-reviewed ' +
        'for the frozen revision'
      )
    } elseif (-not ($zeroCriticalHigh -or $exactException)) {
      $gateFailures += 'Final Playwright image is outside its exact one-High exception'
    }
  } else {
    $PSNativeCommandUseErrorActionPreference = $false
    docker scout cves --exit-code --only-severity critical,high `
      --output $gatePath $localTarget
    $gateExitCode = $LASTEXITCODE
    $PSNativeCommandUseErrorActionPreference = $true
    if ($gateExitCode -ne 0) {
      $gateFailures += "$($image.role) failed its zero Critical/High gate"
    }
  }

  docker scout sbom --format cyclonedx `
    --output (Join-Path $imageEvidenceRoot ($slug + '-sbom.cdx.json')) `
    $localTarget
}

$playwrightImage = (
  $plan.images | Where-Object { $_.kind -eq 'built' -and $_.role -eq 'playwright-e2e' }
)
$playwrightReference = [string]$playwrightImage.reference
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
docker run --rm --platform $releasePlatform `
  --entrypoint node $playwrightReference -e $browserProbe |
  Tee-Object (Join-Path $evidenceRoot 'playwright-browser-launches.txt')
docker run --rm --platform $releasePlatform `
  --entrypoint sh $playwrightReference `
  -lc 'set -eu; command -v npm >/dev/null && exit 1 || true; command -v npx >/dev/null && exit 1 || true; dpkg -s libgstreamer-plugins-bad1.0-0 | grep -Fx "Status: install ok installed"; ! dpkg -s gstreamer1.0-plugins-bad >/dev/null 2>&1' |
  Tee-Object (Join-Path $evidenceRoot 'playwright-runtime-packages.txt')

pnpm --dir changepreneurship-enhanced audit --prod --json |
  Tee-Object (Join-Path $evidenceRoot 'frontend-production-audit.json') | Out-Null
pnpm --dir changepreneurship-enhanced audit --json |
  Tee-Object (Join-Path $evidenceRoot 'frontend-full-audit.json') | Out-Null
npm --prefix playwright audit --json |
  Tee-Object (Join-Path $evidenceRoot 'playwright-audit.json') | Out-Null
uvx --python 3.15 --from pip-audit==2.10.1 pip-audit --strict --no-deps `
  -r changepreneurship-backend/constraints-py315.txt |
  Tee-Object (Join-Path $evidenceRoot 'python315-audit.txt') | Out-Null

python -m pytest changepreneurship-backend/tests/test_supply_chain_pins.py changepreneurship-backend/tests/test_python_dependency_lock.py changepreneurship-backend/tests/test_deployment_config.py -q
$hashLines = foreach ($hash in (
  Get-ChildItem -LiteralPath $evidenceRoot -Recurse -File |
    Get-FileHash -Algorithm SHA256
)) {
  '{0}  {1}' -f $hash.Hash.ToLowerInvariant(), $hash.Path
}
$hashLines | Set-Content (Join-Path $evidenceRoot 'EVIDENCE_SHA256SUMS.txt')
if ($gateFailures.Count -ne 0) {
  $gateFailures | ForEach-Object { Write-Error $_ -ErrorAction Continue }
  throw 'One or more image gates failed; retain all reports and stop the release'
}
```

Regenerate the current Python constraints against the stable Python 3.15 runtime:

```powershell
uv pip compile changepreneurship-backend/requirements.txt changepreneurship-backend/requirements-test.txt --python-version 3.15 --universal --upgrade --no-annotate --output-file changepreneurship-backend/constraints-py315.txt
```
