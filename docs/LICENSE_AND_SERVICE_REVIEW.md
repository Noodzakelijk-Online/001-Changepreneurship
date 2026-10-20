# License And Third-Party Service Review

**Review date:** 2026-08-01
**Decision:** The 2026-07-30 local dependency-compliance result remains a
historical passing reference, but it resolved dependencies on the host rather
than in the Alpine environments selected by the release Dockerfiles. It is not
release evidence. The current release gate must regenerate and retain an
Alpine-provenance bundle at the frozen revision. This is an engineering
decision record, not legal advice, acceptance of third-party terms, or approval
to enable an external service.

## Dependency License Inventory

The dated local production reference inventory resolves exactly **188**
application components: **129 npm packages** and **59 Python distributions**.
The unused direct npm dependency `or` was the only `Unknown` declaration and
has been removed from `package.json` and the canonical `pnpm-lock.yaml`.

`scripts/generate_compliance_artifacts.py` deterministically serializes a
resolved dependency set into CycloneDX 1.6 and SPDX 2.3 application SBOMs, a
third-party notices bundle containing installed license/notice texts, a
machine-readable license report, dependency provenance, a canonical container
scan plan, and SHA-256 checksums. The historical reference bundle predates the
two provenance artifacts and contains 188 CycloneDX components, 188 SPDX
packages, 188 SPDX relationships, and four checksum entries.
The repository policy in `compliance/license-policy.json` fails on missing,
unapproved, GPL/AGPL, SSPL, BUSL, Commons Clause, or Elastic declarations. The
isolated `.github/workflows/compliance.yml` job builds the backend `wheels` and
`runtime` stages, materializes the pnpm production graph inside the exact Node
Alpine base, runs the generator inside the built backend runtime, enforces the
policy, and uploads the artifact bundle for 30 days. Host Ubuntu installs remain
vulnerability-audit inputs only. The corrected dependency set uses
the wheel-backed `Flask-Limiter==4.1.1`, so the binary-only Python install gate
now resolves.

The ignored 2026-07-30 working-tree report under
`graphify-out/supply-chain/phase116-final-20260730/compliance/` records
`status: pass`, zero license-policy findings, three reviewed exact-version
Psycopg exceptions, and five hashes for the then-current package manifest,
lockfile, requirements, constraints, and license policy. It records HEAD
`5f3da1fc87a6316a20986e9a7c71f3707dfa0536` and
`scripts/generate_compliance_artifacts.py` SHA-256
`3a4f389007c2be4fc5d26fdeaa6386cd29efbe5654bcd09b7c189552105ad825`.
None of those five archived input hashes or the archived producer hash matches
the live working tree. They identify only the dated dirty-tree inputs; the
bundle is not current or final release evidence.

### Canonical Alpine release provenance

The release job copies every wheel and its SHA-256 from the backend Dockerfile's
`wheels` stage into `--python-wheelhouse`. It creates the frontend production
tree by copying the manifests and installed `node_modules` from the frontend
Dockerfile's actual `build` stage, then runs `pnpm licenses list --prod --json`
inside that same image using the package-index store recorded by the build-stage
install. It records Alpine version, musl version, architecture, Node, pnpm,
digest-pinned base-image reference, build-stage tag, and local image ID in
`node-runtime-provenance.json`. The same host directory is mounted at
`/inventory/frontend` in the frontend-build and backend containers, so the
package paths used to capture notices remain valid.

The generator itself executes inside the candidate backend `runtime` image.
`--require-alpine-runtime` rejects Ubuntu/non-Alpine or glibc provenance,
rejects a Node base that differs from the Dockerfile, requires the canonical
backend runtime and frontend build-stage references plus valid local image IDs,
and records the generator hash plus manifests, provenance inputs, and wheelhouse
manifest hash. The resulting `dependency-provenance.json` identifies every
wheel filename and SHA-256;
`container-images.json` separately inventories all built, base, and Compose
service images with `scan_status: required`. Neither inventory claims that
container vulnerability scans ran.

The dated vulnerability results are separate from that license report:
production frontend, complete frontend development, Playwright application
dependencies, and the Python 3.12 constraints all report zero advisories. The
full frontend graph initially reported 25 advisories; the refreshed lockfile
resolves them. Container-layer scanning is a separate gate: backend and
frontend report zero Critical/High findings, while the E2E-only Playwright image
reports one High finding, Ubuntu `CVE-2025-3887`, in the shared GStreamer
library required for WebKit launch. Docker Scout saw no fix in the repositories
consumed by that historical image. Canonical provides
`1.24.2-1ubuntu4+esm1` through Ubuntu Pro/ESM Apps; this build does not consume
that channel; see the [Ubuntu CVE record](https://ubuntu.com/security/CVE-2025-3887).
The current Playwright Dockerfile now uses a dated Ubuntu snapshot, but no
updated image result is recorded here; rebuild and run the complete 17-image
plan in `SUPPLY_CHAIN_REVIEW.md` before release.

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

## Runtime And Code-Configured Services

Presence in this table means the repository contains an integration or runtime
dependency. It does not mean an account, processor, or live route is approved
or enabled.

| Service | Current use | Required approval before enablement |
| --- | --- | --- |
| Groq | The consented, metered insights route is the only reachable live AI path; it is disabled without a key, explicit prices, consent, credits, and the safety gate. | Provider terms, data-use/retention, model access, account quota, geographic handling, pricing owner, and protected credential owner. |
| OpenAI / Azure OpenAI / Anthropic / Gemini / Mistral | Dormant client implementations exist, but the current generic client guard prevents non-mock dispatch and canonical runtime manifests deliberately inject none of their configuration. | Do not describe these as supported or enable them until the unreachable path is deliberately implemented, priced, consented, tested, and separately approved. |
| Ollama-compatible endpoint | Dormant client code can accept `OLLAMA_URL`, but the generic client guard prevents dispatch and canonical runtime manifests neither inject that setting nor run an Ollama service. | Model/image license, host ownership, data boundary, retention, patching, capacity, protected network access, and an explicit reachable deployment before enablement. |
| Stripe | Optional hosted one-time credit Checkout and signed webhooks | Stripe account/KYC, terms, tax/consumer obligations, webhook endpoint ownership, and support/chargeback process. |
| MicroMentor-compatible API | Authenticated mentor search can call a configured external endpoint, but canonical Compose/Render manifests do not supply its URL/token. A separate send client has no current caller. | Endpoint/operator identity, API terms, founder-data fields, consent, credential owner, retention/region, rate limits, failure semantics, and explicit manifest wiring before enablement. |
| PostgreSQL / Redis / Caddy | Self-hosted application, cache, and edge dependencies in canonical Compose | Image licenses/digests, hosting agreement, patch cadence, backup/restore, and operator access control. |
| ClamAV | Mandatory production upload scanner in canonical Compose; Render expects an operator-supplied ClamAV-compatible endpoint. Uploads fail closed when the scanner is unavailable. | Image/engine/signature-database license and distribution terms, image digest, hosted endpoint owner, signature update/incident owner, capacity, and patch cadence. |
| RedisInsight | The container is network-internal, but Caddy makes `/redis-ui/` publicly addressable behind Basic Auth. | Image/license terms and digest, strong operator-only credentials, patch cadence, exposure monitoring, and removal/disablement when not operationally required. |
| MailHog | `dev-tools` profile SMTP catcher for local testing only; it is not automatically wired to the SMTP executor. | Pinned image/license review, loopback-only UI, synthetic data only, explicit test wiring, and exclusion from production. |
| Generic SMTP account | Optional app-password/SMTP-credential delivery on ports 465/587 after consent and feature approval; Gmail/Outlook OAuth is not implemented. | Provider-specific terms, credential retention, sender authorization, recipient policy, bounce/abuse handling, and incident owner. |

LinkedIn, calendar, Gmail, and Outlook names that appear only in models, enums,
or future-facing copy are not operational integrations and are intentionally
not represented as enabled services.

## Build, Hosting, And Edge Dependencies

These services do not all receive founder content, but they are part of the
tracked build/deployment boundary and require an owner. A deployment that does
not use a listed optional target should record it as disabled, not silently omit
it from the release decision.

| Service | Repository use | Required approval or control |
| --- | --- | --- |
| Render | `render.yaml` defines a deployment target; this file alone does not prove a live Render deployment. | Account and billing owner, region, data/storage/log retention, secret management, deploy access, backup/restore, and incident contact. |
| GitHub Actions and artifact storage | CI executes repository code and the compliance workflow retains artifacts for 30 days. | Repository/organization owner, protected branches, least-privilege tokens, action-SHA review, artifact access/retention, and incident response. |
| PyPI and npm registries | Backend wheels and frontend/Playwright packages are downloaded from version-locked dependency graphs. | Registry terms, dependency provenance, lock/constraint review, outage/cache policy, and an owner for compromise response. |
| Docker Hub and Microsoft Container Registry | Canonical Compose/Dockerfile bases are pulled by immutable digest from Docker Hub namespaces and `mcr.microsoft.com`. | Registry terms/rate limits, namespace authenticity, digest-change review, mirror/availability plan, and image-license review. |
| Ubuntu snapshot service | The E2E-only Playwright build resolves OS updates from a dated `snapshot.ubuntu.com` source. | Snapshot timestamp/change review, package-license and CVE decision, availability/mirroring plan, and no extension of the Playwright exception to other images. |
| Gitleaks, pip-audit, npm/pnpm audit, Docker Scout, and advisory sources | CI scans Git history and application dependencies; the release procedure generates CVE reports and image-layer SBOMs. These are evidence tools, not proof of service authorization. | Tool/version owner, account/data-upload boundary where applicable, vulnerability-database freshness, retained raw output, and outage fallback. |
| DuckDNS and external ACME certificate authorities | Compose/Caddy defaults reference a DuckDNS hostname and automatic HTTPS; the Caddyfile does not pin one certificate authority. Configuration is not evidence of account approval. | DNS and ACME account owner, accepted terms for the selected issuer, credential/key custody, renewal monitoring, domain recovery, and incident contact. |
| ClamAV signature distribution | The mandatory scanner needs current malware signatures in addition to its pinned engine image. | Signature source/terms, update monitoring, rollback/outage policy, storage ownership, and fail-closed incident procedure. |

## Release Gates

1. Keep the dependency compliance workflow required on protected branches; it
   must generate the inventory and fail closed on unresolved, forbidden, or
   unapproved licenses.
2. Preserve the exact-version Psycopg technical conditions above. A changed
   package/version has no exception and fails the gate.
3. Generate the final dependency bundle in Linux CI from the same
   production-only dependency artifacts used by the release images. Require
   Alpine and musl provenance; record OS, architecture, complete Python, Node,
   and pnpm versions, every wheel filename/hash, exact base/runtime image
   references/runtime image ID, the evidence-generator SHA-256, and all
   dependency input hashes.
   The Windows 188-component bundle is reference-only.
4. Retain the SPDX, CycloneDX, notices, license report, checksum bundle,
   dependency provenance, container scan plan, unfiltered application-audit
   reports, and digest-bound image evidence with each release record. For every
   target in `container-images.json`, retain image metadata containing the ID,
   OS, architecture, actual platform, and target platform, plus unfiltered
   CVEs, the Critical/High gate report, and a CycloneDX image-layer SBOM.
   Include default, operator, E2E, and development-profile services.
5. Keep the Playwright image E2E-only and do not publish or deploy it as an
   application runtime. Record the current frozen-snapshot-versus-ESM decision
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
container image IDs; unfiltered and Critical/High scan reports; per-image
CycloneDX SBOMs; Playwright npm/npx and three-browser probes; application
SBOM/notices checksums; unresolved-license/CVE decisions;
and the approver/date. For every enabled processor also record the
service-account owner, terms version/date, data categories, region, retention
commitment, billing owner, and incident contact.

The vulnerability audits and license gate answer different questions. Neither
one proves service authorization. Release approval must explicitly state that
distinction. If the SBOM/notices bundle or a required service approval is
missing, leave the related provider/external executor disabled and stop the
release rather than treating code support as permission to operate.

## Evidence

The required executable procedure is the pinned
`.github/workflows/compliance.yml` job at the frozen revision. Its Ubuntu Python
and Node installations are used only for vulnerability audits. The license and
SBOM producer is invoked inside the built backend Alpine runtime with the
following release-only inputs and gate:

```bash
python scripts/generate_compliance_artifacts.py \
  --frontend /inventory/frontend \
  --node-license-inventory /inventory/frontend/pnpm-licenses.json \
  --node-runtime-provenance /inventory/frontend/node-runtime-provenance.json \
  --python-wheelhouse /inventory/python-wheelhouse \
  --require-alpine-runtime \
  --release-tag "$GITHUB_SHA" \
  --revision "$GITHUB_SHA" \
  --output /output
```

The workflow mounts those paths identically into the candidate frontend build
image and backend runtime, records the frontend build tag and inspected local
image ID, sets `COMPLIANCE_RUNTIME_IMAGE` and `COMPLIANCE_RUNTIME_IMAGE_ID` from
the built backend candidate, and uploads the output even when the policy gate
fails. Release approval must verify all `SHA256SUMS` entries and confirm:

- `license-report.json` has `status: pass`, no findings, the frozen revision,
  and `resolution_mode: canonical-alpine-release`;
- `dependency-provenance.json` identifies Alpine plus musl for both ecosystems,
  the exact Node base/build and Python base/runtime references, valid local
  image IDs, and a non-empty hashed wheel inventory;
- `container-images.json` remains a `scan_status: required` plan containing all
  five built roles (backend runtime, backend E2E fixtures, frontend runtime,
  frontend E2E and Playwright E2E) and every digest-pinned base/service image;
  the complete inventory currently has 17 required targets; and
- the complete per-image evidence procedure in `SUPPLY_CHAIN_REVIEW.md` was run
  separately. A passing application-license report does not satisfy image-layer
  scanning or third-party service approval.
