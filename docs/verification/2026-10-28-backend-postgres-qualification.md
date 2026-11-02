# Bounded backend/PostgreSQL qualification — 2026-10-28

## Follow-up on the proposed dependency pins — 2026-10-29

An isolated follow-up tested commit `be1275c9e229d8c438a7f3d54479648394cecba4`
with Python 3.15 and the patched pins. The strict constrained `pip_audit` returned
exit 0 and reported no known vulnerabilities; this applies to the audited pinned
requirements and is not a complete security or license assessment. Onboarding
taxonomy parity also passed. The complete backend suite did **not** finish: it
reached approximately 60% with failure markers before the bounded deadline. No
completed JUnit result or failure traceback was exported, so those failures remain
unclassified and the full backend gate remains open. The runner reported removal
of its owned container and new image, no new volumes, and no missing baseline
Docker resources. The Docker engine was unavailable for a later independent
readback on 2026-11-01. The positive PostgreSQL restore and target PostgreSQL 18
qualifications still require separate runs. No production data or provider was
used, and this result does not authorize promotion.

Status: **not a passing complete backend gate; not production accepted**.
This AI-assisted increment records measured results and prepares a security pin
patch. Neither `main` nor `inspection` was promoted or deployed.

## Exact source and environment

The tested tracked tree was `b5a305db693a0d50ceeeb65c98f3527b917c1ed6`,
exported with `git archive` before subsequent working-copy edits. Its application
code matches `699debb997ec0a9f589ccf4cf8c7ebcc7a56f739`, qualified by the
[earlier targeted API/ORM run](2026-10-28-readiness-docker-qualification.md).
The dependency patch described below was **not** installed in these containers.

Robert authorized one additional phase, with two temporary containers, combined
limits of 2 CPU and 2 GiB RAM, a 30-minute maximum, synthetic data only, no
published ports or production/paid-provider connections, and cleanup on failure.
The actual window was 19 minutes 15 seconds, including an initial archive-command
argument correction before any Docker resources were created.

Immutable Linux/amd64 inputs:

- `python:3.15-alpine@sha256:2699b90f4d562a22e2dd076c82f964032f64814204bff36d271a54ba4cc2c7e2`
  (Python 3.15.0), 1 CPU / 1536 MiB, no additional swap.
- `postgres:16-alpine@sha256:57c72fd2a128e416c7fcc499958864df5301e940bca0a56f58fddf30ffc07777`
  (PostgreSQL 16.14), 1 CPU / 512 MiB, no additional swap.

Both had PID limits, dropped capabilities and no-new-privileges. Public package
access was disconnected before application tests. Only the dedicated internal
Docker network connected the two containers. Tests ran as UID/GID 1000; the
database ran as the image's postgres user. Source/harness input was read-only,
with a disposable writable source copy inside the test container. No host
credentials, Docker socket, persistent database volumes or real records were
mounted. PostgreSQL data used bounded tmpfs. Runtime and test requirements plus
`constraints-py315.txt` were installed; `pip check` and PostgreSQL 16 client-tool
version checks passed. Some pinned packages required container-local compilation.
This is not a bit-reproducible image or full OS/package-license qualification.

## Results

| Gate | Observed result |
| --- | --- |
| Onboarding taxonomy parity | Passed. |
| Full supported PostgreSQL migration-path test file | **3 passed**, 549.22 seconds; JUnit has zero failures, errors or skips. The test exercises supported revision downgrade/upgrade paths and migration fencing, not just empty-schema creation. |
| PostgreSQL runtime/concurrency boundaries | **71 passed**, 40.68 seconds, 495 warnings; zero JUnit failures/errors/skips. This includes the CI-selected AI, billing/action, consent, provenance, core state, notifications, assumptions, SMTP and owner-audit boundaries. |
| PostgreSQL retention apply/legal hold | **1 passed**, 12.87 seconds, 1 warning; zero JUnit failures/errors/skips. |
| Guarded logical backup/restore | **Not qualified.** The script refused `sslmode=disable` for the Docker service hostname, correctly requiring a literal loopback endpoint. No restore target was created; a subsequent catalog query returned zero remaining target databases. No TLS/cluster-isolation safeguard was weakened. |
| Strict constrained dependency audit | **Failed:** five advisory identifiers across two installed packages, detailed below. Advisory identifiers are not necessarily distinct underlying flaws. |
| Entire backend test directory | **Incomplete and not passing.** The run was deliberately interrupted after failures were observed, for diagnosis and cleanup. Its partial JUnit contains 742 entries and 34 failure entries, not proof of complete-suite coverage. Interruption also exposed a pytest teardown `KeyError`; that is not evidence that remaining tests passed. |

These PostgreSQL results qualify the existing **PostgreSQL 16 CI baseline only**.
They do not replace PostgreSQL 18 production migration/restore qualification.

### Harness limitations and residual failures

The first standalone source bootstrap lacked `SANDBOX_WEBHOOK_SECRET` while test
helpers were enabled; startup failed closed with
`SandboxSigningConfigurationError`. A supplemental invocation supplied the same
synthetic test-only signing value used by `tests/conftest.py`, then successfully
bootstrapped the source and ran the 71 boundary tests and retention test.
The initial failure remains in the private evidence; it was not relabeled as a
successful invocation.

That supplemental invocation shared the resource-limited application container
with the broad SQLite suite. It used a separate process environment and the
explicit disposable PostgreSQL database. Combined container limits were unchanged.

The partial broad-suite failure entries comprise:

- 29 action-policy/worker entries whose expectations conflict with this
  harness's global `OPERATOR_SAFETY_STOP` override;
- 3 backup/runbook entries affected by inherited disposable-drill overrides
  that the broad-suite harness did not clear;
- 1 mentor-proposal idempotency test returning HTTP 500 instead of 201;
- 1 API-usage audit reporting `/api/v1/consent/status` as an unresolved caller,
  although a source-level request exists in `pages/consentSettingsState.js`.

The last two require isolated reproduction/triage. Their cause is not established
by this run; do not invent an application fix or dismiss them as timing noise.
The first two groups likewise require a clean, network-isolated test environment
and passing reruns, not removal of production safety controls. A future full-suite
harness must not leak administrative drill flags or impose an operator-stop
override on tests that intentionally exercise their mocked policy transitions.

This phase therefore does **not** satisfy the approved complete-equivalent-local
CI condition for promotion. A corrected future topology must exercise the actual
positive restore drill without changing its loopback/TLS or same-cluster guards.

## Security patch prepared after the source snapshot

The real `pip_audit --strict --no-deps -r constraints-py315.txt` reported:

- Brotli 1.2.0: `PYSEC-2026-4322`, `GHSA-9v8h-qqgm-4m35`; patched version 1.2.1.
- pypdf 6.21.1: `CVE-2026-115572`, `CVE-2026-115585`, `CVE-2026-115580`;
  patched version 6.21.2.

The [reviewed Brotli advisory](https://github.com/advisories/GHSA-9v8h-qqgm-4m35)
marks the affected decoder issue critical. The official stable
[Brotli 1.2.1 release](https://github.com/google/brotli/releases/tag/v1.2.1),
[pypdf 6.21.2 release](https://github.com/py-pdf/pypdf/releases/tag/6.21.2), and
[BrotliCFFI 1.2.1.0 release](https://pypi.org/project/brotlicffi/1.2.1.0/)
were read; versioned PyPI metadata showed non-yanked release files.

The proposed source patch updates pypdf's direct requirement and both Python
constraints to 6.21.2, Brotli to 1.2.1 for CPython, and BrotliCFFI to 1.2.1.0
for the alternative-interpreter marker. Dependency-lock assertions were updated,
including coverage of both Brotli interpreter branches. No unrelated pins or
license exceptions were changed. Upstream versioned license texts were read;
Changepreneurship remains AGPL-3.0-only. Complete license/SBOM verification and
notices remain required; this is not legal certification.

Actual checks of the proposed patch: direct runtime/test requirement consistency
against both constraints, exact security-pin/marker consistency, Python syntax
of the amended test, and `git diff --check`. The nine dependency-free readiness
parser tests also passed natively. **No installed-package assertion, clean audit,
PDF/Brotli regression suite, PyPy run or full backend rerun has qualified the new
dependency versions.** Keep the review PR draft.

## Evidence and cleanup

Raw JUnit, logs, package/release manifests, baseline IDs and harness files are
private evidence outside source control. They must be preserved with the existing
two-share portable encryption and independently authenticated provider readbacks;
source documentation is not a substitute for raw proof.

The final ownership-checked cleanup and independent readback found:

- both temporary containers absent;
- both newly pulled image IDs/references absent;
- the dedicated internal network absent;
- no new volumes; no Docker build/BuildKit cache was created;
- every baseline container ID, image ID, volume and network retained.

No global prune, unrelated stop, Docker shutdown, virtual-disk operation or
production mutation was performed. These observations prove scoped resource
retirement, not secure erasure or whole-device absence. Windows free-space changes
include concurrent activity and Docker allocation; no exclusive reclaimed-space
claim is made. Previously policy-blocked host source/restore folders remain a
separate unresolved scope.

## Remaining release gates

Retest the new exact source/dependency head in a corrected bounded environment;
complete the entire backend suite, positive restore drill, PostgreSQL 18 target
qualification, frontend/E2E/build parity, full security/history/container scans,
license/SBOM and operator/provider/payment/document-hub acceptance. Preserve the
full [product assignment](../PRODUCT_RELEASE_PLAN.md); targeted passing tests do
not replace those requirements. No promotion to `main` is authorized by this run.
