# License And Third-Party Service Review

**Review date:** 2026-07-30
**Decision:** The exact working-tree dependency-compliance gate passes with no
policy findings. The worktree is not an immutable release candidate, so the
release must regenerate and retain its own artifacts. This review is an
engineering decision record, not legal advice, acceptance of third-party terms,
or approval to enable an external service.

## Dependency License Inventory

The current local production reference inventory resolves exactly **188**
application components: **129 npm packages** and **59 Python distributions**.
The unused direct npm dependency `or` was the only `Unknown` declaration and
has been removed from `package.json` and the canonical `pnpm-lock.yaml`.

`scripts/generate_compliance_artifacts.py` deterministically serializes the
resolved dependency set into CycloneDX 1.6 and SPDX 2.3 SBOMs, a third-party
notices bundle containing the installed license/notice texts, a machine-readable
license report, and SHA-256 checksums.
The reference bundle contains 188 CycloneDX components, 188 SPDX packages, 188
SPDX relationships, and four checksum entries.
The repository policy in `compliance/license-policy.json` fails on missing,
unapproved, GPL/AGPL, SSPL, BUSL, Commons Clause, or Elastic declarations. The
isolated `.github/workflows/compliance.yml` job is intended to install the same
production dependency manifests used by the application, enforce the policy,
and upload the artifact bundle for 30 days. The corrected dependency set uses
the wheel-backed `Flask-Limiter==3.9.2`, so the binary-only Python install gate
now resolves.

The ignored 2026-07-30 working-tree report under
`graphify-out/supply-chain/phase116-final-20260730/compliance/` records
`status: pass`, zero license-policy findings, three reviewed exact-version
Psycopg exceptions, and five input hashes that match the current package
manifest, lockfile, requirements, constraints, and license policy. It records
HEAD `5f3da1fc87a6316a20986e9a7c71f3707dfa0536`, but the input hashes—not that
revision alone—identify the dependency inputs. The controlled evidence record
must additionally bind the producer. This dated reference used
`scripts/generate_compliance_artifacts.py` SHA-256
`3a4f389007c2be4fc5d26fdeaa6386cd29efbe5654bcd09b7c189552105ad825`.
The producer hash plus the five input hashes identify the relevant dirty-tree
inputs; the bundle is not final release evidence.

Current vulnerability results are separate from that license report:
production frontend, complete frontend development, Playwright application
dependencies, and the Python 3.12 constraints all report zero advisories. The
full frontend graph initially reported 25 advisories; the refreshed lockfile
resolves them. Container-layer scanning is a separate gate: backend and
frontend report zero Critical/High findings, while the E2E-only Playwright image
reports one High finding, Ubuntu `CVE-2025-3887`, in the shared GStreamer
library required for WebKit launch. Docker Scout sees no fix in the public
Noble repositories consumed by the image. Canonical provides
`1.24.2-1ubuntu4+esm1` through Ubuntu Pro/ESM Apps; this build does not consume
that channel; see the [Ubuntu CVE record](https://ubuntu.com/security/CVE-2025-3887).

### Psycopg technical decision

The exact installed versions `psycopg==3.2.10`,
`psycopg-binary==3.2.10`, and `psycopg2-binary==2.9.11` declare LGPL terms
(the latter includes its upstream exceptions). They are allowed only by
package-and-version-specific technical exceptions:

- use the packages unmodified through Python's normal dynamic import boundary;
- ship the captured upstream license texts and source locations with every
  distribution;
- rerun this gate for any version or packaging change; and
- replace the binary variants with a system-linked build if the distribution
  owner chooses a stricter posture.

That is a reproducible engineering control, not a legal conclusion. The CI
exception cannot be generalized to another package or version and does not
prevent a product owner or qualified counsel from requiring a different
distribution model.

## Third-Party Services In The Current Code

| Service | Current use | Required approval before enablement |
| --- | --- | --- |
| Groq / configured LLM provider | Optional consented, metered insights | Provider terms, data-use/retention, model access, account quota, geographic handling, and protected credential owner. |
| OpenAI / Azure / Anthropic / Gemini / Mistral | Client support exists but no authorized live verification occurred | Same provider approval; configure only a documented, priced provider and do not infer approval from code support. |
| Ollama-compatible endpoint | Optional self-hosted/remote client support through `OLLAMA_URL`; no authorized live verification occurred | Model/image license, host ownership, data boundary, retention, patching, capacity, and protected network access. |
| Stripe | Optional hosted one-time credit Checkout and signed webhooks | Stripe account/KYC, terms, tax/consumer obligations, webhook endpoint ownership, and support/chargeback process. |
| PostgreSQL / Redis / Caddy | Self-hosted application, cache, and edge dependencies in canonical Compose | Image licenses/digests, hosting agreement, patch cadence, backup/restore, and operator access control. |
| ClamAV | Mandatory production upload scanner in canonical Compose; uploads fail closed when it is unavailable | Image/engine/signature-database license and distribution terms, image digest, signature update/incident owner, capacity, and patch cadence. |
| RedisInsight | Default-stack internal Redis administration UI, proxied through Caddy | Image/license terms and digest, authenticated operator-only access, patch cadence, and removal/disablement when not operationally required. |
| MailHog | `dev-tools` profile SMTP catcher for local testing only | Pinned image/license review, loopback-only UI, synthetic data only, and explicit exclusion from production. |
| SMTP/external accounts | Optional real execution only after consent/approval | Provider-specific terms, authorization scopes, token retention, recipient policy, and abuse/complaint handling. |

## Release Gates

1. Keep the dependency compliance workflow required on protected branches; it
   must generate the inventory and fail closed on unresolved, forbidden, or
   unapproved licenses.
2. Preserve the exact-version Psycopg technical conditions above. A changed
   package/version has no exception and fails the gate.
3. Generate the final dependency bundle in Linux CI from the same
   production-only dependency artifacts used by the release images. Record OS,
   architecture, libc, complete Python and pnpm versions, selected wheel/package
   artifact identities, the evidence-generator SHA-256, and all dependency
   input hashes. The Windows 188-component bundle is reference-only.
4. Retain the SPDX, CycloneDX, notices, license report, checksum bundle,
   unfiltered application-audit reports, and digest-bound image-scan reports
   with each release record. Inventory and pin every canonical Compose image,
   including default/operator and development-profile services.
   Container-image/OS SBOM coverage remains a deployment pipeline
   responsibility because the application-dependency job does not inspect
   image layers.
5. Keep the Playwright image E2E-only and do not publish or deploy it as an
   application runtime. Record the current public-repository-versus-ESM decision
   for `CVE-2025-3887`, retain the exact one-High allowlist and three-browser
   launch proof, and re-review the exception before every release and no later
   than 2026-08-30.
6. Record service-account owner, accepted terms version/date, approved data
   categories, region, retention, billing, and emergency contact for every
   enabled processor.
7. Disable unsupported provider/external-service paths until their gate is
   complete; source presence is not enablement approval.

## Operating evidence register

Keep the following evidence in the controlled release record, not this
repository: release revision; generator, policy, manifest, lockfile,
requirements, and constraints hashes; target platform and selected distribution identities;
frontend, Playwright, and Python audit reports; Docker/Scout versions; exact
container image IDs; Critical/High scan reports; Playwright npm/npx and
three-browser probes; SBOM/notices checksums; unresolved-license/CVE decisions;
and the approver/date. For every enabled processor also record the
service-account owner, terms version/date, data categories, region, retention
commitment, billing owner, and incident contact.

The vulnerability audits and license gate answer different questions. Neither
one proves service authorization. Release approval must explicitly state that
distinction. If the SBOM/notices bundle or a required service approval is
missing, leave the related provider/external executor disabled and stop the
release rather than treating code support as permission to operate.

## Evidence

Reproduce the reference inventory only from a Python 3.12 production-only venv
and the frozen frontend production install. Keep both under ignored paths and
use PowerShell 7.3 or newer so native-command failures terminate the run.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$runRoot = Join-Path 'graphify-out/supply-chain' (
  'compliance-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
)
if (Test-Path -LiteralPath $runRoot) { throw "Refusing stale output: $runRoot" }
New-Item -ItemType Directory -Path $runRoot | Out-Null

$complianceVenv = Join-Path $runRoot 'venv'
$complianceOutput = Join-Path $runRoot 'artifacts'
uv venv --python 3.12 --seed $complianceVenv
$compliancePython = Join-Path $complianceVenv 'Scripts/python.exe'
& $compliancePython -c "import sys; assert sys.version_info[:2] == (3, 12), sys.version"
& $compliancePython -m pip install --disable-pip-version-check --only-binary=:all: -c changepreneurship-backend/constraints-py312.txt pip==26.1.2
& $compliancePython -m pip install --disable-pip-version-check --only-binary=:all: -r changepreneurship-backend/requirements.txt -c changepreneurship-backend/constraints-py312.txt
pnpm --dir changepreneurship-enhanced install --frozen-lockfile --prod --ignore-scripts

$expectedProducerHash = '23ae2582384056395336b77aeba5db6b806f54c7b289b8b74be1a97f6fb39f68'
$actualProducerHash = (
  Get-FileHash -Algorithm SHA256 scripts/generate_compliance_artifacts.py
).Hash.ToLowerInvariant()
if ($actualProducerHash -ne $expectedProducerHash) {
  throw 'Compliance producer changed; review it and record a new approved hash'
}

& $compliancePython scripts/generate_compliance_artifacts.py --self-test
& $compliancePython scripts/generate_compliance_artifacts.py --output $complianceOutput
$report = Get-Content -Raw (Join-Path $complianceOutput 'license-report.json') |
  ConvertFrom-Json
if ($report.status -ne 'pass' -or @($report.findings).Count -ne 0) {
  throw 'Dependency compliance gate did not pass cleanly'
}
Get-Content (Join-Path $complianceOutput 'SHA256SUMS') | ForEach-Object {
  if ($_ -notmatch '^([0-9a-f]{64})\s+(.+)$') { throw "Invalid checksum line: $_" }
  $expected = $Matches[1]
  $artifact = Join-Path $complianceOutput $Matches[2]
  $actual = (Get-FileHash -Algorithm SHA256 $artifact).Hash.ToLowerInvariant()
  if ($actual -ne $expected) { throw "Checksum mismatch: $artifact" }
}
$report | ConvertTo-Json -Depth 8
rg -n "Groq|OpenAI|Anthropic|Gemini|Mistral|Ollama|Stripe|Redis|PostgreSQL|Caddy|ClamAV|RedisInsight|MailHog|SMTP" changepreneurship-backend/src docker-compose.yml Caddyfile
```
