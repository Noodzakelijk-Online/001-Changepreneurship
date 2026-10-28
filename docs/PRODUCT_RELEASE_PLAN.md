# Product, website and business-plan alignment

Updated 2026-10-23: recovered instructions remain active. Status: in progress,
not production accepted. Recovery updates project context, not the native Codex
conversation index.

## Main promotion gate — 2026-10-20

The [2026-10-28 bounded PostgreSQL/backend follow-up](verification/2026-10-28-backend-postgres-qualification.md)
passed the three migration-path tests, 71 runtime boundaries and one retention
test, but **did not pass the complete backend gate**: the strict dependency audit
failed, the positive restore drill was refused by its topology guard, and the
broad suite was incomplete with failures. All temporary Docker resources were
removed. A security-pin patch is prepared but still needs installed-runtime
qualification; neither its versions nor this mixed-result run authorize promotion.

The [2026-10-27 venture-guidance integrity draft](verification/2026-10-27-readiness-input-integrity.md)
adds fail-closed dimension validation and API/ORM regressions. The subsequent
[bounded Docker qualification](verification/2026-10-28-readiness-docker-qualification.md)
passed 146 targeted tests plus 31 subtests, and verified removal of its Docker
resources. Full release qualification is still pending. This does not promote `inspection` or change any
production record, provider setting, or access permission.

The repository remains private by decision. Routine work is consolidated on
`inspection`; `main` stays separate. Normally only Nicolai (`@nikolaops`) may
authorize and perform promotion to `main`, using a pull request that records and reviews
the exact inspection head SHA and relevant test/CI evidence. If inspection
advances, review and authorization must be repeated for the new SHA.

This is a manual governance gate, not an enforced GitHub restriction. A live
check on 2026-10-20 confirmed `@nikolaops` has `maintain` permission, while
both branches report `protected: false`; GitHub's branch-protection/ruleset
API is unavailable for the private repository on its current plan. The manual
gate is documented in [`CONTRIBUTING.md`](../CONTRIBUTING.md). No plan,
visibility, or collaborator-permission changes were made. Keep issue #14 open:
the approved policy reduces ambiguity but does not technically prevent a
writer from bypassing it.

On 2026-10-20 Robert relayed Nicolai's **one-time conditional approval** to
squash-merge the current inspection candidate after it passes all tests.
Robert subsequently accepted complete equivalent local verification instead
of the billing-blocked hosted checks. This delegates that specific merge only;
it does not permit missing local verification, change the repository's privacy
or authorize deployment. The exact tested SHA, complete local gate evidence
and approval must be recorded in the promotion PR. Main remains unchanged
until the condition is met; subsequent promotions retain the normal Nicolai-only
gate. See the exception recorded in `CONTRIBUTING.md`.

## Readiness refresh: actual frontend environment and tool drift — 2026-10-23

This is a fresh read-only gate refresh for candidate
`a2985230e4a159ebe31ab4de7ae96d051b417297`, not another passing test run.
The [exact-head hosted CI run](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/40007300831)
is terminal failure: all six jobs have zero executed steps. The backend check
annotation explicitly reports failed account payments or a spending-limit
restriction preventing startup. No live job exists to wait on. No rerun,
account/billing/permission change or remote test execution was initiated.

Fresh registry metadata and the official
[pnpm 12.15.0 release](https://github.com/pnpm/pnpm/releases/tag/v12.15.0)
agree that 12.15.0 is stable (`prerelease: false`, published 2026-10-21).
The project package-manager pin and env lockfile remain 12.14.0; the app's
bundled fallback is 11.25.0 and disables pinned-manager enforcement. That
fallback was inspected, not executed or accepted as current. Therefore no
claim that all coding tools are on the latest stable release is valid.
Updating the tool, manifest, Dockerfile bootstrap and matching env lockfile
together, then verifying the real frozen installation, remains required. The
frontend Dockerfile also installs pnpm 12.14.0; changing only package.json would
leave the release builder inconsistent. No new release-age exception
or pin/lockfile edit was silently made on metadata alone.

The official Windows x64 portable 12.15.0 asset is 23538358 bytes with release
SHA-256 `84cf69db1be19e95bb4e5bef329291a046f2821b390d87e00f5690809d8a2ed7`.
This checksum is verified release metadata, not proof of a downloaded/tested
executable; none was fetched in this refresh.

The lockfile's two documents are intentional: the first records the package
manager/config environment, the last the application's dependency graph.
[pnpm's source documentation](https://github.com/pnpm/pnpm/blob/main/pnpm/docs/lockfile.md)
confirms that layout. Do not remove the first document or call the file corrupt
because a single-document reader sees no application dependencies. This format
check is not frozen-install or application-graph acceptance.

Fresh filesystem checks still find no usable direct package entry points for
React, React DOM, Vite, ESLint or Zod in the current frontend `node_modules`.
Existing partial metadata/files are not an installed dependency graph. Robert
subsequently approved the bounded frontend phase: portable pnpm 12.15.0,
consistent manager/lockfile update, installation, audit, tests, lint and build
in a temporary test directory. The full phase requires at least 4 GiB free
disk and 2 GiB free RAM, one workload, at most 1 GiB RAM/one CPU/30 minutes,
with no system installation/global PATH change, production data, app server,
browser, deployment or main merge. The fresh preflight found 931332096 free
disk bytes (below 4294967296 required) and 2253074432 free RAM bytes (above
2147483648 required). Missing approval is no longer the blocker; disk is.
No frontend install/build or dependency download started, and the limits were
not lowered. Retained data and backup/source artifacts are unchanged.

The full 17-message/44-component/13-foundation product/site/plan/workbook/hub
assignment and all production/promotion gates remain open. The 486 native and
59 Node selected results below remain dated scoped evidence, not substitutes
for the missing full environment and acceptance. Maintenance stays PAUSED.

## Business-plan readiness and governance alignment — 2026-10-23

The [scoped alignment checkpoint](verification/2026-10-23-business-plan-readiness.md)
updates ten paragraphs in the existing Google business plan, with a revision
guard and native readback. Public English/Dutch entry is the owner-selected
requirement, not an English-only launch option. Earlier frontend/browser
evidence is dated rather than presented as current-candidate acceptance;
the source inventory and historical migration count remain dated records.
The quality table now uses the documented manual promotion gate rather than
claiming enforced branch protection. Product-source provenance distinguishes
the application revision, feature head, inspection and main, without refreshing
market/financial/legal evidence or implying release/deployment approval.
The exact text projection matches the twelve intended text replacements:
1081 native paragraphs, twelve table structures, paragraph styles, existing
hyperlinks and native controls are preserved. No workbook or permission edit,
rendered page-fit acceptance, new runtime test or main/inspection update.

## Previous development checkpoint: action review presentation — 2026-10-23

The [review-presentation checkpoint](verification/2026-10-23-action-review-presentation.md)
reproduces misleading expiry/hold presentation and missing serialized deadlines.
An explicit nullable UTC deadline now reaches the interface. Shared review
eligibility, fresh-submit checks, team-context checks and a cleaned-up deadline
clock keep advisory UI consistent with existing server guards. Dashboard/journey
route to full review; queued work is not presented as ready to execute again.
Typed holds are warnings with an exact, deduplicated action view rather than
false up-to-date success. Final selected verification passes 486 native cases
and 59 Node helper/controller/source cases, without failures/errors/skips/OOM.
All prior 481 native identities remain covered plus five new controls. Existing
datetime warnings remain. No JSX parsing/lint/build or rendered/browser proof;
all recovered product, full build and production gates remain open.

## Previous development checkpoint: state sync and unresolved execution — 2026-10-23

The [execution-hold checkpoint](verification/2026-10-23-sync-execution-holds.md)
reproduces replacement of started/queued work and loss of manual confirmation
after changed inputs. State sync now distinguishes requested/started work from
an unrequested approval, preserving the former for explicit resolution and
retaining stale-and-replace for the latter. Exact ambiguous-delivery retry
identity is not broadened to other payloads. Approval-time provenance conflicts
fail closed. Final serial groups pass 61/144/42/41/48/55/90: 481 distinct selected
cases, zero failures/errors/skips/OOM/cgroup events. The original full-file cap/
REDs remain non-pass; the complementary partition preserves every earlier case.
Datetime warnings, synthetic state inputs and seeded worker statuses remain
explicit limitations, not full state recomputation or PostgreSQL race evidence.
Frontend review found expiry/hold presentation gaps; no rendered/UI acceptance
is claimed. All 17 recovered messages, 44 components, 13 foundations and full
site/plan/workbook/hub and production gates remain in force. No main/inspection,
deployment, retained-data or paused-automation change.

## Previous development checkpoint: canonical proposal renewal — 2026-10-23

The [renewal checkpoint](verification/2026-10-23-action-proposal-renewal.md)
reproduces expired-proposal retry traps, missing writer deadlines, journey reuse,
and non-atomic sync retirement. Personal obsolete pending work can be proposed
again with the same 72-hour window; approved/in-flight/ambiguous-delivery retry
stops remain. Workspace review is held rather than replaced by personal work,
including legacy REVIEWED records and older holds hidden by personal duplicates;
responses identify the hold. Direct owner approval cannot bypass it. Sync
retirement/replacement are atomic, without confusing elapsed review with changed
input. Both sync scans resolve venture scope before reuse or mutation, preserving
other ventures' action records. Read-only review found reproduced governance and
cross-venture regressions, not only source claims.
Final serial groups pass 168/42/41/48/55/90 cases: 444 distinct case-sensitive
JUnit identities, zero failures/errors/skips/OOM/cap events. Existing datetime
warnings remain. A 189-case combined run hit its unchanged 90-second guard and
is not a pass. Its file coverage is split, not dropped; intermediate results
are not added to the final count.
Robert approved the exact GitHub CLI 2.103.1 portable patch: official asset and
checksums agree, executable/version/authenticated readback succeed, no global
PATH or system install. This supersedes the earlier pending-patch note only.
Rendered UI/refreshed-proposal messaging, full recovered product/site/plan/
workbook/hub scope, PostgreSQL concurrency, canonical builds/audits/restore/
provider/operator and promotion gates remain open. No service deployment,
historical backfill/deletion, main/inspection or paused-automation change.

## Previous development checkpoint: pending action review deadlines — 2026-10-23

The [review-deadline checkpoint](verification/2026-10-23-action-review-deadlines.md)
reproduces 12 owner/workspace/projection failures and then two controlled-clock
failures during payload validation. Existing 72-hour pending proposal deadlines
and independent stale-input flags are now checked at approval rather than
relying on the unregistered sweep. Rejected approvals preserve source history;
workspace rejection remains possible. Missing obsolete proposal tasks become
BLOCKED without rewriting existing tasks. Legacy-null deadlines remain
compatible, and already-approved execution is not expired by the old proposal
deadline. Final 174/41/48/55/90 selections pass: 408 distinct case-sensitive
JUnit identities, zero failures/errors/skips/OOM/cap events; datetime warnings
remain. Live official metadata reveals GitHub CLI 2.103.1; permission for that
exact portable patch is pending, not an all-tools-current claim. Pending-list/
refreshed-proposal UX, PostgreSQL concurrency, canonical builds and all complete recovered
product/site/plan/workbook/hub and release gates remain open. No new scheduler,
production data mutation, main/inspection promotion or automation activation.

## Previous development checkpoint: action task retry recovery — 2026-10-23

The [projection-retry checkpoint](verification/2026-10-23-action-projection-retries.md)
reproduces duplicate tasks, lifecycle reset on late projection, and a real
failed-flush HTTP 500 after the action was saved. The post-commit hook now
locks/refetches owner/action, preserves existing task state, and can recover a
missing projection once on retry. It rejects pending caller ORM work and
rolls back its own failed projection transaction. Lifecycle lookup keeps
operating-plan roadmap rows separate while retaining the supported unique
legacy standalone manual task. No historical rows are merged or deleted.
The introduced strict-type compatibility regression is retained and repaired;
final main/delivery/auth/worker/MVP selections pass 144/48/37/55/90: 374 distinct
case-sensitive JUnit identities, zero failures/errors/skips/OOM/cap events.
Existing datetime warnings remain. PostgreSQL race approval was requested separately; no native
race or concurrency acceptance is claimed. Recovery remains retry-driven,
not a durable background outbox. Full recovered scope, historical review UX,
retained-data/indexing, canonical builds/audits/restore/browser/provider/operator
and promotion gates remain open. C: dropped below 650 MiB; no expanded build,
unsafe cleanup, production service, main/inspection or automation change occurs.

## Previous development checkpoint: retained action projection scope — 2026-10-23

The [historical-projection checkpoint](verification/2026-10-23-historical-projection-scope.md)
reproduces 18 forward state/provider/outcome failures when retained records
disagree with an action's bound venture. A 13-model owner/action preflight
now blocks those paths without rewriting historical rows. Rejection and
durable sent/ambiguous receipt reconciliation remain possible. Operating-plan
document/task lookups are venture-scoped; same-venture document sources are
preserved and deduplicated. Final selections pass 112/37/55/90 cases (294
distinct selected cases), zero failures/errors/skips/OOM/cap events. Existing
datetime warnings remain in each group. Intermediate invalid fixtures
and overstrict test expectations are retained separately from actual defects.
This is not historical reconciliation, review UX, PostgreSQL concurrency/scale,
canonical-build or full production acceptance. Indexed lookup plans and all
recovered product/site/plan/workbook/hub and release gates remain open.
No retained-data rewrite, schema, main/inspection, deployment or automation
change occurs.

## Previous development checkpoint: plain SQLite memory startup — 2026-10-23

The [memory-startup repair](verification/2026-10-23-sqlite-memory-startup.md)
removes incompatible queue options from the framework's plain-memory
StaticPool configuration and disables destructive 300-second recycling.
Actual fresh-app RED is retained. Final pool/configuration and real app-import
groups pass 26 and 5 cases respectively; related action/MAO/operator modules
pass 63 cases (94 distinct selected cases here), no failures/errors/skips/OOM
or cap events. Existing 1685 datetime warnings remain in the regression group.
File/PostgreSQL options and production's PostgreSQL requirement are unchanged.
This is native-2.1.6 cached-image evidence, not a canonical build, real PG
connection, advanced SQLite URI/concurrent-transaction or full acceptance.
No existing data is rewritten. All recovered scope, remaining release gates,
main/inspection boundaries and paused automation remain unchanged.

## Previous development checkpoint: forward action venture binding — 2026-10-23

The [action-binding checkpoint](verification/2026-10-23-action-venture-binding.md)
preserves the actual state/phase/proposal venture before hash/dedup, captures
owner/workspace/system approval binding and replaces latest-record selection
in manual/dispatch/outcome projections. Strict references, canonical-to-legacy
fit joins, old ambiguous-send dedup and pre-contact retry guards are covered.
Actual initial RED: 13 failures. Final serial groups: 72/37/90/55 passes,
254 distinct selected cases, no failures/errors/skips/OOM/cap events. Full
warning counts, intermediate failures and fixture corrections remain retained.
No historical row is rewritten: unresolved legacy work needs review rather
than automatic reassignment. This is not a full production, PostgreSQL,
canonical-image or phase/provider acceptance result. Historical attribution
audit/reconciliation and founder-facing review UX remain, alongside all full
recovered scope and release gates. Main/inspection/automation are unchanged.

## Previous development checkpoint: MAO venture-ID domains repaired — 2026-10-23

The [owner-scoped identity checkpoint](verification/2026-10-23-mao-venture-identity.md)
reproduces legacy-ID false negatives and raw-ID-collision false positives, then
resolves the report through current owned legacy-to-canonical links. Canonical
ownership and explicit dual-reference agreement remain required; inactive
history stays eligible. Actual final RED: 11 failures/18 passes. Final GREEN:
32 passes including three additional hardening cases, 10.173s, no OOM/cap
events, 959 datetime warnings. No schema or stored data is rewritten. Earlier
fixture failures remain recorded. This repairs the report, not the missing
action-writer binding or latest-record execution/outcome path; immutable
approval-time attribution and issue #118 remain open. Main/inspection and
paused automation are unchanged, as are all full-scope release gates.

## Previous development checkpoint: MAO target rounding repaired — 2026-10-23

The [MAO arithmetic checkpoint](verification/2026-10-23-mao-threshold-rounding.md)
reproduces false target success for rates just below the existing 40% target.
Exact rational comparison and downward four-place display formatting repair
the report without changing target, activation, consent, evidence or privacy
policy. Actual five-case RED is 3 failures/2 passes, then all five pass.
Existing SQLite consent/evidence/suppression and authenticated allowlist
regressions also pass: 9 cases, exit 0/no OOM/cap events, with 117 existing
datetime deprecation warnings. Tests use real native 2.1.6 but are not a new
canonical image build. Direct in-memory SQLite startup and venture-ID/latest-
venture attribution defects remain separate follow-ups; issue #118 stays open.
The prior full PR description is preserved byte-for-byte after LF normalization
and trimming in a versioned archive; current handoff can be concise without
losing historical failures. All full-scope production/promotion gates remain.

## Previous development checkpoint: Node shipping sources aligned — 2026-10-23

The [Node security-patch checkpoint](verification/2026-10-23-node-shipping-patch.md)
updates frontend Alpine, Playwright's separate glibc toolchain and all three
CI/MVP/compliance workflow consumers to 26.12.1, using independently hashed
official registry indexes/configurations without pulling layers. ABI, fixed
digest and copied-license/runtime guards remain intact. Final source-policy
RED is 4 failures/17 passes; after the five configuration files change, all
21 cases pass, exit 0/no OOM and zero cap events. These cover the complete
compliance-artifact/Playwright-toolchain modules and two deployment guards,
not an image build or browser run. Generic older-version fixtures remain
intentional examples. Both Node inventory identities change, so rebuilt-image
audit/SBOM/notices cannot reuse older receipts. Disk/expanded-build limits,
full recovered scope and all promotion/deployment/automation gates remain.

## Previous development checkpoint: SQLAlchemy source pins updated — 2026-10-23

The [coordinated pin update](verification/2026-10-23-sqlalchemy-pin-update.md)
sets requirements, both constraint files and the installed-runtime regression
to released stable 2.1.6. Its official wheel hash, Python/dependency metadata
and actual MIT license are rechecked without a policy exception. The complete
24-case dependency-metadata module first fails precisely on the old lock,
then passes on real native 2.1.6 (exit 0/no OOM, no errors/skips). An initial
historical-plugin internal error is separately retained. This is not a fresh
install or canonical shipping build; old-source runtime/migration evidence is
not relabeled as final-manifest acceptance. New wheelhouse/runtime, strict
audit, matching SBOM/notices and full regression/restore gates remain required.
An expanded backend build was requested separately; current C: free space is
only about 2 GiB and no build starts. Compliance's older Node arguments remain
another open currency item. Full recovered scope, paused automation and all
promotion/deployment boundaries remain unchanged.

## Previous development checkpoint: full migration profile and safe diagnostics — 2026-10-23

The [failure-observability checkpoint](verification/2026-10-23-sqlalchemy-failure-observability.md)
retains earlier RED results and completes the full unchanged three-case
migration module on native 2.1.6 in 444.965s, exit 0/no OOM, zero cap events and
graceful PostgreSQL shutdown. This uses an explicit disposable profile:
finished-preparer exec handoff and 32/64 MB WAL reserve/checkpoint targets,
still one PG/512 MiB/no swap/30-minute ceiling. The default-WAL baseline and
exec-only comparison remain OOM failures; the successful peak leaves only
about 4.9 MiB margin. Existing diagnostic fsync/full-page-write disabling means
this is not durability/restore or complete equivalent CI acceptance.

The four original HTTP-b modes pass on a separate replay; the earlier warmup
failure is not explained or declared repaired. Safe hidden-context observation
and optional allocation-error containment have actual RED controls. Final
offline contracts pass 15 observer / 8 migration-profile / 7 handoff / 14 native;
a real deliberate pytest failure remains failed with exit 1/no OOM. Live
application trials used the pre-allocation-repair observer; final bytes are
separately identified. Production source and 2.1.5 pins remain unchanged.
Explicit portable invocation verifies PowerShell 7.6.8/Git 2.56.0.windows.3/
GitHub CLI 2.103.0 without global changes. Full recovered scope and remaining
release gates remain active; no main/inspection promotion, deployment,
permission change or maintenance-automation activation follows.

## Previous development checkpoint: isolated SQLAlchemy HTTP candidate — 2026-10-23

The [HTTP/observer checkpoint](verification/2026-10-23-sqlalchemy-http-candidate.md)
records eight unchanged actual HTTP scenarios passing and one failing on
correct-native 2.1.6, including a second-process approval-replay denial.
The initial five-case run has exit 0/no OOM and graceful PG shutdown. It had already
completed before a stop command responding to severe host memory pressure.
The next launch initially refused its unchanged RAM floor, then ran after RAM
recovered: three passes and one real warmup-constructor failure, exit 1/no OOM
and graceful shutdown. The nine-case HTTP gate remains RED, not a proven
dependency regression or robust-timing result. A reusable optional observer
repairs an actual erasure-node assertion failure and a reproduced parameter
delimiter privacy defect; seven contracts pass. The 14 native-attestation
contracts also pass. Three separate whole-owner erasure probes pass with exit 0,
confirmed original-owner exit/cleanup and honest pending-deletion status; this
does not prove eventual purge or remote erasure. HTTP-a used the earlier
observer repair, HTTP-b and erasure the final privacy fix. No application
source or pin changed. Robert approved the separately bounded full migration
gate (30 minutes, one PG service, 512 MiB, synthetic only); restore remains
separate. That complete-module attempt ended in one cgroup OOM kill at 512 MiB,
exit 1/OOM true, without a completed migration JUnit. Two observed CI-source
passes are not migration acceptance. PG stopped gracefully; no larger-cap retry
or source/budget relaxation followed. Full recovered product/release scope,
paused automation and all
promotion/deployment boundaries remain. SQLAlchemy remains pinned to 2.1.5.

## Previous development checkpoint: equivalent SQLAlchemy trial bytecode — 2026-10-23

The [bytecode/layout investigation](verification/2026-10-23-sqlalchemy-bytecode-layout.md)
finds import cost from the uncached temporary package layout; copying sources
alone does not establish a speedup. Both isolated versions now receive the
same verified source/native layout and checked-hash bytecode preparation,
without relaxing noexec, native identity, resource or deadline controls. The
full unchanged 54-case selection passes on both versions, with five completed
reports each, exit 0/no OOM and clean PostgreSQL shutdown. Earlier RED observations remain
historical and are not retroactively passed. A new negative regression proves
the previous single-native-module attestation missed foreign origins; all
eight modules are now checked, with 14 offline contract passes and real final
Windows/wrong-ABI controls. The earlier 312 correct-native candidate policy
passes remain separate scoped evidence. The exercised
trial helper is preserved byte-identically in diagnostics, not production
startup. Pins remain 2.1.5. Full HTTP, migration/restore, frozen-manifest,
Windows, frontend/provider/operator and recovered product gates remain open;
no promotion, deployment or maintenance-heartbeat activation follows.

## Previous development checkpoint: SQLAlchemy native candidate fidelity — 2026-10-23

The [native-fidelity correction](verification/2026-10-23-sqlalchemy-native-fidelity.md)
withdraws the earlier Linux candidate experiment as native Alpine acceptance:
it used a manylinux/glibc wheel on musl without checking loaded extensions.
The matching, official-hash-verified musllinux 2.1.6 wheel and a native 2.1.5
reference both import real matching extensions through equivalent venvs.
Noexec and all original fixture limits remain intact. A reusable diagnostic
now checks actual package/metadata/native identity; nine offline contract
tests pass. Actual wrong-ABI replay is rejected; correct Linux/Windows native
controls pass. The corrected native candidate passes all312 selected actual PG
policy cases. Both full runtime attempts fail: controller reports are12/13
for the reference and9/13 for the candidate, followed by actual120s outer-module
timeouts. No completed outer/auth/uncertainty pass is inferred. Earlier candidate counts
are historical, not upgrade acceptance or proof of a 2.1.6 regression. Pins
remain 2.1.5, all recovered product/release gates remain, and neither main nor
inspection is promoted. See the checkpoint for exact scope and limitations.

## Previous development checkpoint: Windows registry ownership and SQLAlchemy candidate — 2026-10-23

The [Windows/candidate checkpoint](verification/2026-10-23-windows-registry-sqlalchemy-candidate.md)
adds real exact-Job membership, native assignment refusal, sticky close
uncertainty and supervisor-hardkill tests for the genuine registry channel
with a synthetic noncooperative worker. Four positive controls pass; two
intentional unassigned-Job counterexamples fail at their intended assertions.
Existing Windows native20/preparation12 selections pass finally, but the
initial native run has two no-POST deadline failures, retained as evidence.
No robust Windows timing or full DB/HTTP acceptance is inferred. The approved
isolated SQLAlchemy 2.1.6 experiment passes 312 actual PG policy cases and a
Windows ABI/Core smoke.20 native cases complete, then a20-case outer-registry
module exceeds its unchanged120s limit; its full native gate remains RED.
See the checkpoint for missing assertions and equivalent-venv comparison needs.
Production code and pins remain unchanged at 2.1.5; this is not a completed
dependency upgrade or full release. All original limits and recovered duties
remain. No main/inspection promotion or public activation.

## Previous development checkpoint: Core-only SDK execution registry — 2026-10-23

The [SDK registry checkpoint](verification/2026-10-23-core-sdk-registry.md)
removes duplicate Flask/ORM initialization from the SDK registry, preserving
shared durable policy, original command sequencing, canonical owner locks,
claim/consent/financial fences and commit-before-ACK. No HTTP models, native
observers, schema, deadlines or resource floors are removed or raised.150
unit/startup cases and312 actual PG policy cases pass on matching production
bytes. Initial import/status RED regressions and a missed session-expiry lock
precondition remain recorded; the latter passes unchanged on repetition,
which does not prove timing reliability.54 native process/auth/uncertainty
checks and all9 selected registered HTTP scenarios pass, including approved
success/new-process replay, Redis lease loss and both ACK-loss modes. See the
checkpoint for3/3 erasure passes and uninstrumented startup ready8.061s under10s,
cleanup confirmed. The528 scoped passes do not prove robust timing or full
release acceptance; remaining acceptance limits stay explicit.
No main promotion or public activation;
the full recovered assignment and release gates below remain active.

## Previous development checkpoint: Core-only independent outer sealer — 2026-10-23

The [Core-only sealer checkpoint](verification/2026-10-23-core-outer-sealer.md)
removes duplicate Flask/ORM initialization only from independent finalization.
Primary auth/prepare/bind, HTTP models, DDL, authority/privacy fences and all
native deadlines/resource limits remain. Shared policy preserves exact
capabilities/incarnations, canonical locks, late-binding rejection, monotone
timestamps, the deleted-owner write fence, one-use uncertainty and commit-before-ACK.
There are106 unit/startup passes on matching final production bytes,98 actual
PostgreSQL policy passes and34 native process/auth/uncertainty passes. An
uninstrumented full constructor is ready in8.664s under the unchanged10s
budget, cleanup confirmed; no robust speedup is inferred. After RAM recovers,
same-source registered HTTP is5 pass/4 constructor warmup failures; whole-owner
erasure is2 pass/1 constructor warmup failure. Success/new-process approval
replay and other missing target markers remain unreached. A separate fixed-label
registered-wrapper startup is ready in9.054s; its final SDK registry warmup
takes2.563s after full app setup. This is an investigation lead, not sole-cause
proof or a repaired timing gate. All original limits remain.58 focused Node
consent/waiting/copy checks pass without installing dependencies; browser/build
and full release acceptance remain open. No main promotion/public activation.

## Previous development checkpoint: offline SDK frame-order fidelity — 2026-10-23

The [SDK test-fidelity checkpoint](verification/2026-10-23-sdk-loopback-frame-order.md)
preserves production's genuine guard/ready/validated-input sequence before
installing the unchanged offline HTTPX transport. Three regressions go RED/
GREEN;64 startup checks pass. The complete native harness passes20 methods
plus3 subtests. Initial timing/missing-file failures remain recorded; no robust
timing or production acceptance is inferred. Registered HTTP on this exact
source is6 pass/3 constructor warmup failures; success/replay, backend loss and
raw rebegin remain RED before their markers. Both ACK-loss cases and the other
two batch-B modes pass their intended markers. Whole-owner erasure passes3/3:
no completed deletion while the original HTTP owner is alive, including after
resolution; original exit/cleanup then confirmed. Complete purge/remote erasure
is not inferred.
Main/inspection and all original limits stay
unchanged; the full recovered scope and release gates remain active.

## Previous development checkpoint: registered HTTP test fidelity — 2026-10-23

The [fixture-order checkpoint](verification/2026-10-23-registered-http-fixture-order.md)
removes common test-only ORM work before the genuine production guard ACK,
while registering the unchanged hydration observer before the original model
factory. Mode-specific test hooks install after real model setup but before
warm ACK/input. No production source, authority assertion or budget changes.
A twelve-mode cold-order regression goes RED/GREEN;61 startup checks pass.
Final native PG/Redis/SDK verification is4 pass/5 failures: four constructor
warmup failures and settlement ACK loss stopping before its intended marker
with unknown execution. Both fixtures stop PG cleanly; no OOM or cap event.
Success includes consumed-approval replay from a new process without a second
charge/SDK call. Batch B initially refuses the RAM floor, then runs after
recovery. Three whole-owner erasure modes remain unrun with RAM again below
the original floor. Native HTTP remains RED;
this is not complete release/Windows/browser/operator acceptance or promotion.

## Previous development checkpoint: HTTP SDK startup isolation — 2026-10-23

The [SDK isolation checkpoint](verification/2026-10-23-http-sdk-startup-isolation.md)
moves an unnecessary eager HTTP-side SDK import to the legacy provider boundary,
with an early and post-import operator-stop check. All models, actual SDK/zero retries, independent controls
and original deadlines remain. A fresh-app import blocker goes RED/GREEN while
verifying every model module is retained. The uninstrumented full constructor
now passes at8.820s on final bytes under the original10s/512MiB/one-CPU bounds, cleanup confirmed.
The final scoped selection passes292 tests, plus10 actual offline-SDK transport
checks, plus20 native PostgreSQL authentication/uncertainty/approval checks,
without skips/errors/OOM. After a RAM-floor refusal/recovery, actual registered
HTTP records2 fault-mode passes/1 success-case warmup failure,0 errors/skips/OOM.
Second-process replay is not reached; the HTTP gate remains RED. The earlier scalar-control warmup failure's
cause remains unestablished despite current6/6 passing auth cases. This is not complete
candidate, browser, operator or production acceptance. No promotion/deployment.

## Previous development checkpoint: HTTP startup measurement — 2026-10-23

The [startup investigation](verification/2026-10-23-http-startup-overlap-wip.md)
reproduces the actual10-second constructor failure without database/Redis
services or request admission. Measured sequential warmup pressure motivates a
split begin/await experiment with retained original process ownership; neither
precompilation nor overlap has yet passed the full startup gate. Intermediate
regressions pass250 final checks after RAM recovered; full native startup and
registered HTTP/PG acceptance remain open. This is development WIP, not production
acceptance. Later profiling measures full model autoload at0.416s, so the model
set remains intact. A new pure identity/digest extraction removes supervisor
ORM dependencies and passes a fresh Windows import-blocker plus unchanged-
definition/digest checks. Current-source JUnit records254 passes/0 failures,
including real invalid-URL worker denial. Original Docker clients subsequently
confirmed exited0/OOM=false. The native PG follow-up records90 passes/1 failure:
the valid scalar-authentication case fails in control startup before auth.
Disposable PostgreSQL stopped gracefully; container exited1/OOM=false. Memory-
cap pressure was observed, not established as the cause. The full constructor still fails at9.542s
and the HTTP-first prototype at9.571s. The earlier250 checks predate this
extraction, not current-source full proof. No merge/deployment follows.
Original deadlines, complete scope and promotion gates remain.

## AI Insights: durable one-use approval consumption — 2026-10-23

The [approval-consumption checkpoint](verification/2026-10-23-insights-approval-consumption.md)
adds signed version2 UUID identity consumed atomically with the existing ledger
reservation/debit. Both real consumers bind the exact quote and original expiry;
database uniqueness/immutability prevents reuse after settlement or refund.
Expired consumed tokens are denied before legacy recovery. Unresolved version2
reservations cannot be taken over or automatically compensated by a new request;
historical recovery remains separately tested. No new retention table, token/
prompt/report storage, retry/refund claim or operator recovery policy is created.

Final SQLite/offline-SDK selection passes245 checks; actual disposable PostgreSQL
passes6 concurrency/native-constraint/incremental-migration checks. Production
source identities match. First native HTTP selection is2 pass/1 warmup failure;
expanded verification is0 pass/3 warmup failures, before execution. New second-
native-process replay assertions remain unreached. Startup10/request15/node120
limits are unchanged; root cause is open. Final Node26.12.1 is974 pass/1 absent-
Vite-graph failure, still RED. No full candidate gate, public activation,
retained migration, deployment or main/inspection promotion follows. Full
recovered product scope, durable outcome/operator recovery and browser/release
acceptance remain open. Maintenance stays PAUSED.

## Previous: AI execution uncertainty is not retry permission — 2026-10-23

The [AI waiting checkpoint](verification/2026-10-23-insights-execution-waiting.md)
fixes an actual UI request path: pending/reconciliation/non-retryable responses
previously offered generation Retry. Fixed NL/EN waiting copy now links to
read-only status instead. Approved lost/proxy/incomplete responses remain
unknown, not failed-before-execution. A same-page synchronous single-flight/
no-retry latch never unlocks from a later clear observation; stale-owner
results remain inert. No backend, pricing, refund or retry authority changed.

26 new checks and96 scoped checks pass; full serial Node26.12.1 is975 tests:
974 pass/1 absent-Vite-graph failure, still red. Six JS/JSX identities match
syntax parsing, exit0/no OOM. No frontend graph/browser was installed. Actual
rendered behavior, durable cross-remount approval/request identity, public
owned-ingress/pool lifecycle and the complete product/release gate remain open.
Main/inspection remain separate and maintenance stays PAUSED.

## Previous: privacy localization and evidence-accurate copy — 2026-10-23

The [localization checkpoint](verification/2026-10-23-privacy-localization.md)
adds complete visible-source NL/EN copy for privacy and deletion-receipt pages,
with whitelisted recovery messages, safe unknown/error defaults, locale-aware
dates and preserved confirmation/cooldown/operation semantics. Export no longer
promises every field or a saved browser download; local connection removal does
not promise provider-side revocation. A stored receipt is historical browser
evidence, not a statement about any currently signed-in account.

97 scoped checks pass. The full serial Node26.12.1 selection is949 tests:948 pass,
1 absent-Vite-graph failure, still red. Nine changed JS/JSX files pass syntax/
literal-copy checks, not lint/build/browser acceptance. Robert approved the
portable26.12.1 Node patch; official SHA256 and Valid OpenJS Authenticode match.
No frontend graph/browser installation, backend/schema/retained-data mutation,
main/inspection promotion, deployment or maintenance reactivation occurred.
Source-level privacy localization is implemented; rendered, linguistic/legal
acceptance and all other full recovered product/release gates remain open.

## Previous: private execution status and waiting UX checkpoint — 2026-10-23

The [private-status checkpoint](verification/2026-10-23-private-execution-status.md)
adds exact-owner/session-rechecked, no-store runtime observations and authoritative
consent readback. Active execution, actual stop intent and uncertain provider/
credit outcome stay distinct. NL/EN waiting copy and an owner-bound, non-authoritative
deletion display hint retain the original operation through reload without granting
retry, cancellation, refund or completion authority. Receipt recovery remains
completed-receipt only; operator review remains required before continuing a
blocked deletion. Consent and privacy page state resets across owner/session changes.

82 distinct scoped backend checks pass. The full serial native Node selection is
919 tests:918 pass,1 fails because the cleaned local Vite dependency graph is absent;
it remains red. Ten changed JS/JSX files pass syntax parsing, not lint/build/rendered
acceptance. Browser verification and full privacy-page localization remain open,
alongside the full recovered product/release scope. No public ingress activation,
retained data/schema mutation, main/inspection promotion, deployment or maintenance
reactivation occurred. Earlier296-check runtime evidence below remains separately
dated; it is not silently re-counted as a complete current-candidate gate.

## Prewarmed SDK registry: focused regressions pass — 2026-10-23

The [prewarm checkpoint](verification/2026-10-23-prewarmed-sdk-registry.md)
measures the remaining deadline failure and moves SDK registry import/engine
setup before HTTP admission. The original startup10/request15/node120 limits
remain. Preparation is single-use only after committed charging; the marked
route requires a healthy same-database warm capability and refuses cold
fallback. Minimal mapper/FK imports retain existing locks, consent and transition
helpers. The actual settlement-ACK-loss replay now passes. Final same-source
selections pass296 distinct scoped checks, including all9 registered HTTP
scenarios and the original erasure3/3. The verified checkpoint records exact
frozen hashes, intermediate failures and unchanged resource/time caps.
Full release/dependency currency, public activation, durable retry, NL/EN waiting
UX and operator gates remain open; main/inspection and retained data are unchanged.

## Previous: internal HTTP/auth outer-registry integration — 2026-10-23

The [current internal integration](verification/2026-10-23-owned-http-authentication-registry.md)
now prepares the outer row before forwarding a request; atomically authenticates
scalar session identity and binds the owner before matching parent ACK; pins
subsequent auth/quota to that identity; propagates the binding through actual
charge/SDK/disclosure; and requires independent outer sealing after original
native exit/cleanup before returning a response. Authenticated method/consent
denials remain scalar-only, with quota and credential-source policy preserved.

Current scoped proof is285 distinct passing checks. In addition to78 actual PG
policy/control/auth RPC and183 protocol/shared policy/auth/method/quota/SDK
service cases, bounded individual actual HTTP selections pass eight registered
route cases,13 owned HTTP controls and all three original erasure phases.
The original no-completed-deletion-while-HTTP-owner-alive reproducer is green3/3.
The ninth registered case, settlement-ACK-loss, remains red before its intended
fault: native DEADLINE, no loopback POST, no settlement marker, no OOM. Fixture
pre-ready HTTPX import and cold registry/SDK startup still require separate
measurement; the complete release gate has not passed. Earlier module timeouts
and RAM-floor refusals remain recorded. Time and memory limits were not relaxed.

The settlement-path deadline failure, full HTTP/runtime verification,
durable approval/idempotency, pre-Flask ingress/body ownership and pool lifecycle,
visible bilingual waiting UX, supported-runtime/full product/release and operator
gates remain open. Public ingress is inactive; main/inspection are not promoted,
no retained data or deployed schema is changed, and maintenance remains paused.

## Bounded outer-registry control prerequisite — 2026-10-23

The [new native control path](verification/2026-10-23-outer-http-registry-control.md)
uses separate prewarmed primary and parent-only sealer processes. It retains
the original native owner/Popen/Job before preparation; records exit only after
actual handle/cleanup observation and exact durable ACK; and keeps lost ACK,
missing rows, busy cleanup or substituted identity uncertain. It performs no
cold process creation or SQL in an admitted caller, and the sealer cannot
prepare/recreate/rebind a missing record.

This is still a standalone prerequisite, not actual HTTP/auth/SDK integration
or repaired whole-owner erasure. Explicit scalar authentication/recheck/binding,
parent ACK before founder reads, binding propagation through billing/SDK/final
disclosure, total budgets and visible bilingual waiting UX remain required.
Verification scope and failed intermediate attempts are recorded above; full
product/release and promotion gates remain open, and public ingress inactive.
The final frozen-source focused pytest selection passes135 tests with no
failures/errors/skips, including20 native outer-control and9 actual registered
HTTP regressions. Its earlier standalone20-case pass is overlapping, not added
again. This does not establish actual outer HTTP registration or full acceptance.
Additional shared-lifetime controls pass20 Linux native SDK,12 Linux preparation
protocol and12 Windows preparation protocol cases. Together179 scoped checks
pass, not full-candidate acceptance. The unchanged actual HTTP-erasure diagnostic
still has2FAIL/1PASS at the intended original-owner assertion; it is not replaced
by synthetic outer bookkeeping or idle-owner tests. No main promotion follows.

## Outer HTTP-operation registry foundation — 2026-10-23

The [new outer lifetime foundation](verification/2026-10-23-outer-http-operation-registry.md)
adds payload-free prepared identity independently of reservations/SDK work,
immutable authenticated scalar-owner binding, distinct child/parent capabilities
and SQL protection against reopening/deleting unresolved evidence. Exact current
permits admit only their own new work without clearing other SDK or financial
uncertainty. Real consent withdrawal and account deletion now include registered
outer state; no local-stop or remote-cancellation completion is fabricated.

A new composite FK exposed an existing generic export/deletion discovery bug:
single FK columns were compared to unrelated parent primary-key domains. Actual
PostgreSQL RED/GREEN evidence supports the full-constraint join repair; direct
owner filtering is preserved. Final frozen-source scoped selection:494 passed,
zero failures/errors/skips in that selection. The unchanged separate actual-
erasure diagnostic still has2FAIL/1PASS at its intended original-owner invariant.
Exact source/cleanup evidence and remaining scope are in the checkpoint above;
these results are not full-candidate acceptance.

This is not yet the HTTP process integration. The original actual-erasure
diagnostic's two unsafe completed-erasure phases remain open because the actual
HTTP supervisor does not register/finalize this lifetime yet. Bounded independent
registry I/O, original-handle exit/cleanup proof, missing-ACK uncertainty,
durable approval/idempotency and bilingual waiting UX are next. Public ingress
stays inactive. No main/inspection promotion or broader release gate is cleared.

## PostgreSQL deadline prerequisites — 2026-10-23

The RAM blocker was absent after resumption. The [targeted PostgreSQL checkpoint](verification/2026-10-23-postgres-deadline-prerequisites.md)
records the previously blocked revoke/delete dispatch-boundary cases passing
unchanged, followed by four new real-PG raw-reservation durability cases passing
after post-charge rollback and fresh sessions/connections. All six cases pass,
with no errors/skips, unmodified concurrency budgets and graceful DB shutdown.
Only tests/documentation changed; this is not a hard-deadline repair, live-child
privacy proof, full migration/backend/browser acceptance or main promotion.
Current portable PowerShell/Git/GitHub CLI/Docker CLI were verified/prepared;
the host Docker server remains unchanged and the version heartbeat stays paused.

The same-day native lifetime follow-up in that checkpoint reproduces an actual
SDK child surviving supervisor death without a guard, on Windows and Linux.
The diagnostic-only Windows Job/Linux parent-death candidates confirm child
exit after supervisor hard-kill; injected denial prevents SDK admission. Final
serial runs also confirm cleanup, and two shared SDK-helper regressions pass.
No production executor changed. Real PostgreSQL owner-lock release versus child
death/consent-revocation ordering was subsequently probed below, not repaired.

The new combined real-PG/guarded-SDK diagnostic now reproduces a distinct RED:
terminating only the owner's exact disposable DB backend allows real consent
revocation to commit while the OS supervisor and SDK child remain alive. A
positive control confirms child exit, verifies the owner still blocks the
revoker, then explicitly releases the owner transaction before commit. The
final serial driver matches expected exits1/0 and confirms cleanup/graceful DB
shutdown; this is not a green privacy gate, route/credit/deletion acceptance or
post-revocation disclosure proof. The [proposed execution-lifetime ADR](adr/ADR-20261023-ai-execution-lifetime.md)
records the resulting durable-admission/uncertainty requirements. Robert then
explicitly approved an execution register and clear pending privacy status:
revocation denies new AI work immediately; account erasure is complete only
after confirmed local stop and full purge. Implementation/acceptance remains
open; approval is not a claim of an API/UI change or a remote-cancellation
guarantee. All other release/promotion gates remain open.

The [first registry foundation](verification/2026-10-23-ai-execution-registry-foundation.md)
now adds payload-free identity and claims, owner-bound raw-reservation admission,
atomic registered-execution stop intent on revocation, and distinct409 deletion
waiting states that retain local/provider/financial uncertainty. Ten new actual
PG tests and the two unchanged concurrent privacy cases pass (12 total). A
preloaded-status race has real RED/GREEN proof; no native execution or UI
completion is claimed. The new schema revision is unapplied outside disposable
tests; the synchronous provider route still does not register executions.
Controller/budget/refund/status-UI/reconciliation integration is next, not main
promotion or deployment. All broader release gates remain open.

The [registered-execution financial follow-up](verification/2026-10-23-ai-execution-financial-fencing.md)
now prevents pending/UNKNOWN executions from escaping through financial helpers,
even after an externally refunded old ledger. It guards charge/reuse/refund,
settlement, publication markers and compensation shortcuts without introducing
a committing registry call inside credit locks. Actual retained-object tests
also reproduce and repair refunded-marker revival and lost account-credit
updates. Final serial selection:40 registry/financial tests plus the two existing
concurrent privacy controls pass (42 total); explicit RED evidence precedes
both repairs. No synchronous SDK registration/controller, absolute deadline,
waiting UI, full release acceptance, main promotion or deployment is claimed.

The [native SDK runtime foundation](verification/2026-10-23-ai-native-runtime-foundation.md)
adds real standalone guarded SDK execution, bounded sensitive IPC and an
independent child deadline/observed cleanup. Final serial checks pass on the
new stable Python3.15.1:19 Windows +19 network-disabled Linux cases (38 total),
including actual loopback SDK I/O, blocked resolver/pipe, live stop, supervisor
hardkill, environment isolation and conservative uncertain outcomes. The old
synchronous service still reproduces its3 deadline failures; it is unchanged
and does not invoke the new runtime. Durable controller/claim binding, full DB/
request budgets, refund integration and waiting API/UI remain next. Application
Docker/Render/compliance pins still need a coordinated3.15.1 refresh; portable
test-tool preparation is not proof of complete runtime/dependency currency.

The [registered native controller follow-up](verification/2026-10-23-ai-registered-native-controller.md)
now connects real guarded SDK execution to committed owner/reservation claims
through a bounded private registry process. Actual SDK/PG tests cover live
withdrawal, exact registry-backend loss, no-input after historical admission,
operator stop and conservative missing ACK/exit evidence. Refused thread starts
have explicit RED/GREEN cleanup regressions on Windows and Linux. Final serial
selection:13 controller +40 registry/financial +2 existing privacy controls,
plus20 native cases per platform (95 focused checks); no failures/errors/skips.
Both migration constraint preservation and compatible downgrade are tested in
an isolated disposable schema, not the whole supported migration history.
The route remains inactive: request context/complete phase budgets, both typed
refund paths, claim-fenced financial/publication integration, waiting API/UI and
full release acceptance are still required. No main/inspection promotion,
deployment, paid provider, retained-data removal or heartbeat change occurred.

The [typed route uncertainty repair](verification/2026-10-23-ai-uncertainty-route-fencing.md)
now preserves the shared execution uncertainty through the actual service and
route instead of converting it into a refundable fallback or generic error.
Six initial RED cases exposed the unsafe paths; the final8 cases also cover
real aborted PG transactions/expired authenticated owners. A fixed503 pending
contract performs no refund, settlement, marker resolution or ORM refresh and
makes no zero-charge, stop, cancellation or completed-erasure claim. Final
serial selection:8 new propagation +13 PG/native controller +40 registry/finance
+10 existing real-SDK/isolated-route controls pass (71 total), with no failures,
errors or skips and graceful DB shutdown. This is not native route activation:
trusted request context, lock handoff, execution-claim financial fencing,
all-phase budgets, waiting UI and the full release gates remain open.

The [exact executor-claim financial checkpoint](verification/2026-10-23-ai-financial-executor-claims.md)
now requires the matching private execution ID/token and, for attempt-marker
operations, the immutable request fingerprint. Eleven actual RED cases exposed
claimless financial/recovery and automatic-refund bypasses. The final serial
run passes66 new claim cases +40 existing registry/finance +8 typed uncertainty
+13 actual PG/native-SDK controller +10 genuine SDK/offline controls = **137
focused checks**, no failures/errors/skips. Two real owner-lock waits verify
fresh authorization after a committed claim change; existing state probes now
supply valid claims so they continue testing state. Automatic recovery blocks
registered pending charges before mutation, without blocking resolved known
history indefinitely. Actual route/controller activation, trusted claim
plumbing through report/cache publication, whole-phase budgets, waiting API/UI
and complete release acceptance remain open. Neither main nor inspection was
promoted; no retained data, deployment or paused heartbeat was changed.

The [route executor-claim handoff](verification/2026-10-23-ai-route-executor-claim-handoff.md)
now preserves private authority through refund retries, compensation's two
snapshots, refunded receipts, publication relinquishment and isolated-session
heartbeat renewal. Seven actual RED helper cases are repaired;32 new PG cases
cover valid/missing/wrong/foreign/stale claims and actual aborted transactions.
Final serial selections pass98 financial +40 registry +8 typed uncertainty +13
PG/native-SDK controller +10 genuine SDK/offline controls, then120 complete
provider-failure route compatibility cases: **289 passed**, no failures/errors/
skips. The latter module first reproduced6 environment-dependent failures;
explicit Groq selection in four synthetic-SDK test functions repairs them
without changing production validation or weakening assertions. Its SQLite/
double-based route evidence is not PG/live-provider acceptance. Native route
activation still requires typed trusted context, transaction handoff, actual
claim-bound publication and whole-phase budgets; waiting UI/full release gates
remain open. Main/inspection, retained data and the paused heartbeat are unchanged.

## Private registered insights service context — 2026-10-23

The [registered insights service checkpoint](verification/2026-10-23-registered-insights-service-context.md)
binds authenticated-caller scalar inputs, the exact frozen provider request and
one unchanged absolute deadline without silently ending any caller transaction.
The actual native controller's committed outcome and exact execution claim are
validated before report parsing and retained separately when output is rejected.
No direct-SDK fallback or cache/financial mutation is added to this entrypoint.
Two actual Flask serialization counterexamples drove a plain immutable/slotted
context/result repair; a repr-redacted dataclass was not sufficient. The context
is not authentication and must never be reconstructed from public/provider JSON.

Final exact-source checks passed **230 focused cases**: 39 service/PG, 13
controller/PG, 120 route regressions, 10 genuine SDK transport, eight PG uncertainty
and 20 native runtime cases on each of Windows and Linux. Initial Windows timing
failures remain recorded, not declared permanently fixed by the passing rerun;
isolated sibling-import defects were repaired without extending deadlines. All
workloads ran one at a time, without paid providers or production data.

This is an internal service seam, **not actual HTTP-route activation**. Route
transaction handoff, claim-bound settlement/publication, whole-phase budgets,
honest waiting API/NL+EN UI and the complete release/retained-data/operator gates
remain open. The full 44-component/13-foundation scope is unchanged. There is no
main/inspection promotion, deployment, retained-data deletion, daemon/global
upgrade or reactivation of the explicitly paused version heartbeat.

## Claim-bound registered insights publication — 2026-10-23

The [registered publication checkpoint](verification/2026-10-23-registered-insights-publication.md)
adds separate write/verify entrypoints requiring the exact private execution,
prepared request, reservation and settled report digest. API-owned owner,
execution, account and ledger locks remain held across erasure-fenced Redis
write/readback, with fresh post-I/O SQL/lease and transaction-identity checks.
Existing parent transactions are rejected unchanged; there is no hidden caller
commit/rollback, legacy authorization fallback or financial marker resolution.
The private observation requires explicit status rather than truthy coercion.

Two baseline controls reproduced the future registered integration's missing
legacy-cache authority boundary. Three further RED controls caught Python
bool/int and int/float equality accepting different JSON; observed cached schema
and exact canonical digest now determine confirmation. The final serial test
selection passed **327 focused cases**: 62 publication/PG, 98 financial-claim/PG,
39 registered service/actual offline SDK, 120 route and eight PG uncertainty
controls. Exact-source/log hashes are maintained in the linked checkpoint.
These controls use real PostgreSQL with an explicit Redis protocol double, not
native Redis/server acceptance. Known exit metadata is seeded only for these
authorization fixtures; actual native SDK evidence remains separately scoped.

PostgreSQL/Redis are not an atomic distributed transaction: backend loss may
leave a Redis value but cannot return confirmed or clear the durable marker.
Actual HTTP activation, request-wide pool/connect/SQL/Redis/cleanup budgets,
waiting API/NL+EN UI and the complete release/operator gates remain open. The
full 44-component/13-foundation scope, main/inspection refs, retained data and
explicitly paused version heartbeat are unchanged.

## Owned insights preparation prerequisite — 2026-10-23

The [owned preparation checkpoint](verification/2026-10-23-owned-insights-preparation.md)
reproduces a real session-authentication table lock escaping an operation budget,
then moves actual authentication/consent, assessment/context, fenced cache probe
and quote preparation into one prewarmed guarded process. Private configuration
follows OS-guard readiness; request admission does not cold-spawn or replay.
Strict bounded semantic IPC, canonical rational parsing, finite JSON, immutable
explicit-status outcomes and observed cleanup preserve uncertainty instead of
inventing success. No SDK generation, reservation, settlement or publication
is performed by this phase; canonical context may persist its snapshot.

Final frozen-source verification passes **118 focused checks**: 9 actual PG
preparation, 12 Linux protocol, 62 publication/PG, 13 registered native/PG
controller, 10 genuine SDK/offline transport and 12 Windows protocol cases.
Four two-second-budget stalls stop locally in approximately 1.52 seconds;
startup is outside admission and OS/thread scheduling limits still apply.
All workloads were serial, final fixture exit0/OOMfalse, PG gracefully stopped.
Source/log hashes, retained REDs, warnings and precise limits are in the checkpoint.

The new phase is HTTP-unactivated; manual Flask request context does not run
middleware/rate-limiter hooks. Whole-route authentication/limiter/context/credit/
SDK/settlement/publication/disclosure budgets, post-fork worker lifecycle and
bounded admission still need integration. The honest pending API/NL+EN UI,
erasure-completion journey and complete release/operator gates remain open.
Full 44-component/13-foundation scope, main/inspection refs, retained data and
the explicitly paused daily version heartbeat are unchanged.

## Actual insights-route cache identity — 2026-10-23

The [wired route checkpoint](verification/2026-10-23-insights-route-publication-identity.md)
reproduces two schema-valid confidence-number substitutions that Python treated
as equal but whose canonical settled-report digests differ. The actual blueprint,
stored auth, real signed quote, genuine offline SDK/parser and PostgreSQL path
returned200 and resolved the original marker after a lost cache-write ACK.
The route now compares readback with the original settled digest, preserving
ordinary exact/key-order recovery and existing compensation/audit semantics.
Invalid float scores remain rejected; earlier faulty probe premises are retained
and explicitly distinguished from the two genuine route counterexamples.

Final frozen-source verification passes **205 focused checks**: five new actual
route/PG cases,120 existing provider-failure routes,62 registered publication/PG,
10 genuine SDK/offline transport and eight PG uncertainty cases. All serial,
final fixture exit0/OOMfalse, PG gracefully stopped. Full source/log hashes and
the intentionally narrower fixture scope are in the checkpoint.
This is an existing-path repair, not registered/native
route activation, full middleware or real Redis acceptance. The lifetime ADR
now details shared HTTP policy/limiter dispatch before outer hooks and the final
privacy-fenced response acceptance handshake required for genuine activation.
Full pending API/NL+EN UI, historical complete release/operator gates and the
44-component/13-foundation scope remain open; main/inspection, retained data
and paused version heartbeat are unchanged.

## Shared main/insights HTTP policy — 2026-10-23

The [shared HTTP checkpoint](verification/2026-10-23-shared-insights-http-policy.md)
wires main to one actual CORS/security/error/anonymous/audit/origin module and
adds a fresh-process-only internal insights HTTP app using that same module and
actual decorated blueprint. Cookie/Bearer distinctions, ordered hooks, per-app
origin snapshots, bounded429 metadata and private logging remain shared. Trusted
configuration precedes the first limiter import; one explicit enabled Redis
store is required, with no memory fallback or swallowed storage errors.
Startup failure/import contamination denies owner reuse; no listener, schema,
migration, SDK call or native HTTP activation is introduced by this factory.

The first36 policy/security/rate checks pass. The broader selection exposed a
pre-admission observer timeout race in a preparation test; a controlled delayed
warmup reproduces it. The observer now starts after WARM but before the unchanged
two-second request budget. Final frozen-source verification passes **270 focused
checks**:28 policy/fresh-process,5 security,3 per-user rate,220 error/auth/source,
10 actual-PG preparation and4 audit-privacy cases. All serial, fixture exit0,
OOMfalse, PG gracefully stopped. Eight Python blobs match the tested archive;
retained failures, warnings, setup/operation timing and hashes are documented.
Actual persistent Redis quotas/failures, owned pre-Flask dispatch, private
request/response acceptance, exact claim integration, pending API/NL+EN UI and
complete release/operator acceptance remain open. Full44-component/13-foundation
scope, main/inspection refs, retained data and paused version heartbeat remain
unchanged.

## Real Redis HTTP quota and credential-source repair — 2026-10-23

The [real-storage HTTP checkpoint](verification/2026-10-23-insights-http-redis-auth-source.md)
adds actual PostgreSQL session/revocation and Redis8.10.2 tests across fresh HTTP
factory processes. Ten mixed Cookie/Bearer requests across different sessions
and peers share one user's quota; the eleventh is429 and another user remains
independent. Real Redis shutdown fails closed. Expired/missing sessions and
mixed-header credential precedence are tested without any provider preparation,
charge or registered execution.

A real RED exposed an existing empty-Bearer/cookie CSRF inconsistency. Shared
credential selection now supplies the actual source to both authentication and
origin policy, preserving header precedence while denying cookie fallback
without Origin/Referer. Main and the internal factory share the repair. Final
frozen verification passes **74 focused checks**:4 real storage,40 shared
policy/factory,7 main security,3 rate,4 audit and16 auth cases. Six changed Python
blobs match the archive; AST/whitespace/secrets pass. Fixture exit0/OOMfalse,
serial network-disabled512MiB, graceful PG shutdown; retained RED and warnings
are documented. The existing Redis image digest is verified and unchanged.

This closes the specifically scoped shared-quota/failure proof gap, not owned
HTTP/native activation. Whole-request budgets, privacy-fenced response ACK,
registered route claims, pending API/NL+EN UI, erasure completion and complete
release/operator gates remain open. Main/inspection, retained data and the paused
version heartbeat remain unchanged; no deployment or paid provider call.

## Owned insights HTTP transport prerequisite — 2026-10-23

The [owned HTTP checkpoint](verification/2026-10-23-owned-insights-http-transport.md)
adds a prewarmed one-shot full-dispatch transport using the shared actual HTTP
factory and common process lifetime. Fixed bounded body/headers/peer preserve
Cookie/Bearer source and origin policy. Response-ready/nonce acceptance stays
inside request/app context; completion requires close/teardown, actual exit,
owned-resource cleanup and the absolute deadline. This does not establish a
healthy final database/privacy fence. Non-preflight success remains denied.

A fixed internal startup marker also blocks the actual route **before** legacy
context, credit, cache or SDK work, after actual auth/consent/body validation;
rejecting2xx only after dispatch would be too late. Positive-consent preview/
approved/refresh traps prove no legacy work; signed synthetic payloads are not
actual preview-to-approval acceptance. No public path/listener is activated.

The corrected frozen source passes **222 focused checks** across35 protocol,
13 actual owned-PG/Redis,10 existing PG preparation,40 shared policy/factory,
four real-storage factory and120 main provider/billing/publication controls.
Real SQL/Redis/post-ACK teardown stalls return unconfirmed after confirmed local
exit/cleanup around1.52s within the unchanged2s budget. Earlier close/outcome,
SQL-observer and unchanged slow-constructor protocol failures are retained and
repaired without relaxing acceptance assertions. The checkpoint distinguishes
the separately scoped Linux/Windows process controls and raw evidence.

Actual outer interception/body-read ownership, post-fork pool lifecycle, exact
registered claims through all financial/publication paths, transaction-bound
final response assurance, pending API/NL+EN UI and complete release/operator
acceptance remain open. The marker must not simply be disabled to enable a
legacy SDK fallback. Main/inspection, retained data and paused heartbeat remain
unchanged; no deployment, paid provider or global/daemon update.

## HTTP method and live publication-transaction integrity — 2026-10-23

The [method/transaction checkpoint](verification/2026-10-23-insights-method-and-transaction-integrity.md)
repairs implicit HEAD dispatch into legacy AI work and loss of the actual
PostgreSQL publication transaction while SQLAlchemy objects remain unchanged.
The actual route rejects non-POST work after authentication; the registered
write/verify guard retains the original Connection/root/driver/backend/XID and
rejects lost authority before reauthorization, with another check afterward.
No reconnect, refund, marker resolution or public-success activation is added.

Actual RED requests and database mutations are retained. Final serial frozen
verification passes371 focused cases across80 publication,39 service/SDK,
98 financial-claim,120 existing provider/billing/publication,21 method and13
actual owned PG/Redis controls. The fixture exits0/OOMfalse; all four changed
Python blobs match its archive. See the checkpoint for exact evidence and
separate storage/SDK scope. Final claim/response-bound HTTP
assurance and approved honest pending API/NL+EN workflow remain open, along with
all broader44-component/13-foundation, migration/restore and release/operator
gates. The repository/fixture still pins SQLAlchemy2.1.5 despite current upstream
documentation reporting2.1.6; coordinated currency verification is also open.
Main/inspection, retained data and the paused version heartbeat are unchanged.

## Registered owned HTTP disclosure and whole-owner erasure gap — 2026-10-23

The [actual registered HTTP checkpoint](verification/2026-10-23-registered-insights-http-disclosure.md)
connects genuinely signed approval through actual registered SDK execution,
settlement and real Redis publication, retaining the exact claim, executor,
request incarnation, final wire response and original PostgreSQL transaction
through private ACK and financial resolution. Missing commit replies remain
uncertain. Public ingress remains **unactivated**, with preview/cache-only
internal success still denied; no listener/interceptor/pool is introduced.
Final frozen-source scoped regression passes448 cases across actual HTTP/native
generation, protocol, publication, financial claims and existing route controls;
both serial fixtures exit0/OOMfalse. These are not full-candidate acceptance.

A separate real PG/Redis account-erasure diagnostic reproduces **2 failures and
1 passing control**: preparation and post-resolution erasure can report complete
while the original HTTP owner still holds personal inputs/results. SDK-exited
with an unresolved raw charge correctly stays pending. SDK-child exit and a
disclosure ACK do not prove whole HTTP-owner exit. A separately supervised,
payload-free outer operation is required before private preparation, with
parent-only original-handle exit authority and bounded finalization. This is
the next implementation, not a completed erasure guarantee. Durable approval
retry identity is also missing. The checkpoint preserves exact evidence and
remaining gates; passing scoped regression counts do not clear these RED cases.
Full recovered scope and conditional main-promotion requirements remain active.

## Approved real AI-deadline probes — 2026-10-20

Robert explicitly approved bounded real subprocess/offline-SDK and targeted
PostgreSQL probes, one test/service at a time, without paid providers, production
data or deployment. The [Windows/Linux checkpoint](verification/2026-10-20-ai-deadline-real-windows-probes.md)
records two real Python3.15/Groq1.7 runs reproducing3 deadline-claim failures and2
positive controls. A0.25s I/O timeout allowed a1.32s slow-drip result and0.66s
controlled resolver delay; `join(timeout)` left actual SDK work active. Explicit
local termination succeeded but proves no remote provider cancellation. The
reusable diagnostic is not a green regression or a production executor repair.
After isolated ICU/socket/bootstrap corrections, one unmodified PG18.6 deletion-
before-dispatch control passed in0.790s, with graceful database shutdown. This
does not close the older broader PG16 failures or prove uncertain-dispatch
ledger recovery. Two following serial cases did not start because host RAM
was below the fixture preflight threshold. The subsequent two real SDK failure
controls passed: HTTP500 and stalled body each made one observed server POST,
returned the expected typed SDK failure/fallback, and closed the transport.
The complete diagnostic still has3 failures/4 passes, not a deadline repair.
The subsequent Linux SDK-only container run reproduced the same3/4 outcome
in8.965s, with exit1/OOMKilled=false and no remaining running test container;
these gaps are not Windows-only. That256MiB test workload did not lower the
separate PostgreSQL safety threshold. The following PG launch preflight stopped
at145124KiB free RAM before any test began. The next proof must cover guarded
worker lifetime and actual owner-lock release, not repeat SDK-only controls.
A fresh PG launch preflight again stopped below700MiB free RAM before creating
a container. Source review also confirms that the durable raw credit marker
cannot itself stop a live child after owner/consent locks release; that privacy
boundary must be solved together with the executor. Earlier pending-answer
notes below are historical. All full release gates, manual main gate and paused
version heartbeat remain unchanged.

## Hard AI deadline: uncertainty integration gate — 2026-10-20

The [candidate-design probe](verification/2026-10-20-ai-deadline-uncertainty-probe.md)
executes the actual provider helper AST with a controlled uncertainty sentinel:
it becomes ordinary refundable fallback, failing the required distinct-outcome
assertion. The two-case probe is1 failed/1 passed, not deadline acceptance or
proof of a live incident. Both actual route refund paths must be accounted for
before wiring a cancellable executor. A generic timeout/exception wrapper could
release the durable dedup fence while dispatched work remains uncertain.
Robert subsequently approved the bounded subprocess/offline-SDK and targeted
PostgreSQL exception recorded above; no broader authority is inferred. No
production timeout, executor, billing, main or deployment change was made.

## Verification loading and ordering — 2026-10-20

The [verification checkpoint](verification/2026-10-20-session-verification-ordering.md)
repairs the previously open client loading race and same-token result ordering.
Original11-case RED had8 failures/3 passes; service-only sequencing left5 UI
failures. Service and UI invocation fences now keep old results from finishing
newer loading or replacing newer profile/availability state. Accepted auth
transitions finish loading independently; effect cleanup supersedes old UI
continuations. Current-token401 invalidation remains authoritative, including
an older request's401. Final native selections pass107 focused,180 state/helper
and228 page/source cases, overlapping. Cleanup/replay checks execute actual
callback/effect bodies, not mounted React or browser Strict Mode. All other
browser/cookie/server, full build/integration and release gates remain open;
main stays separate and the recurring version heartbeat stays paused.

## Client auth-result ownership and approved portable tools — 2026-10-20

The [auth ownership checkpoint](verification/2026-10-20-auth-result-ownership.md)
repairs stale verification/login/registration/profile results crossing a later
await boundary and overwriting replacement client state. Original service RED
had5 failures/2 passes; service-only repair still left6 consumer failures.
Expiry cleanup now also carries its original session provenance. Final native
selections pass89 focused,162 state/helper and228 page/source cases, with
overlap. Profile state is keyed by owner/generation, never bearer token.
These are not React rendering, browser/cookie/server-revocation or full receipt
acceptance; the existing loading-state race and full release gates remain open.

Robert subsequently explicitly approved the two exact temporary portable tools.
The [tool checkpoint](verification/2026-10-20-approved-portable-tools.md) records
official hash/size verification, safe fresh extraction and successful version
probes for PowerShell7.6.7 and CLI2.102.0. No system installation/global PATH,
full dependency restore or heavy gate was run. Earlier pending-answer notes
below describe the prior checkpoint, not the current approval status. Main stays
separate and the daily version heartbeat stays paused.

## API response confirmation and toolchain audit — 2026-10-20

The [response checkpoint](verification/2026-10-20-api-response-confirmation.md)
repairs unreadable successful JSON responses being acknowledged as success.
They now return an unconfirmed-result failure, without claiming rollback or
automatically retrying. Bodyless HTTP semantics, current-session401 and existing
rate/credit/status behavior stay supported. Expanded RED had13 failures/12
passes; final selections pass69 focused,142 state/helper and228 page/source
cases (overlapping), including actual action-rejection callback behavior.
These are not browser/server/domain-receipt acceptance. The tool audit also
found PowerShell7.6.5/CLI2.96.0 behind official stable7.6.7/2.102.0. Portable
tool preparation awaits a separate human answer; no download/install or global
setting change is inferred. Full release gates remain open; main stays separate
and the recurring version heartbeat stays paused.

## Browser-storage failure resilience — 2026-10-20

The [storage checkpoint](verification/2026-10-20-storage-failure-resilience.md)
repairs unguarded token-storage acquisition/read/write/removal and memory-only
metadata cleanup, plus optional navigation/phase/reentry storage exceptions.
The initial service loop had9 failures/1 pass; the effect loop had9 failures.
Final native selections pass51 focused cases,115 state/helper cases and228
page/source cases, with overlap. Failed token storage is not reattached during
that module lifetime, and unrelated storage keys remain untouched. This does
not guarantee erasure if removal is denied, durable logout after failed server
revocation, reload safety or rendered/browser acceptance. No package/build,
server/provider/DB, main promotion or deployment ran; full gates remain open.

## Logout session-ownership repair — 2026-10-20

The [client logout checkpoint](verification/2026-10-20-logout-session-ownership.md)
repairs late logout clearing a replacement token/profile, UI auth state or
navigating the newer session to login. Token/generation guards protect both
cleanup boundaries; six callers respect stale completion, and deferred draft
confirmation is bound to its original session. The original15-case loop had
12 failures; service-only repair left6 UI failures. The expanded focused28
cases now pass, followed separately by92 state/helper and228 page/source cases
on Node26.12.0. These overlap and are not rendered/browser/server-cookie proof.
No build/server/provider/DB, package installation, main promotion or deployment
ran. Browser/cookie/storage and full release acceptance remain open; the daily
version heartbeat stays paused.

## Bounded library / hosted gate refresh — 2026-10-20

The later [snapshot path-safety increment](verification/2026-10-20-snapshot-path-collisions.md)
repairs portable exports accepting ambiguous filename/directory identities.
Two tiny real-Git exports first failed the required rejection assertions; both
now reject safely before emitting an archive. Prefix-aware NFC/case-fold and
duplicate checks preserve exact names/bytes rather than silently renaming.
The focused native selections passed46 pure checks and3 real-Git cases on
Python3.15.0/Git2.56.0.windows.2. Read-only checks accept all1,817 baseline tree
files. This is not a full exporter/backend/Linux gate or proof of actual user
data loss. The original Linux/PostgreSQL failures, main gate and paused version
heartbeat remain unchanged; no heavy build/export or application behavior change.

The [light regression checkpoint](verification/2026-10-20-light-library-and-hosted-gate.md)
selected all81 source-library test files before running one64MiB-heap process:
454 reported cases passed; one file loader failed because exact Zod4.6.7 was
not resolvable in that environment. Its questionnaire cases did not execute; no dependency install,
old version, mock or skip was substituted. This is not a full frontend gate.
Live CI at5b7a00b had six jobs with zero executed steps; the backend annotation
still reports account billing/spending blocking startup, not a test assertion.
There is no running job to wait on, and no rerun/spending change was made.
The complete candidate/release gates and light-only restriction remain open.

The subsequent source-state partitions passed72 helper cases (21 files) and
228 component/page source/helper cases (66 files), not browser/API acceptance.
The root selection exposed an independent test-bootstrap issue: eager Vite
resolution hid the source-only age-waiver check. Resolution now stays inside
its own required graph test. The root result is4 passed/1 failed; the real
Vite/PostCSS/Nano ID graph remains unverified because Vite is absent. Pins,
waivers and assertions are unchanged. Neither this nor the pending Zod-only
question authorizes a full dependency install or closes the release gate.

A later offline diagnostic at2b04ded found the exact Zod4.6.7 archive already
in npm's cache, hash-matching the lockfile; the unpacked project-store copy is
incomplete. After staging and byte-checking all840 archive files (approximately
6MB) outside Git, a process-only resolver let all seven unchanged schema tests
run, followed by **461 passing cases** across the original81 library files.
No download, package-manager install, lifecycle script, project dependency/link
change or test waiver occurred. Normal resolution still fails without that
diagnostic preload; frozen installation/build/lint and the Vite graph remain
unverified. This supersedes only the earlier narrow cache-absence assumption,
not the release gate. Fresh CI at2b04ded again has six zero-step jobs, with the
backend annotation reporting account billing/spending preventing startup.

## AI generation-lock cleanup — 2026-10-20

The [lock-lifecycle checkpoint](verification/2026-10-20-ai-generation-lock-cleanup.md)
repairs acquired locks missing their release attempt after renewal setup or
stop/join failure. The original helper produced7 failures in9 tiny isolated
tests; all18 expanded lifecycle cases now pass on Python3.15.0 without app,
real-thread, Redis, DB or provider execution. Primary errors survive ordinary
cleanup errors, with type-only diagnostics. Bounded best-effort cleanup is not
proof of thread termination. Billing/consent/durable-fence behavior, including
post-dispatch Redis-lease-loss handling, stays unchanged. The whole-operation
AI deadline and its required route/process/PostgreSQL proof remain open.

## AI quote consistency — 2026-10-20

The [quote-consistency checkpoint](verification/2026-10-20-ai-quote-consistency.md)
adds exact decimal checks against contradictory positive affordability/monthly
flags and an exceeded action cap without blocking or an approval requirement.
Server denials stay blocking; no backend, token, billing policy or settlement
behavior changed. Three real function-level regressions first failed;21 focused
source/unit cases then passed on native Node26.12.0, including precision and
denial-preservation checks. This is defensive API-data validation, not evidence
of unauthorized backend charging or passing browser/payment acceptance.

## Container-verifier attempt status — 2026-10-20

The [terminal-attempt checkpoint](verification/2026-10-20-container-attempt-status.md)
repairs observed failures remaining marked `running` in the offline verifier.
Failures/interruption now preserve the original exception and record a safe
terminal attempt state where the owned record remains writable. Invalid probe
provenance is not attached as accepted evidence. This does not claim scanner
containers have stopped; actual cleanup inspection remains separate.
Two original status regressions first failed, and the final synthetic module
passed115 cases on Python3.15.0/pytest9.1.1, including the reviewed closed-stderr
regression. No real scans, app/backend matrix,
build or browser ran; the original Linux release failures remain open.

## Landing pricing disclosure — 2026-10-20

The [bilingual FAQ checkpoint](verification/2026-10-20-landing-pricing-disclosure.md)
aligns the public cost explanation with the existing actual-token-cost × 2.5
policy, no new-workflow minimum, and estimate/maximum-debit review with explicit
approval. Only two copy strings changed; billing behavior is unchanged.
Six new cases first produced four expected failures, then the focused
source/unit selection passed13 cases on native Node26.12.0. No rendered UI,
lint, build, full suite or live payment acceptance is claimed. Light-only
work and the paused version heartbeat remain unchanged; main promotion is
still conditional on a complete passing release gate.

## Business-plan alignment refresh — 2026-10-20

The existing Google business plan was updated in place in five scoped areas
with a required-revision guard and native readback. It now separates current
development, earlier red full-suite results, limited compiled-route/restart
evidence and still-open release gates. The full44-component/13-foundation
assignment and paused version automation are unchanged. See the
[alignment checkpoint](verification/2026-10-20-business-plan-alignment.md).

The existing financial workbook was read-only: eight native tabs/seven chart
definitions,218 independent formula-output comparisons, allocation checks and
reciprocal links were verified. No model assumption or formula changed; this
is not demand/accounting, whole-workbook or rendered-chart acceptance. Both
files retain link-reader/non-discoverable sharing, without permission writes.
Private document links, IDs and financial payloads remain outside Git.

## Backend stable migration follow-up — 2026-10-20

The [PostgreSQL concurrency-diagnostic increment](verification/2026-10-20-postgres-concurrency-diagnostics.md)
fixes test-worker release ordering and distinguishes expired injected holds
from generic assertions, with11 pure-stdlib checks on actual Python3.15.
It corrects an over-specific attribution in the old failure record; neither
original PostgreSQL failure was rerun or solved by these lightweight checks.

The [SMTP termination-safety increment](verification/2026-10-20-smtp-termination-safety.md)
separately bounds child cleanup waits and avoids potentially poisoned shared
Event locks after abnormal exit. Uncertain delivery remains PENDING and cannot
authorize an automatic duplicate. Focused native evidence is not a diagnosis
or passing replacement for the original Linux SMTP failure.

The [native context/current-CLI check](verification/2026-10-20-native-context-and-current-cli.md)
passed all five prior deployment/context cases and all49 tiny exporter cases
using isolated official Git2.56.0.windows.2/Compose5.6.0. The four SMTP result
round trips also passed separately on native Python3.12. These checks do not
close the original Python3.15/Linux failures; the native dependency environment
is older. System installations, Docker Desktop and the paused heartbeat were
not changed. No new containers, broad run or real provider/DB work was started.

The subsequent [scan-timeout cleanup increment](verification/2026-10-20-container-timeout-cleanup.md)
repairs ignored stop failures and loss of the primary timeout evidence. All
107 lightweight native verifier tests pass; the new cleanup function has 100%
measured statement/branch coverage. These are synthetic transport tests, not
new real scans or application/PostgreSQL acceptance. Light-only work continues.

The [exact backend matrix](verification/2026-10-20-final-backend-matrix-98104d2.md)
now records the completed **144 passed / 2 failed** PostgreSQL selection,
all 35 supported migration revisions and the independent 106-table logical
restore. The final LF runtime image built; its fresh worker probe is pending.
The separate broad result is **6475 passed / 6 failed**, plus 42 passed
subtests, not green. Three failures expose runner Compose discovery, two
require missing genuine Git metadata, and one is an SMTP process timeout.
Robert chose light checks only during constrained RAM; no new heavy
verification was started.

The later [container-pin checkpoint](verification/2026-10-20-stable-container-pins.md)
separately records nginx's corrected stable-channel selection, ClamAV 1.5.4
metadata, passing changed pin assertions and the outstanding reminder-import
timeout. Neither that source increment nor the red frozen full
backend/PostgreSQL checks is a complete passing promotion gate.

The [backend checkpoint](verification/2026-10-20-backend-stable-migration.md)
records the current-stable dependency/lock refresh and actual Python 3.15
compatibility repairs. Focused runs passed 80 SDK/guard tests, 87 Redis/queue
tests, 126 Stripe tests and 230 financial/privacy/migration/PDF/consent/draft
tests. These selections overlap and are not a unique aggregate or a complete
new-candidate gate. Real Gunicorn bootstrap/health/authentication/shutdown and
the canonical backend runtime image build were also exercised separately.

The complete PostgreSQL selection for SQLAlchemy 2.1's psycopg 3 default
finished red; controlled diagnosis remains pending. Frozen red results,
test-only assertion follow-ups and the final Redis
URL-policy increment retain separate provenance. No main promotion or live
provider/payment/deployment acceptance follows from these focused results.
The existing daily heartbeat remains **PAUSED**, as Robert explicitly chose.

## Compiled recovery and maintenance follow-up — 2026-10-20

The follow-up verification found and repaired two application regressions:
the landing-page privacy link targeted the protected account page rather than
the anonymous notice, and registration did not expose that notice. Both public
entry points now link to `/privacy-notice` before account creation. The notice
still explicitly describes its unconfirmed production/legal details; this is
not legal acceptance.

The compiled Vite 8 output also merged conditional Builder import/preload
calls, which fetched the alternate foundations chunk on the normal first load.
Separate literal import callbacks now preserve the primary/recovery boundary.
The browser assertion still requires one foundations fetch and no refetch on
tab revisits; it was not relaxed to accept the regression. The shared-shell
failure case now keeps the primary shell URL unavailable across component
switches, accounting for the identity component also using that shell.

All ten compiled Chromium recovery tests passed at 390/1440 px. In a separate
run, the three real first-value journeys passed at 390/768/1440 px: public
privacy information, UI registration, onboarding, saved component, evidence,
foundation review, sign-out and subsequent sign-in/persistence. These used a
new, dedicated synthetic SQLite database on loopback, with provider credentials
removed, external actions stopped and no production data or seeded login.
This is not PostgreSQL, Docker-stack, provider or deployment acceptance.

A subsequent rebuild test found Tailwind scanning previously generated `dist`
assets, changing CSS and all dependent chunk hashes on the next build. The
stylesheet now explicitly scans only `src` and the source entry HTML, following
[Tailwind's source registration contract](https://tailwindcss.com/docs/detecting-classes-in-source-files).
Two independent output directories then produced byte-identical shipping
builds on Linux. Source export used LF line endings explicitly; Windows Git
archive defaults otherwise changed the source HTML to CRLF. Tracked `dist` is
regenerated from that Linux output, not hand-edited. The final stylesheet-bound
candidate is undergoing the complete browser/backend/database/compliance gate;
the earlier focused browser counts are not that full gate's result.

The recovery suite is now explicitly selected by CI, with a disposable-stack
opt-in that fails if absent in CI rather than silently skipping. The graph
checker derives all **31** primary/recovery pairs from literal registries and
rejects stale bundles when a new kind is registered. CI builds the diagnostic
graph outside `dist`; shipping bundles do not contain audit metadata. All
three workflows obtain pnpm from the integrity-pinned `packageManager` field
instead of a stale independent version. Local Node 26.12.0 checks passed lint,
**708 frontend tests**, and the real Vite 8 graph audit. **36** focused
deployment-config tests passed on Python 3.12.14; this is not a full Python
3.15 backend regression run.

Hosted verification is blocked by the GitHub account's billing/spending state.
The [frontend check annotation](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/39392678160/job/118527734946)
states the job did not start because recent payments failed or its spending
limit must be increased. No spending limit, payment, plan or permission was
changed. Once the account owner resolves it, rerun the exact inspection SHA.
Robert has accepted a complete equivalent local gate for the one-time promotion
above, but that must not be described as a passing hosted CI run.

The daily 08:15 Europe/Amsterdam follow-up in the owning Codex chat is
**PAUSED**. Robert explicitly chose to keep it paused on 2026-10-20; recurring
version monitoring must not be described as active or reactivated implicitly.
That choice does not pause the current development goal. Its saved scope
preserves the main-promotion gate and avoids paid services, deployment or
production-data changes. The candidate Dependabot configuration checks every calendar
day at 07:00 Europe/Amsterdam and directs version-update PRs to `inspection`.
**That repository configuration is not active until an authorized promotion
places the file on `main`, GitHub's default branch.** Security-update PRs still target the
default branch and must be reviewed/routed under the same manual gate.
[GitHub's configuration reference](https://docs.github.com/en/code-security/reference/supply-chain-security/dependabot-options-reference)
documents the schedule and target-branch behavior. Checks are scheduled review,
not a guarantee of instant updates, successful upstream compatibility or
automatic production deployment. The Node security release announced for
2026-10-21 remains the next explicit runtime refresh check.

Subsequent focused source/native repairs, the frontend direct-dependency
refresh, exact release-age approvals and remaining backend/image version gaps
are recorded in the [local promotion checkpoint](verification/2026-10-20-local-promotion-status.md)
and [current-stable audit](verification/2026-10-20-current-stable-audit.md).
Neither document reports a complete final-candidate runtime gate.

## Frontend build-tool refresh — 2026-10-20

The frontend build toolchain was refreshed to npm 12.2.0, pnpm 12.14.0,
Vite 8.3.4, `@vitejs/plugin-react` 6.1.2, and ESLint 10.13.0. The pnpm
package-manager pin includes the registry integrity value, and the container
build installs those exact npm/pnpm versions. npm registry metadata and the
[official Vite release notes](https://vite.dev/releases) were checked on
2026-10-20; Vite 8.3 is the supported release line. The official
[Node.js release list](https://github.com/nodejs/node/releases) identifies
26.12.0 as the newest Node 26 release on that date.
The GitHub Actions used by this repository (checkout, setup-python,
setup-node, pnpm/action-setup, Docker buildx/build-push/login, Trivy,
upload-artifact, and release-please) matched their upstream latest stable
release tags when checked through GitHub's releases API. Python test/security
tools (pip 26.2.1, pytest 9.1.1, pip-audit 2.10.1, coverage 7.16.2,
pytest-benchmark 5.3.0) and Playwright 1.64.1 also matched current PyPI/npm
releases at review time.

In an isolated container using Node 26.12.0, npm 12.2.0, and pnpm 12.14.0,
the frozen-lockfile install, frontend lint, all **698 frontend tests**, and
production build passed; the frontend Dockerfile also built successfully.
Only the three backend route files inspected by frontend contract tests were
mounted read-only into the test container; no backend database, environment
file, or user data was copied. The build still reports a **572 kB** minified
entry chunk above Vite's 500 kB advisory threshold; code-splitting/performance
review remains open. No hosted CI result is claimed; the GitHub workflows for
PR #134 failed before any steps ran. `pnpm audit --audit-level=high` reported
no known vulnerabilities for the frontend lockfile. Dependabot checks npm, pip, Docker,
Compose, and GitHub Actions weekly; package-manager/runtime freshness still
needs review as new stable releases appear. The Node.js project announced a
26.x security release for 2026-10-21, so rebuild and reverify against that
release before any production promotion.

## Legacy-action PostgreSQL verification follow-up — 2026-10-20

PR #131 (`643c1a6`) added an isolated PostgreSQL 18.6 backfill regression and
aligned the SQLAlchemy `create_all` lifecycle trigger/schema defaults with the
existing Alembic migration. PR #132 (`0c8c0ba`) extended that regression through
the real canonical worker-claim path: a legacy `approved` status and its
historical policy snapshot do not set `queued_at`, and the worker refuses to
claim the action until the canonical queue path has run. The focused PostgreSQL
backfill test plus SQLite legacy-backfill tests passed (**8 passed**) against a
fresh disposable database; the container was removed afterward.

This is synthetic local evidence only. No retained or production database was
read or changed. Historical policy snapshots still do not establish canonical
policy equivalence; production row reconciliation, an auditable equivalence
contract for every open action, and supported-client confirmation remain
required. Issue #117 therefore remains open and legacy routes must not be
retired. Hosted workflows again failed before any job step (`steps: []`), so
hosted CI remains unavailable rather than passed or code-failed.

## Dependency branch consolidation — 2026-10-20

Dependabot PRs #122–#125 were reviewed and their exact pins were integrated in
the inspection candidate: cffi 2.1.1, tzdata 2026.5 (Windows only),
Flask-Limiter 4.1.1, and Groq 1.7.0. PR #126 is redundant because psycopg2
2.9.13 is already pinned on inspection. The lock was regenerated with `uv pip
compile` from the runtime and test requirements for universal Python 3.12
compatibility; `limits` moved to 5.8.0 as required by Flask-Limiter 4.1.1.

The exact binary-only requirements/constraints install succeeded in an
isolated Python 3.12.13 Linux container. A broad dependency-sensitive suite
passed **350 tests** before lock regeneration, then **385 tests** with the
regenerated lock; seven additional deployment-config checks could not run
because this app-runtime container has no Docker, Node, or Git CLI. These are
environment limitations, not code passes. The exact current Dockerfile also
built successfully through its Python 3.12.15 `app-runtime` target, and an
offline import smoke loaded the runtime plus updated providers/drivers. The
temporary image was removed; no database migrations or PostgreSQL restore were
run. GitHub Actions fail every job before its first step and provide no logs,
so hosted CI remains unavailable. PRs #122–#126 are closed, their source heads
are preserved under `archive/2026-10-20/dependabot-pr-*` tags, and their remote
branches are deleted. Remote inventory now contains only `inspection` and
`main`, with no open PRs; `main` is unchanged.

## Inspection readiness update — 2026-10-20

The latest local candidate adds keyed assessment-source fingerprints to the
venture-scoped operational readiness snapshot, avoids storing raw answer text
as provenance, and prevents bootstrap from replacing owner-maintained or
legacy snapshots. Legacy readiness endpoints now return only founder-facing
summaries rather than serialized rule-engine diagnostics. Migration
`readiness_snapshot_provenance` follows `component_identity` and marks existing
rows owner-maintained because their provenance cannot be reconstructed.
Focused provenance, readiness authorization, privacy, model-boundary,
migration-head, and release-guard checks passed (**74 passed** across the six
files). A follow-up Python 3.12 backend run completed **6,296 passed, 74
skipped, and 42 subtests**; the three tests requiring Docker Compose inside the
runner then passed separately in an isolated runner with the Compose CLI
installed. Across the two runs, all **6,299 non-skipped backend tests** passed;
this was not one single-process aggregate. The run reported 177,617 warnings.
Frontend lint, tests (**698 passed**), and build passed earlier; generated
build output is not part of this working diff. Hosted CI, PostgreSQL
upgrade/restore, deployment, and founder acceptance remain unverified.

At readiness-update preparation, remote `inspection` was at
`6eef72b81a2f0f2c12ecc71aaf17867d53743e48`; `main` was at
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8` and was untouched. The latest
verified inspection head is `55ea36191b942ffc3ca1b81e42633de68b7cb30d`; main
is still unchanged. Issue #119 remains open pending review of the
provenance/preservation implementation and operational acceptance.

## Branch consolidation refresh — 2026-10-20

The remote repository now has exactly two branches: `inspection` and `main`.
PR #121 was retargeted from `main` to `inspection` and squash-merged as
`07f060d`; its only remaining diff clarified external-hosting and public-tunnel
policy. Its AGPL-3.0 license and community-health files were already present
on inspection in more complete forms. `main` remains at
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`; it was not changed. There are no
open pull requests.

PR #120 remains closed unmerged because it targeted `main`; its supported
Python 3.12/PostgreSQL runtime work was already represented on inspection.
The separate local, uncommitted Python 3.15 experiment remains preserved but
was not promoted: the release plan's binary-only dependency set supports the
Python 3.12 container, not that experiment. The PostgreSQL 16-to-18 guide and
volume preflight are already present on inspection. GitHub jobs for PR #121
were created but all failed before recording a step, with no logs; this is
unavailable hosted verification, not a test result. Its one-file documentation
diff passed local `git diff --check`.

## Readiness record boundaries — 2026-10-20

The Phase 1 profile and MVP readiness table have distinct owners, dimensions,
lifecycles, and consumers; they are not losslessly interchangeable records.
Phase 1's versioned `FounderReadinessProfile` remains canonical for assessment
results/history. The venture-scoped operational table is now named
`VentureReadinessSnapshot` in new code, with its old Python import retained as
a compatibility alias; the existing database records remain in place, while
legacy readiness endpoints now return allowlisted summaries. The
decision and inventory are in
[`ADR-20261020-readiness-record-boundaries.md`](adr/ADR-20261020-readiness-record-boundaries.md).
Issue #119 remains open. The current inspection candidate records a keyed
fingerprint of the source assessment without storing its answer text, tracks
the latest observed source, and preserves explicitly owner-edited and legacy
snapshots during bootstrap. No rows were migrated, merged, or deleted. Eight
focused model/routing/authorization
suites passed in a disposable Python 3.12.13 container (**80 passed**); the
owner-scoped MVP-readiness privacy-export test and model-boundary test also
passed (**2 passed**). The source was mounted read-only, package installation
was confined to container `/tmp`, and the test container had networking
disconnected. This is local Linux evidence, not exact Dockerfile, hosted CI,
PostgreSQL, or production acceptance; existing UTC-naive datetime deprecation
warnings remain.

## Meaningful Action Outcome reporting — 2026-10-20

Added an authenticated `/api/v1/metrics/platform-mao` aggregate report with a
fail-closed numeric owner allowlist (`MAO_REPORT_USER_IDS`). The activation
cohort follows the Business Plan's accepted-route/prepared-action intent by
requiring current aggregate-impact consent and explicit owner approval of a
Venture-State-derived action. The current observed numerator is intentionally
narrow: a non-mock SMTP execution with matching server-side `EmailSendLog` and
VOS `OutreachRecord` `SENT` receipts. The report does not trust client outcome
payloads, returns no founder identifiers, suppresses cohorts below five, and
keeps users without qualifying evidence in the unknown category. The 40%
business-plan target is reported as met only by the observed lower bound;
otherwise it remains indeterminate.

Focused Python verification passed **18 tests** across MAO reporting, operator
authorization, action authorization, and longitudinal outcomes; `git diff
--check` also passed. This is local test evidence only. No production owner ID
is configured, and SMTP acceptance is not proof that a recipient read or
responded. Manual and other-channel outcomes remain unmeasured, so issue #118
stays open and this is not full MAO or production acceptance.

Follow-up source check against the current Google Drive Business Plan KPI table
confirmed its activation event: the user accepts the route and prepares an
action. The metric response now states that exact definition and describes the
current owner-approved prepared action as its measurable proxy. The verified
numerator additionally requires the SMTP receipt and VOS outreach outcome to
match on action, owner, and an existing venture owned by that user. Regression
coverage rejects a receipt linked to a different venture. The report remains a
conservative platform-observed lower bound; unresolved response, other-channel,
production-owner, and field-acceptance gaps keep #118 open.

## Phase artifact gate alignment — 2026-10-19

The current business plan's §4.2 exit artifacts were compared with the
`PhaseGateEvaluator` and the persisted phase-state contract. The former gates
could mark Phases 5–7 complete based on the preceding phase's artifact, and
could label any completed Phase 7 as `SCALE`. The evaluator now associates
Phases 4–7 with their own expected artifacts, scopes those outputs to the
active venture, rejects invalidated latest outputs, and requires an approved
Phase 4 blueprint and reviewed Phase 6 environment. An explicit Phase 5 `NONE`
signal completes the recorded test but blocks Phase 6. Phase 7's explicit
decision now maps to `SCALE`, `PIVOT`, `PAUSE`, `STOP`, or `CONTINUE` rather than
inferring scale from completion alone. The canonical phase contract and the
real Phase 1–7 journey test were updated accordingly.

Read-only Docker verification on the exact working tree passed **74 focused
tests** covering the new artifact rules, invalidation and venture scoping,
fail-safe gates, journey regressions, and the real Phase 1–7 flow. Existing
`datetime.utcnow()` deprecation warnings remain; this is local test evidence,
not hosted CI, deployment or operator acceptance. The source business plan is
available in Google Drive; no unsupported knowledge-framework binding was
added for venture identity because the inspected source does not define an
evaluator mapping.

## Inspection branch, regression and hosted-runner status — 2026-10-19

The verified remote branch list contains exactly `inspection` and `main`;
the code under test on `inspection` was
`1d2d1de9ebcb4af38ad1a5d52e532d910a9bdf2a`, while the separate `main` remained
unchanged at `693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. There are no open
pull requests. The Changepreneurship branch policy remains that
reviewed work lands on `inspection`; promotion to `main` is a separate
co-founder-controlled step.

On the exact inspection source, the complete backend suite passed in a
read-only Python 3.12 Alpine container with the repository's locked runtime and
test requirements plus required CLI tools: **6,259 passed, 74 skipped, and 42
subtests passed**. The run used four pytest workers and took 1,561 seconds;
the pytest-benchmark plugin warned that benchmark timings are not reliable in
parallel, so this run is regression evidence, not performance evidence.
The limiter test-mode initialization fix is included in this run. Frontend
lint, 697 tests, and the production build, plus 27/27 isolated Playwright smoke
checks, passed on the preceding inspection commit `00514ec`; the later commit
changes only backend limiter test-mode initialization, not frontend or
production limiter behavior.

GitHub CI, Container images, and Dependency Licenses & SBOM for exact head
`1d2d1de9ebcb4af38ad1a5d52e532d910a9bdf2a` each failed before any job step was
recorded. The CI run has empty step lists and `gh run view --log-failed` returns
`log not found`. Hosted checks are therefore unavailable and unverified, not
evidence of an application failure or a passing result. This observation does
not identify the underlying account/runner cause.

The release remains in progress: the CEO-document audit and multiple product
issues remain open, as do hosted CI, PostgreSQL/retained-backup restore proof,
privacy/legal review, deployment, and independent operator/founder acceptance.

### Supported Python container and Phase 3 browser contract — 2026-10-19

The backend Docker build had been pinned to Python 3.15.0 while its locked
binary-only runtime dependency set did not contain compatible wheels (including
`pydantic-core` and `brotli`). The runtime image and its wheel-builder stage now
use the project's supported Python 3.12.15 Alpine image, pinned by digest, with
the existing `constraints-py312.txt`; the obsolete Python 3.15 constraint file
was removed. The complete locked runtime wheel set built successfully under
`--only-binary=:all:`. README, compliance fixture expectations, and dependency
lock tests now describe that one supported container runtime.

Added a focused `run-e2e.ps1 -Suite phase3` selector and an API-to-venture-profile
browser contract assertion. The isolated Docker E2E run passed, including the
Phase 3 verdict display, and the script removed its uniquely named containers,
network, volumes, and locally built images. `git diff --check` passed. These
checks do not replace the full test matrix or the unavailable hosted CI checks.

## Runtime, access and billing integrity — 2026-10-19

The current local candidate repairs a duplicate Flask blueprint registration
that prevented application startup, and aligns the project-resource endpoint
with its documented fail-closed boundary: only an explicitly configured
immutable user ID can read an existing privately mounted catalogue. No live ID
or catalogue was added, so the endpoint remains closed by default. CI,
compliance and container-scan workflows now include `inspection`; container
publication remains explicitly limited to `main`.

The exact-usage model and service now match the already-present exact-value
migrations. Credit estimation, account/ledger values, signed approval quotes,
monthly totals, settlement and reversal receipts preserve exact decimal values
and serialize founder-facing amounts consistently. The retired 1.75x quote
retains its historical whole-credit settlement behavior. A stale migration-head
guard and missing numeric-balance test helper were also corrected.

Local verification on Python 3.12: full backend suite **6,256 passed, 75
skipped, 42 subtests passed**; focused resource/billing/AI-failure suites also
passed; `git diff --check` passed. The skipped tests and existing UTC-naive
datetime deprecations remain visible; this local run is not hosted CI, live
PostgreSQL/operator acceptance, deployment proof or production approval.

The broader release remains in progress: component-level evidence and
knowledge coverage, source completeness, privacy/legal approvals, intended
deployment and immutable owner-ID verification, retained-backup restore,
hosted CI, and independent operator and founder acceptance are still open.
The Phase 7/8 terminology and routing decision was resolved on 2026-10-19; see
the phase-model decision record below. This increment does not mark the product
production-ready or authorize promotion to `main`.

## Seven-phase journey and post-journey operations — resolved 2026-10-19

The current business plan and the older platform questionnaire were reconciled
against the implemented journey. There are **seven sequential core phases**;
the Venture Operating System / Personalized Business Operations is a continuing
post-journey layer, not Phase 8. Founder profile, experience, self-report and
generated assessments do not skip core phases. Phase gates determine access;
when upstream evidence or assumptions invalidate downstream work, the earliest
affected phase becomes actionable, downstream phases remain blocked, and prior
answers/artifacts are retained and marked stale for review. Routine operations
do not reopen the core journey unless a relevant gate or assumption is
invalidated.

The business plan's §4.2.1 is the canonical source. The older platform
questionnaire's stale “Phase 8” labels were replaced with post-journey wording;
readback confirmed no “Phase 8” labels remain. In the repository, phase access
is fail-closed against live venture gates, adaptive profile routing returns no
phase skips, and the post-journey decision service is separate from seven-phase
completion. A disposable Docker test run passed **51 focused tests** covering
phase access/gates, no-skipping policy and post-journey decisions. This resolves
GitHub issue #106's acceptance criteria for source alignment, UI/navigation,
backend gates and completion semantics. Hosted CI and full independent
acceptance remain separate release gates.

## AI-output and benchmark-consent safeguards — verified 2026-10-19

The previously open S1 issues #25–#27 were checked against current code and
closed with test evidence. AI guardrails reject flagged provider output before
it is cached or returned, and recheck cached insights. The live
`POST /api/ai/insights-report` route has regression cases for fabricated-fact
and legal-advice-shaped outputs. `AIBoundaryPolicy` gates fresh and cached
reports and fails closed when evaluation is unavailable. Benchmark cohorts
accept contributions only when the append-only consent log has active
`BENCHMARK_SHARING` consent; grant/revoke controls are available in consent
settings, and missing/unreadable/revoked consent denies contribution.

Focused disposable-container verification passed **128 tests** across the AI
guardrail, benchmark-consent and insights-provider suites. This is local
regression evidence, not hosted CI or legal/privacy approval; those remain open.

## Consent gates and high-consequence actions — verified 2026-10-19

S1 issues #28 and #29 were also verified and closed. Live outreach execution
fails closed unless `EXTERNAL_OUTREACH` consent is active. Sensitive AI context
is protected before context reads by `SENSITIVE_DATA` consent checks, with
rechecks at sensitive endpoints/dispatch. High-consequence actions require an
owner-scoped confirmation bound to the action fingerprint and disclosure
version; the Action Center provides the corresponding confirmation modal.
Targeted disposable-container verification passed **29 backend tests** across
consent/context, live dispatch and commitment gates; the focused frontend
commitment/safety suite passed **4 tests**. This does not substitute for
hosted CI or legal/privacy approval.

## Branch and contribution governance — snapshot 2026-10-19, refreshed 2026-10-20

S0 issues #15, #17 and #18 are complete: the PR template and contribution
policy are present, and the remote branch inventory contains only `inspection`
and `main` with no open PRs. Issues #23 and #24 are complete: the contribution
guide now defines test-quality expectations, and the PR template asks what
failure each test would catch and whether a proposed system duplicates an
existing one. The older S0-01 request to create `develop` is
superseded by the current policy: work is consolidated on `inspection`, and
only Nicolai may promote reviewed work to `main`. This is a policy, not an
enforced control: GitHub reports HTTP 403 for the branch-protection and
ruleset endpoints under the current repository plan. The 2026-10-19 snapshot
incorrectly stated Nicolai had `permission: none`; a live collaborator check on
2026-10-20 confirmed `@nikolaops` has `maintain` permission. Robert chose to
keep the repository private and use a documented manual promotion gate; no
plan, visibility, or access changes were made. Issue #14 remains open because
the manual gate is not technically enforceable. Issue #16 remains open:
CODEOWNERS rules are present and cover sensitive code plus governance files,
but review-request behavior has not been verified in a test PR, and CODEOWNERS
does not block direct pushes.

## Regulated exports and Phase 6 document drafts — verified 2026-10-19

Issue #30 is complete: one canonical regulated-domain `ProfessionalReviewService`
is used by readiness and export checks; the MVP action-requirement module has a
distinct name. HTML/PDF export denies regulated ventures until professional
review is cleared and fails closed if the detector is unavailable. The focused
current-checkout selection passed **195 tests** across export, status, policy
and owner-scoped review contracts. No reviewer approval is fabricated; the
export gate remains closed until an accountable qualified review is recorded.

Issues #31 and #66 are complete. The selected resolution was to build the
already-promised Phase 6 pitch deck, financial overview and SOP as structured,
source-linked founder-review drafts, not a new venture-composition engine.
They project existing Phase 6 answers and computed Phase 4 financial values;
they do not derive numeric forecasts from narrative text. Drafts are
owner-scoped, persisted and marked stale when relevant inputs change. The
current focused generation/workspace tests passed **5 tests**.

## Inspection-only branch consolidation — 2026-10-19

The requested branch set was consolidated through squash merges into
`inspection`; the public screenshot's PRs #109–#112 and the runtime/access/
billing increment in PR #114 are merged there. PR #114's hosted jobs did not
start because GitHub reported failed recent account payments or an exceeded
Actions spending limit. Its exact candidate passed the full local backend suite
before merge. The branch-protection/ruleset API remains unavailable for this
private repository, so a merge is not evidence of enforced branch protection.

`main` was not changed: it remains at
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. PR #115, which targeted `main`,
was closed without merging after confirming its governance files were already
present on inspection in stronger forms. There are now no open pull requests.
Only Nicolai promotes reviewed `inspection` work to `main`.

## Billing backlog reconciliation — 2026-10-19

Issues #42 and #45 are complete for the currently live metered provider path:
Insights first returns a user-/prompt-/model-bound signed maximum-cost quote,
does not charge or dispatch before approval, checks the configured per-action
spending cap, and presents a manual alternative. Focused backend policy,
consent, and cost-approval checks passed **43 tests**; the frontend approval
contract test passed **1 test**. Issue #41 remains open: legacy consensus
endpoints are retired and phase summaries are deterministic, but real outbound
action metering still needs an explicit action-pricing and consent policy.
No new fee was invented or enabled.

Issue #47 is complete: owners can set or clear a bounded monthly credit cap in
Billing, and charges that exceed it fail without a partial debit. Backend cap
and ledger checks passed **38 tests** in a disposable Python 3.12 Alpine
container; frontend cap checks passed **3 tests**. Issue #49 is complete: both
readiness and routing use `capacity_thresholds.py`; the regression was included
in the **6,259-test** full backend run on the current source commit.

Subscription entitlements are retired; legacy subscription rows remain only
for account-erasure safety and historical financial retention. See
[`ADR-20261019-subscription-tier-retirement.md`](adr/ADR-20261019-subscription-tier-retirement.md).
Issues #43 and #44 are superseded by the owner-approved business plan, read
from Drive on 2026-10-19 (document updated 2026-10-17): one 2.5x attributable
token-cost formula for founders and institutions, no institutional discount
or feature packages, and optional prepaid wallet budgets rather than tiered
access. Preserve the custom wallet top-up; do not introduce discounts or named
tiers without a new explicit commercial decision. The exact-head hosted CI and
release limitations above are unchanged. Source: [Changepreneurship Business
Plan, §§1.3 and 8.1–8.4](https://docs.google.com/document/d/11IDYXsJEbr3uaI7Mmz6pYQop78KOH9JnDmhc3M0uZ50/edit).

## Legacy founder archetype retirement — 2026-10-19

Issue #39 is complete for the dead UI/scoring-engine scope. The old
`UserDashboard` and client archetype calculator are absent; the unregistered,
unused backend personalized-recommendation pipeline has now also been removed.
Historical founder profile values remain available only through the owner's
existing export-compatible profile endpoint; they are not used for current
phase access, readiness, or routing. A regression confirms archived values
remain exportable and the retired recommendation URL is not registered. The
versioned retirement of those historical fields from the export/API contract
remains a separate future decision. See
[`ADR-20261019-legacy-entrepreneur-profile-export.md`](adr/ADR-20261019-legacy-entrepreneur-profile-export.md).

## Public website language continuity — 2026-10-15

The landing page provides a visible EN/NL language switch and localized page
copy. The selection is saved in the existing `cp_locale` preference; the
account modal reads and changes that same app-wide locale, so it opens in the
language currently selected on the page rather than resetting to English.
Focused Chromium acceptance against the local Vite app passes **2/2** for both
starting languages, switch behavior, modal copy, and reload persistence. This
does not substitute for a broader translation-quality review.

## Source-bound evaluator integrity — 2026-10-15

The private Brain's application map was checked against the documented concept
catalogue and the 44 registered venture components. Four stale or unsupported
bindings were corrected: planning now uses the actual `milestone` and `goal`
concept IDs; external-relationship impact review is an explicit supported
scope for responsible business conduct; and general quality direction,
improvement and oversight no longer inherit assurance/control concepts. The
quality-assurance and quality-control concepts bind only when their matching
review area is active. A contract regression now rejects any application map
entry whose concept is absent, whose component is unregistered, or whose
documented scope excludes that component.

The industry-specialist evaluator now selects the source-documented human-rights
concept only when a founder explicitly mentions “human rights” in the sector,
activity or specialist-question text. It remains an internal source binding;
generic industry questions do not activate it, and the evaluator does not infer
a rights-holder, legal duty, safety status or impact. The founder-facing route
continues to require responsible specialist review and current authoritative
sources.

The current map contains **177 valid application bindings across 41 of 44
components**, with **zero invalid bindings**; the 223-concept catalogue remains
unchanged. `founder_readiness`, `purpose_mission_vision`, and `venture_identity`
have no source-specific knowledge bindings. They remain deliberate coverage
gaps until a defensible concept-to-evaluator relationship is identified; this
audit did not add generic or decorative mappings. The focused backend selection
passes **65/65** across binding contracts, industry and ethics review, quality,
external relationships, initiative planning, knowledge and
architecture-service/API persistence. It emits 2,406 SQLAlchemy `datetime.utcnow()`
deprecation warnings; they did not fail the tests.
The full frontend unit suite passes **632/632**, and full ESLint passes on this
checkout. No production build was run: the working tree contains pre-existing
deletions of tracked `dist` assets, and regenerating that tree would overwrite
that user state.

This establishes local mapping integrity and those specific evaluation paths,
not full knowledge coverage, production readiness, PostgreSQL acceptance,
hosted CI, deployment or independent founder/operator acceptance.

## Behavioural decision context reaches an initiative review — 2026-10-15

The initiative component now checks its existing priority-rationale and
capacity-assumption inputs together. When either is absent from an active
dependencies/capacity section, the founder receives one plain-language prompt
to record them. The private Brain binds the source-scoped bounded-decision
concept to that check; the response does not expose concept IDs or framework
terms and does not diagnose a person, rank work or allocate resources. The
implementation adds no form fields. The concept is based on Simon's bounded
decision-process account ([1955 paper in the Carnegie Mellon archive](https://digitalcollections.library.cmu.edu/node/48694)); this is descriptive
context, not a universal model of founders.

The focused planning, behavioural-knowledge and architecture-service tests pass
**33/33** in isolated Python 3.12.13. The frontend's Dutch next-action mapping
passes **2/2** focused Node tests and targeted ESLint exits successfully. This
proves the local evaluator, private binding, founder-facing prompt,
English/Dutch presentation and response boundary for this path only. It does
not prove decision quality or user outcomes, full component/framework coverage,
PostgreSQL, hosted CI, deployment or operator acceptance.

## Repository state checked — 2026-10-15

GitHub `main` is `340b256490c57aa8fbbb17781ccfda9b57acd616`. PR #77 was merged
on 2026-08-20 at `179b90b2f3805a8f420b118f78bff624b371edad`; older notes below
that call it draft/unmerged are historical snapshots, not the live PR state.
The local checkout is detached at `9344cfdeba972fe16908ac1c779d7556637bb0ad`
and has extensive uncommitted/untracked work. It is not a clean release
candidate, and no claim is made that this working tree is in `main`.

The only repository-policy row classified Partial in the 116-phase baseline
is live `main` protection. GitHub returned HTTP 403 with the explicit message
“Upgrade to GitHub Pro or make this repository public to enable this feature”
for both branch protection and rulesets. GitHub's official documentation
confirms the plan/visibility boundary for [protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)
and [rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets).
The repository is private; this task did not authorize changing its visibility
or purchasing/upgrading a plan, so that gate remains open. Other production,
provider, payment, PostgreSQL recovery, and independent-user acceptance gates
listed in this plan also remain distinct from local implementation.

## Industry context and specialist routing — implemented locally, 2026-10-14

The formerly generic-only `industry_modules` component now has a bilingual
register and review path for sector, geography, activities, specialist
questions, source references, accountable roles and follow-up. Reported reviews
require dated observations and current linked evidence. The Brain can connect
these records to legal-compliance and risk components, but no sector rulebook,
regulatory determination, safety assessment, legal advice or operating
authorization is supplied. The 4 focused industry tests and the combined
industry/legal/ethics selection pass **16/16**. The architecture now has
**44 component-specific evaluation paths across 44 components**; its knowledge
layer remains at **193 documented concepts across 213/2,454 index rows**.
**2,241 rows remain index-only**. See
[the industry-review boundary](VENTURE_INDUSTRY_SPECIALIST_REVIEW.md).
The full frontend suite passes **629/629**, ESLint passes, and a temporary
production build transformed **2,243 modules**. The 571.21 kB main
chunk warning remains.
PostgreSQL, hosted CI, deployment, real-API browser behavior and specialist or
operator acceptance remain open.

## Business-plan status and market-source refresh — 2026-10-14

Re-read the existing Google business plan and its linked native financial
spreadsheet through the connected Drive source. Four stale plan passages were
updated in place using the current local audit, with a required-revision write
and successful paragraph-level readback. The executive and Section 10.1 counts
now reflect **44/44 component-specific paths**, **193 documented concepts**
across **213/2,454 index rows**, **2,241 index-only rows**, and current local
frontend evidence (**629/629**, ESLint pass, 2,243-module temporary build). The
latest complete backend aggregate still predates industry specialist routing;
the current focused industry/legal/ethics selection passes **16/16**. This is
not a claim of full-framework or production acceptance.

The business-plan market paragraph now distinguishes the provisional 2024 CBS
figures from the EU-wide Eurostat 2024 counts and dates each source to its latest
official publication: [CBS business demography, table 85200ENG](https://www.cbs.nl/en-gb/figures/detail/85200ENG)
and [Eurostat business-demography release of 1 October 2026](https://ec.europa.eu/eurostat/web/products-eurostat-news/w/ddn-20261001-2).
The competitor passage records a 14 October 2026 USD price snapshot from
[LivePlan](https://www.liveplan.com/pricing) and explicitly says the public
[Upmetrics pricing page](https://upmetrics.co/pricing) did not expose a reliable
numerical price in this review. Vendor claims remain observations, not product
tests or quotes.

The live financial workbook's headline calculations remain consistent with the
plan; the existing eight tabs and seven charts remain present, and the plan's
financial-model link points back to that workbook. Both files retain
anyone-with-link reader access with link discovery disabled. No model inputs
were changed and no private financial values were copied into this public
repository. The model and business-plan identities were not changed. The older
document was not deleted again. Native PostgreSQL, hosted CI, deployment,
authenticated browser/API and operator acceptance remain open.

The existing Google business plan was then updated in place using its returned
revision ID as a required-write guard, and the changed executive-status and
Section 10.1 paragraphs were read back. They now reflect the **177/41/44**
source-binding audit, the explicit-input human-rights routing limit, the
**65/65** focused backend result and the separate **2/2** landing-language
browser test. Document identity and anyone-with-link reader permissions were
rechecked and unchanged. Financial formulas and values were not edited; this
was a product-status alignment, not a full plan, research, formula or rendered-
layout audit.

## People, environment and intended impact — implemented locally, 2026-10-14

The bilingual `ethics_impact_sustainability` component captures possible or
reported effects, affected groups, missing perspectives, response/safeguards,
intended outcomes and follow-up. Plans remain separate from dated, explained
reports with current linked evidence. The review does not assess human rights,
establish consent/representation, certify suppliers, calculate impact or
verify positive outcomes. Five focused backend tests pass; the combined
ethics/legal/scaling/physical-footprint/ownership selection passes **30/30**.
At this ethics/impact checkpoint, source coverage was **44 component-specific
evaluation paths across 43/44 components**, with **193 concepts across
213/2,454 source-index rows**; industry modules were still generic-only then.
The later industry increment above supersedes this status. See
[the component boundary](VENTURE_ETHICS_IMPACT.md). PostgreSQL, hosted CI,
deployment, interactive real-API browser behavior and affected-person/operator
acceptance remain open. The full frontend suite passes **625/625**, ESLint
passes, and the temporary production build transformed **2,235 modules**; the
existing 571.20 kB chunk warning remains.

## Legal and regulatory question register — implemented locally, 2026-10-14

The bilingual `legal_compliance` register captures possible obligations,
founder-declared applicability, activity/jurisdiction scope, official source,
planned response, accountable role and review date. Plans are separate from
reported obligations/reviews, which require dated observations, a finding,
explanation and current linked evidence. The Brain does not determine legal
applicability, verify compliance, authorize permits, submit filings or provide
legal advice. Five focused backend tests pass, and the combined legal,
scaling/lifecycle, physical-footprint and ownership selection passes **24/24**.
The full frontend suite passed **621/621** at that checkpoint. Local coverage
then was **43 component-specific evaluation paths across 42/44 components**,
and **193 documented concepts across 213/2,454 source-index rows**; ethics/
impact and industry modules were generic-only then. Later increments above
supersede that status. See
[the component boundary](VENTURE_LEGAL_COMPLIANCE.md). PostgreSQL, hosted CI,
deployment, interactive real-API browser behavior and qualified legal/operator
acceptance remain open.

## Scaling, lifecycle and transition choices — implemented locally, 2026-10-14

The previously generic-only component now provides a bilingual progressive
register for founder-chosen growth, maintenance, adaptation, pivot, pause,
recovery, transfer/succession, wind-down or closure. It records the founder's
own description of phase and keeps plans separate from dated reports with
current evidence. The internal knowledge overlay maps ten exact concepts to
verified primary/research sources; only concepts selected by the review are
bound to the Brain, with no growth scoring, stage assignment, forecast,
recommendation, authorization, execution or outcome verification.

Six focused backend tests pass in a combined 18-test selection with physical
footprint and ownership; 24 focused frontend tests pass and targeted ESLint
passes. At this scaling-component checkpoint, source coverage stood at 42
component-specific evaluation paths across 41/44 components and 190
individually documented concepts across 210/2,454 index rows. At that point,
three components were generic-only and 2,244 rows were index-only; the newer
legal and ethics increments above supersede these counts.
Interactive browser/API, PostgreSQL, hosted CI, deployment and operator
acceptance are not established. See
[the component boundary](VENTURE_SCALING_LIFECYCLE.md).

## Verification update — 2026-10-14

The private knowledge overlay now source-checks nine concepts from the previously
undocumented negotiation discipline and routes them as internal context to
relationship, commercial, supply, ownership and governance components. Current
coverage is **202 documented concepts across 222 exact rows**, leaving **2,232
index-only rows**. The focused knowledge selection passed **13 tests**. This is
reference-context coverage, not evidence that these frameworks changed an
end-user decision; that evaluator integration remains open. See the
[negotiation scope and source limits](VENTURE_NEGOTIATION_KNOWLEDGE.md).

The landing page is bilingual with a visible EN/NL switch. A targeted Chromium
run against the local preview (`127.0.0.1:5184`) passed **13/13** landing tests,
including persisted locale, the registration modal following the selected
locale, keyboard focus, and 320–1536px layouts. The full frontend suite passed
**593/593**, ESLint passed, and a production build transformed **2,161 modules**
to a temporary directory. The existing **571.20 kB** main-chunk warning remains.
The Browser plugin was unavailable; Playwright was used. This is local evidence,
not deployment or hosted acceptance.

For backend verification, an isolated Python 3.12.13 environment was created
outside the repository and `pip check` passed. A run of the previously affected
knowledge, architecture, relation, goal, quality, strategy and advantage
modules passed **470 tests** (22,073 existing SQLAlchemy deprecation warnings).
The direct Werkzeug pin now matches the supported constraints file at 3.1.9,
and the dependency-lock test guards that equality.
The preceding whole-suite run completed with **5,899 passed, 75 skipped, 1
failed, and 42 subtests passed** in 3,394.56 seconds. Its single failure was
the SQLite independent-connection assessment race: after a transient snapshot
lock, the retry path did not check whether the competing transaction had
committed before inserting again. The race was reproduced in isolation, fixed
by releasing the snapshot, bounded backoff and retrieving the winning row, and
verified by the race test plus the assessment-hardening module (**15 passed**).
That earlier failure is superseded by the later complete run recorded in the
2026-10-14 continuation below. Docker did not respond to the read-only
availability check, so native PostgreSQL and isolated application E2E
acceptance remain open.
The pnpm wrapper declined to replace the existing `node_modules` without a
TTY; frontend checks used already-installed local Node binaries and did not
replace that directory.

The latest full backend run, after updating the stale knowledge-catalogue
expectations, passes **5,964 tests, skips 75, reports 42 subtests, and has 0
failures** in **3,915.38 seconds**. The focused set covering the formerly
failing test modules passes **138 tests/subtests**. The aggregate catalog counts
are asserted centrally; component-specific tests now verify their own exact
bindings rather than repeating outdated global totals. One component-scope test
also now checks the six documented physical-footprint concepts that are
correctly bound only to that component. The full run emitted **174,884 existing
SQLAlchemy datetime deprecation warnings**. This is local suite evidence using
the isolated Python 3.12 environment, not native PostgreSQL, hosted CI,
deployment, or production-account acceptance.

## Venture identity and working boundary — implemented locally, 2026-10-14

The `venture_identity` component now gives the Brain a founder-described
working identity, intended outcome/beneficiaries, included and excluded scope,
and optional geographic/operating context and sources. It flags multiple
candidate records for deliberate human resolution rather than merging or
ranking them. This is not legal-entity or registration verification, a public
claim, or launch authorization. The scoped review leaves `applied_concepts`
empty until an exact source-backed knowledge mapping is established.

Five focused backend tests were added for the public register contract,
progressive boundary review, candidate ambiguity, malformed/private fields, and
versioned API save/catalogue reload. They passed in the isolated Python 3.12.13
environment as part of the 470-test affected-module regression selection above.
This does not establish native PostgreSQL, hosted CI, deployment or operator
acceptance.

## Purpose and direction register — implemented locally, 2026-10-14

The `purpose_mission_vision` component now stores a founder-described purpose,
intended change, beneficiaries, future direction, time horizon, guiding
principles and deliberate trade-offs. The English/Dutch Builder groups the
questions progressively and explains that the next step is to turn the chosen
direction into goals. This uses the existing architecture dependency on
`goals_outcomes`; it does not compare free text, grade mission quality, verify
benefits or impact, or authorize launch. Framework language remains behind the
Brain.

Five focused backend tests pass: the public schema and goal dependency, the
presence-only review, partial drafts, malformed/private field rejection, and a
versioned save/catalogue reload. Full frontend ESLint passes. The frontend test
suite passes **593/593**, including its loading-boundary and module-isolation
checks. ESLint passes and a temporary-directory production build transformed
**2,167 modules**; the pre-existing 571.20 kB shared-chunk warning remains.
The focused backend selection (purpose/direction, identity and discovery)
passed **96 tests** after adding build capacity. This focused increment is local
only; it does not close the all-components goal or the broader full-backend,
PostgreSQL, hosted CI, deployment and operator acceptance gates.

## Build capacity and support — implemented locally, 2026-10-14

The `founder_readiness` component is presented as **Build capacity and
support**. It records venture-scoped work, available time/skills/resources,
practical constraints, capability gaps and useful support, with optional
conditions and evidence. The Brain flags missing context without scoring a
person or team, verifying availability, reserving resources or authorizing a
launch. The UI warns against adding unnecessary medical, psychological or
other sensitive personal details.

Five focused backend tests cover the schema and venture-identity dependency,
presence-only review, partial drafts, strict field bounds and versioned
save/catalogue reload. The combined focused selection passes 96 backend tests.
The full frontend suite, ESLint and temporary production build pass as recorded
above. Full-backend, PostgreSQL, hosted CI, deployment and operator acceptance
remain open.

## Stakeholder groups and reported engagement — implemented locally, 2026-10-14

`stakeholder_system` now provides a progressive, group-level register for
potential effects, participation planning, separately dated and sourced
reported input, and accountable review/follow-up. Plans are not represented as
completed engagement; an evidence link does not establish consent,
representativeness, support or legitimacy. The English/Dutch editor keeps the
framework vocabulary internal and does not create person-level dossiers or
contact anyone. See the current architecture and ethics/impact audits.

Five focused backend regression tests were added. The touched Python modules
pass syntax compilation under the available Python 3.11 runtime, but this host
has neither the repository's supported Python 3.12 runtime nor pytest and
Flask-SQLAlchemy, so those backend tests could not run. The stakeholder draft
tests pass **2/2**; the full frontend suite passes **584 tests**, and full
ESLint passes. The production build previously completed for this source
increment (2,157 modules; the existing 571.20 kB main-chunk warning remains).
No component-specific live API/browser acceptance, hosted CI or release/operator
acceptance is established by these checks.

## Initiative, dependency and benefit review — implemented locally, 2026-10-14

The `planning_projects_change` component adds five progressive founder-facing
groups and 24 practical prompts. The Brain privately connects initiative
purpose, scope/outputs, dependencies/capacity, adoption and benefit follow-up.
Planned work, reported status, output hand-off and later benefit observation are
distinct states. Hand-off/closure requires a dated report, scoped evidence and
a post-handoff benefit owner; it never proves benefit. The component does not
create tasks, allocate resources, execute work, approve or fund an initiative,
authorize launch, measure outcomes or independently verify benefit. See the
[component contract](VENTURE_PLANNING_PROJECTS_CHANGE.md).

Eight individually source-checked concepts now map exact MBA index rows to the
component, using three PMI publications as bounded internal guidance. The
framework vocabulary remains private. The focused regression module passes **8
tests**; Python syntax compilation passes. Full backend, native PostgreSQL,
frontend/browser, hosted CI, deployment and operator acceptance were not rerun
for this increment and remain release gates.

## Innovation and intellectual property — implemented locally, 2026-10-13

Component 33 adds a bilingual five-area founder flow across **22 high-level
planning topics**. Innovation direction, collaboration, disclosure and
commercialisation questions connect to scoped evidence and existing component
links without asking founders to complete an IP framework. Five source-checked
exact-index concepts guide the Brain internally. WIPO's SME checklist is
explicitly treated as non-exhaustive guidance and not legal advice; the product
determines no rights, ownership, patentability, clearance or compliance and
executes no filing or commercial action. Text is not DLP-scanned, so the UI
warning cannot guarantee confidential material will not be entered. See the
[innovation and IP contract](VENTURE_IP_INNOVATION.md).

## Cross-border market context — implemented locally, 2026-10-13

The internal knowledge layer now contains eight individually source-checked
records for foreign market entry, exporting, export-credit country risk, global
supply chains, tariffs, trade barriers, EU dual-use export controls and EU
sanctions. Each record links exact index rows to relevant venture components;
these frameworks remain hidden from founders and do not become an advice or
clearance engine. Sources are explicitly jurisdiction-limited and dated; the
records do not recommend countries, quote current duties, screen sanctions,
classify goods, determine licences or provide legal/customs advice. See the
[international-market scope and source boundaries](VENTURE_INTERNATIONAL_MARKETS.md).

## Ethics, impact and responsible business — implemented locally, 2026-10-13

Six exact concepts from the 77-row ethics, responsibility and sustainability
family now have source-checked private context: corporate social responsibility,
human rights, stakeholder theory, responsible sourcing, sustainable supply
chains and impact measurement. The OECD/UN material is treated as a guide to
questions and review boundaries, not as a universal legal rule, verification of
stakeholder testimony, supplier certification or proof of positive impact. See
the [ethics and impact contract](VENTURE_ETHICS_IMPACT.md).

## Macroeconomic context — implemented locally, 2026-10-13

Eight concepts now have source-checked internal context: GDP, nominal and real
GDP, inflation, CPI, monetary policy, policy rate and exchange rate. They map
to venture components without exposing an economics framework to founders.
The sources are scope-limited (including U.S. BEA/BLS/Federal Reserve measures
and ECB reference-rate guidance); no current figures, economic forecast,
venture-demand estimate, lending quote or transaction rate is generated. The
remaining concepts in the family stay explicitly index-only. See the
[macroeconomic scope and source boundaries](VENTURE_MACROECONOMICS.md).

The Builder's history and connection summaries now label the stored confidence
field as a recorded, non-evidence-rated value in English and Dutch. This is
clarification only: it does not calculate confidence or change the underlying
manual field; evidence-based confidence and independent review remain open.

Knowledge coverage is now **159 individually documented concepts across 179
of 2,454 index rows**, leaving **2,275 index-only rows**. The combined
disposable Python 3.12 regression selection passed **273 tests and 33
subtests** across architecture, IP, data/knowledge, component coverage, typed relations and
all knowledge test modules (7,022 existing SQLAlchemy `datetime.utcnow()`
deprecation warnings); after the final output-preservation and typed-relation
review changes, a focused architecture/coverage/financial/relations selection
passed **180 tests** (6,675 existing timestamp deprecation warnings). The
international-market knowledge tranche then passed the complete knowledge
test modules: **108 tests and 33 subtests** (808 existing timestamp deprecation
warnings), including exact index identity, bounded source scope and internal
component routing. The
expanded knowledge-plus-goal regression selection now passes **154 tests and
33 subtests** (4,383 existing timestamp deprecation warnings), covering the
ethics/impact additions, exact family-row mapping, private context routing and
the changed total-coverage invariants. This remains a selected local regression,
not the full backend or release gate. After the final OHCHR source-link update,
the focused ethics/impact module passed **3 tests**.
Latest verification in this continuation: the full frontend Node test command
passed **582 tests**; the full ESLint CLI passed; and an isolated production
build transformed **2,157 modules** successfully. The existing 571.20 kB
main-chunk warning remains. The `pnpm` wrapper refused to remove the existing
`node_modules` directory without an interactive terminal, so it was not purged;
tests, lint and build were run directly against the installed local binaries.
Browser/API acceptance for this increment, the full backend suite, hosted CI,
independent source review and release/operator acceptance remain open.

## External relationships — implemented locally, 2026-10-14

The new `external_relationships` component keeps organization/institution
relationships distinct from affected stakeholder groups and supply-chain cases.
It captures purpose, scope, reported contributions, arrangement summaries,
boundaries, dependencies, possible adverse impacts, review and transition, with
five scoped evidence areas and existing component-relation links. Its internal
relational-view concept is tied to three exact “Strategic alliance” index rows.
The UI is available in English and Dutch. Proposed/selected counterparties and
planned arrangements are not reported-active agreements. The evaluator does
not infer legal validity, verify a partner, establish mutual benefit or authorize
contact, funding, access or delivery. See
[the component source and scope note](VENTURE_EXTERNAL_RELATIONSHIPS.md).

The focused external-relationship frontend tests and full frontend suite passed
(587 tests total); full ESLint passed, and an isolated production build
transformed 2,157 modules successfully, with the existing 571.20 kB main-chunk
warning. Python syntax compilation and import of the source catalogue passed,
confirming 159 documented concepts and 179 exact index rows. Focused backend
tests were added but could not run: pytest and Flask-SQLAlchemy are not
installed in the available Python 3.11 environment. Live API, hosted CI,
deployment, independent source review and release/operator acceptance remain
open.

## Governance and decisions — implemented locally, 2026-10-14

The `governance_decisions` register links role-based questions to internal,
source-backed concepts for governance design, decision rights and startup
governance. Six progressive sections keep plans distinct from dated,
source-scoped reports; a decision record is separate from later implementation
observations. The register connects to existing venture components and
provides English/Dutch end-user copy. It does not grant authority, assess legal
compliance or validity, prescribe a board, verify effectiveness or claim that a
decision was executed. See [the governance scope note](VENTURE_GOVERNANCE_DECISIONS.md).

After this overlay, source coverage is **162 documented concepts and 182 exact
index rows of 2,454**, leaving 2,272 explicitly index-only. Python compilation,
knowledge-catalog import and governance schema checks passed. The focused
backend test could not run because pytest is not installed; importing the full
evaluation service is also blocked because Flask-SQLAlchemy is unavailable.
Hosted API, database, authentication, CI, deployment, independent source review
and release/operator acceptance remain open.

## Local rendered smoke check — 2026-10-13

The Browser plugin/skill is not available in this session, so the repository's
installed Playwright runtime was used against the exact local preview host,
`http://127.0.0.1:5184/`. The Vite server was started locally because the
previously open preview URL refused the connection. At 1280×900 and 390×844,
the public landing page returned HTTP 200, rendered meaningful content without
horizontal overflow, and produced no browser console errors or page exceptions.
The venture-map control updates its live explanation; the primary CTA opens the
registration dialog without submitting it. At mobile width the dialog traps and
restores focus, Escape closes it, body scrolling is locked, and the dialog can
scroll to its language and return controls. The public document-centre route
shows its login gate and no catalogue without authentication. The public landing
now has a visible EN/NL language switch; both complete copy sets render, the
document language and persisted app preference update together, and the
registration dialog follows the selected language. At 390px, the header and
language switch fit without horizontal overflow. No real account, customer
data, or external action was used. Screenshots were inspected from the task's
temporary directory and were not written into the repository.
The committed Playwright landing suite now includes a regression for language
preference persistence through reload and Dutch registration-modal copy; its
isolated local run passed **1/1**.

An earlier full backend run on 2026-10-14 completed with **5,868 passed, zero
failed, 75 skipped, and 42 subtests passed**. That result is historical and is
superseded for current-candidate status by the latest rerun summarized above;
the assessment race was fixed afterward and its 15-test module passes, but no
new full-suite run has verified that final patch. The 75 skips remain release
gaps rather than passing database coverage. Native PostgreSQL, external CI,
browser/deployment checks and operator acceptance remain open.

The private resource-catalogue URL validator now rejects deeply encoded values
that do not stabilize within eight decoding rounds. A regression was added for
an invitation path hidden behind nine encoding layers. The source function was
syntax-compiled and directly exercised: an allowed Google Docs URL passed, while
plain and deeply encoded invitation paths were rejected. The pytest API suite
could not run in this Windows session because neither available Python runtime
has pytest/Flask installed; Docker remains unavailable after its earlier stall.
This targeted source check is not a substitute for the backend API suite.

The component update and typed-relation paths now preserve prior analysis and
founder-authored output when decision inputs or connections change, mark the
analysis `needs_review`, and report changed field names without copying their
values into the review notice. Recomposition clears the marker. The founder UI
surfaces the warning in both supported languages. This is a freshness
safeguard, not the complete decision/evidence contract: substantive evidence verification,
uncertainty calibration and the all-component cross-effect model remain open.
The cash-planning persistence assertion now follows that same contract: an
input edit retains the exact previous result and founder note, removes the
standalone calculated-metrics cache, and exposes `needs_review` with the
changed input name. Generic component updates ignore caller-supplied derived
results while unrelated founder-authored outputs remain writable; the economic
model explicitly rejects forged scenario outputs, and foundation review claims
remain protected. The focused economic-register and race checks pass; after
the latest rejection fix, the complete backend suite passed **5,868 tests**
with zero failures (75 skipped). PostgreSQL, hosted CI and production
acceptance remain unverified.

## Dependency CI remediation — 2026-10-13

GitHub CI run [38373158856](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/38373158856)
for Dependabot PR #101 exposed two high frontend advisories, pinned Python
packages below current security fixes, and E2E image pins that no longer matched
the Alpine repository. The local candidate now pins `nanoid` 3.3.18 and
`source-map-js` 1.2.2; its production lockfile audit reports no known
vulnerabilities. Python constraints now pin pip 26.2.1, pypdf 6.19.0,
urllib3 2.8.0 and Werkzeug 3.1.9; strict `pip-audit --no-deps` reports no
known vulnerabilities, and `pip check` reports no broken requirements. The
frontend E2E image's exact Alpine revisions were refreshed to the compatible
versions listed by the failed CI build. The lockfile was regenerated and
validated with repository-pinned pnpm 10.4.1. These are local checks only: the
changes have not been pushed and GitHub CI has not been rerun. After the latest
stale-analysis and economic-output rejection fixes, the complete disposable
Python 3.12 backend suite passed **5,868 tests with zero failures and 75
skipped**. Hosted CI and native-PostgreSQL coverage remain outstanding.

The current Drive business plan's Section 10.1 was updated with these local
results and the remaining acceptance gates, then read back successfully. The
legacy document ID supplied in the earlier plan-refresh request currently
returns Drive `404 Not Found`; no deletion was performed or claimed in this
continuation.

## Data, information, records and knowledge — implemented locally, 2026-09-23

Component 32 adds a bilingual, progressive founder workflow across **24 topics
in five groups**: purpose/boundaries, ownership/stewardship, meaning/structure,
quality/traceability and lifecycle/review. The workflow has no data upload or
tabular-data fields; arbitrary free text is not DLP-scanned, so the warning is
not a guarantee against entering sensitive contents. Reports are dated and
separately sourced per group; existing component links do not transfer evidence
or access rights. See the
[data and knowledge contract](VENTURE_DATA_KNOWLEDGE.md).

Eight source-checked exact-index concepts now guide internal Brain questions.
The UK government material is identified as public-sector guidance rather than
universal law or a founder-facing framework assignment. The flow does not
inspect data, assess privacy/security compliance, score quality, determine
legal ownership or execute access/retention actions.

The focused disposable Python 3.12 selections passed **12 tests** for the data
register and discovery, and **10 tests** for evaluator, component-coverage and
relation integration (139 deselected); the latter selection overlaps the
former. The full pure-knowledge selection passed **105 tests and 33 subtests**.
The frontend suite passed **577 tests**, ESLint passed, and Vite built **2,145
modules** to isolated temporary output. The existing **571.20 kB** main-chunk
warning remains. These are local checks, not browser/API acceptance, hosted CI,
independent source review or release/operator acceptance; those gates remain
open.

## Technology, systems and architecture — implemented locally, 2026-09-23

Component 31 adds a bilingual, progressive founder flow for **23 topics in five
groups**: purpose and scope; design and dependencies; information and
integration; delivery and operation; and review and connections. Plans,
reported observations, dates and scoped evidence remain distinct. The Brain
uses source-bound systems-integration, IT-governance and technical-debt concepts
internally; founders are asked about venture decisions rather than framework
homework. See [the technology architecture contract](VENTURE_TECHNOLOGY_ARCHITECTURE.md).

This is not an architecture or security assessment, certification, vendor
approval, access change, infrastructure configuration, release action or
reliability guarantee. The editor explicitly excludes credentials,
vulnerability details, confidential contracts and personal data. No provider
was accessed or changed.

At introduction, knowledge coverage was **115 individually documented
concepts across 133 of 2,454 index rows**, leaving **2,321 index-only rows**;
the later data and knowledge increment updates these counts above. The focused
disposable Python 3.12 regression selection passed **336 backend tests** across
the new component, its neighboring registers, discovery, architecture services,
coverage, relations and history/version contracts. It emitted 16,369 existing
SQLAlchemy UTC timestamp deprecation warnings. Python syntax compilation also
passed. The frontend suite passed **573 tests**, ESLint passed, and Vite built
2,133 modules to isolated temporary output. The existing 571.20 kB main-chunk
warning remains. Full backend, browser/API acceptance, hosted CI, independent
source review and release/operator acceptance remain open.

## Capabilities, resources and assets — implemented locally, 2026-09-23

Component 30 adds a progressive founder flow for **24 topics in five groups**:
capability needs, resource access, assets and use constraints, gaps/options, and
review. Plans remain distinct from dated reports, and every group has its own
evidence references. Existing component connections are selectable but are not
created, approved or treated as proof. Framework names stay inside the Brain;
the founder sees the venture decision and evidence questions. See the
[component boundary](VENTURE_CAPABILITIES_ASSETS.md).

Three new exact-index concepts and two already source-checked strategy concepts
are bound to the executed paths. Coverage is now **112 individually documented
concepts across 130 of 2,454 rows**, leaving **2,324 index-only rows**. The three
additional concepts were checked against Barney's publisher abstract, the Wiley
abstract for Teece, Pisano and Shuen, and the OECD's public report; source limits
are recorded in the component document. No equation, asset value, readiness
score, legal ownership, procurement or access decision is calculated.

The dependency-complete disposable Python 3.12 selection passed **129 backend
tests and 9 subtests** across capabilities/assets, organisation, quality,
discovery, architecture and knowledge tests (99.08 seconds). It produced 9,188
existing SQLAlchemy deprecation warnings. The full frontend suite passed **569
tests**. ESLint passed and Vite built 2,121 modules to isolated
`outputs/capabilities-assets-build-verified`; the existing 571.20 kB main-chunk
warning remains. Browser/API user-flow acceptance, the full backend suite,
hosted CI and release/operator acceptance remain open. No personal or live
provider data was accessed, and no dependency was installed outside the
disposable container.

## Organisation, people and culture — implemented locally, 2026-09-23

Component 29 now exposes all 26 original topics in five progressive
organisation-level groups. The Brain binds six internal source-checked concepts
to organisation structure, workforce planning, engagement, psychological
safety and aggregate analytics; frameworks remain hidden from founders. The
screen warns against entering personal or sensitive HR details. The evaluator
does not classify employment relationships, assess individuals, calculate
workforce metrics or execute HR actions. See
[`VENTURE_ORGANISATION_PEOPLE.md`](VENTURE_ORGANISATION_PEOPLE.md).

At the time of that increment, the source overlay covered **109 unique concepts
across 127 of 2,454 index rows**, leaving **2,327 index-only rows**. Counts were recalculated from
the source data. Python syntax compilation, exact source-index binding/count
checks and evaluator smoke tests pass. The full frontend suite passed **568
tests**, ESLint passed, and Vite's production build completed in isolated output
at `outputs/organisation-people-build`; the existing 571.20 kB main-chunk warning
remains. A dependency-complete, disposable Python 3.12 test container passed
**122 backend tests and 9 subtests** across the component, discovery, quality,
architecture and knowledge selections (130.33 seconds); 9,011 existing
SQLAlchemy deprecation warnings remain. The container was removed after the
run, with no global or repository dependency installation. Full backend,
browser/API acceptance and hosted CI remain open.

This is local implementation evidence only; it does not establish worker-status
compliance, legal/HR approval, hosted CI, privacy certification or production
readiness. No personal HR data or live provider was accessed.

## Supply chain, procurement and partner delivery — locally verified, 2026-09-23

The current increment completes original component 27 and all 22 distinct
topics in the [supply-chain contract](VENTURE_SUPPLY_CHAIN.md). One relationship
or delivery case keeps supplier selection, terms, onboarding, delivery,
recipient acceptance, exit, disruption, recovery, ethical claims, performance
and risk as separate reports. Each report has its own evidence references;
context evidence is not inherited. The founder-facing editor groups the detailed
questions progressively in English and Dutch. Nothing places an order, signs
terms, pays, changes inventory or account access, activates fallback or grants
certification.

Four exact index identities have concise source-checked definitions and private,
executed-branch bindings. Knowledge coverage is now **101 unique concepts across
118 of 2,454 index rows**, leaving **2,336 index-only rows**. The two public IBM
overviews are dated 2026-09-22 in the source register. Raw index identities and
neighboring index-only concepts remain unchanged. No supplier count, concentration
ratio, resilience score or numeric inventory calculation is inferred.

The focused supported Python 3.12 backend run passed **10 supply-chain API/service
tests**, including chronology, acceptance/recovery ordering, and the exact
1,000-occurrence and per-scope source-reference limits; `pip check` found no
broken requirements. The full frontend unit suite passed **564 tests**, ESLint
passed, and Vite's production build completed. A Chromium run against the
temporary local API and SQLite database passed **2/2** real persistence/browser
cases at **390px and 1440px**, including reload, English/Dutch presentation,
contract-only source linkage and non-execution flags. Screenshots and run artifacts
are outside the repo in `outputs/supply-chain-review-20260923`.

This moves the current local schema coverage to **22 specific / 22 generic
components**. These are scoped local checks—not hosted CI, live supplier
integration, production deployment, legal review, independent evidence
verification or full-architecture acceptance. Original component 28, quality
management, the remaining assignment and release/operator gates remain open.

## Quality and consistency — locally verified, 2026-09-23

The quality component now covers all **20 original topics** in a staged,
English/Dutch founder experience. Its server-side review keeps plans, reported
observations and scoped sources distinct; the two source-checked internal
concepts (assurance and control) remain implementation guidance rather than
founder framework homework. Existing component connections now load for quality
records, and the UI uses plain-language labels for those links and detailed
fields. See the [quality contract](VENTURE_QUALITY_MANAGEMENT.md). It does not
certify quality, confirm conformity, calculate quality scores, conduct audits,
or approve release.

Knowledge coverage is now **103 individually documented concepts across 120 of
2,454 index rows**, leaving **2,334 index-only rows**. The focused supported
Python 3.12 selection passed **476 tests and 33 subtests** across quality,
supply-chain, operations and relevant knowledge modules. The frontend suite
passed **566 tests**, ESLint passed, and the Vite production build transformed
2,097 modules. The build still reports the existing 571.20 kB main-app chunk
warning. After the final quality-connection response fix, the focused quality,
discovery and architecture set passed a further **106 tests**; the broader 476
selection preceded that narrow final service change.

The isolated local Chromium flow passed **2/2** save/reload and scoped-source
cases at **390px and 1440px**, including successful quality-component
connection loading, English/Dutch labels, no horizontal overflow and
non-certification/release flags. Browser-plugin UI access was unavailable, so
Playwright was used. Screenshots and generated build output are retained in
`outputs/quality-management-review-20260923/` as local QA evidence.

These are selected local checks, not the full backend suite, hosted CI, live
provider or Google Drive verification, PostgreSQL/deployment acceptance,
independent source validation, security review or founder acceptance. The
remaining architecture and umbrella assignment stay in progress.

## Operations and delivery — locally verified, 2026-09-20

## Operations and delivery — locally verified, 2026-09-20

The current increment addresses original component 26 and all 21 distinct
topics in [the operations/delivery contract](VENTURE_OPERATIONS_DELIVERY.md).
Operational arrangements and scoped delivery cases retain independent resource,
delivery, recipient-acceptance, maintenance, control and improvement reports.
Optional bounded calculations distinguish planned demand/capacity from reported
output per positive work hour. No scheduling, reservation, fulfilment or inventory
operation is executed by these descriptions or calculations.

Four exact-index definitions and private executed-branch scopes were added:
capacity, capacity planning, demand planning and the labor-output-rate subset
of productivity. Current coverage is **97 unique concepts across 114 of 2,454
index rows**, leaving **2,340 index-only rows**. Raw index identities and content
are unchanged; adjacent production-planning, scheduling and inventory entries
are not marked implemented by association. The current schema has **21 specific
/ 23 generic components**; schema presence is not completed acceptance.

Root observed the expected missing-module failure before implementing the new
knowledge overlay. After fixing one incorrect neighboring-index test identity,
**75 pure knowledge tests passed in 1.073s** on local Python 3.14. The backend
owner separately reports a supported Python 3.12 initial selection of **eight
tests plus twelve subtests passed in 3.51s**, following three feature failures
before implementation. These overlapping preliminary checks are not final API,
browser or release acceptance.

The supported Python 3.12 targeted gate subsequently passed **366 tests plus
12 subtests in 82.23s**, with 10,130 warnings and no failures/errors/skips.
This includes malformed quantities, an independent integer arithmetic oracle,
separate observation states, source/version conflicts, preserved legacy records,
cross-owner rejection, private binding scope and seeded no-side-effects checks.
Exploratory results are retained separately and are not additive coverage.

Review identified three calculation premises missing from the public projection:
demand basis, planning assumptions and reported finding. The final exact
46-key projection includes them; removing diagnostics cannot turn missing
premises or a contradictory finding into a trusted calculated result. An
independent host Python-to-Node check accepted 1,785 actual projections and
rejected 7,140 forged execution flags, plus targeted missing-premise/ratio
mutations. This is not a substitute for the supported API gate.

Root's final frontend run passed **558 tests in 2.446s**, plus ESLint. The
external production build transformed 2,069 modules in 7.22s. The strict emitted
graph check accepts **12 primary/recovery pairs, 73 retry-module identities and
55 shared singleton identities**. The main-app 571.20 kB warning remains; these
checks are not a loading-speed benchmark.

The focused compiled Chromium check passed **two cases in 48.152s**, with no
skips, unexpected or flaky results, at 390/1440px against the isolated real API.
It covers all 87 schema fields / 21 topics, EN/NL copy, partial drafts,
independent reported states, exact metrics and zero branches, atomic source409
recovery and malformed/forged response rejection. Screenshots show the six
initial scope controls and separate planned/observed calculations without
horizontal overflow. Existing platform state is unchanged by these workflows.
Regular Playwright was used because the Browser plugin was not available.

The dedicated development API was refreshed through its normal startup after
confirming `postgres-e2e/changepreneurship_e2e`, test-helper mode and matching
`component_identity` database/image migration heads. No production service or
database was reset. The user-facing 5184 server is retained; an isolated compiled
preview on 5185 was used for acceptance and has now been stopped. The original
5184 process and isolated 5190 API remain available.

The full compiled browser regression passed **69 cases in 658.516s**, with zero
skips, unexpected or flaky cases and no runner errors. It includes the two new
operations cases and the module-loading, evidence, history/version, financial
and existing component workflows; focused counts are not additive. All 486
captured frontend, helper and browser-test files remained byte-identical through
the gate. Final compiled Dutch-mobile and desktop-metrics screenshots were
inspected; no relevant app console errors or horizontal overflow were observed.

The final supported Python 3.12 **48-module selection passed 3,501 tests plus
30 subtests in 1,087.90s**, with zero failures/errors/skips. Its 149,210 warnings
remain technical debt, not a clean warning-free result. This is a scoped
cross-component regression, not the complete backend suite or a performance
benchmark. It includes all 361 operations feature cases and five new knowledge
cases; the targeted runs above overlap and are not additional unique coverage.

One operations test file received 17 extra cases after the initial 432-file
snapshot but before test collection. The broad XML contains those cases,
including the independent arithmetic oracle. All application source was unchanged;
the corrected 432-file snapshot remained byte-identical through completion.
No application or frontend changes followed the final compiled build/gate.
Evidence is outside Git in
`outputs/operations-backend-20260920` and `outputs/operations-review-20260920`.

Nothing in the operations increment is committed, published or deployed. The full
44-component / 13-foundation assignment, the remaining semantic knowledge,
business-plan alignment and independent release/operator obligations remain
open. The private business-plan readiness proposal was refreshed, not applied;
the trusted-read bridge limitation remains. The dated supply-chain section above
supersedes the earlier prepared-only status; earlier verification sections below
describe their own snapshots.

## Value streams, processes and workflows — locally verified, 2026-09-20

The previous Builder-loading increment completed its frozen local regression
gate. The next bounded increment implements original component 25 and its eighteen distinct
topics. See [the value-stream/process contract](VENTURE_VALUE_STREAMS.md).
This does not complete the following operations/delivery component or the full
44-component / 13-foundation assignment.

Three exact-index, source-scoped knowledge definitions are now documented:
process mapping, SIPOC and process ownership. Coverage is **93 unique concepts
across 110 of 2,454 index rows**, with **2,344 index-only rows**. The SIPOC
reference is explicitly marked public-abstract-only; no full job aid or process
classification catalogue was read into the model. Private application bindings
are limited to this component and require explicit executed evaluator branches.

Root first ran the new knowledge test before its module existed and observed the
expected missing-module failure. After implementation, **five new tests passed
in 0.057s**, followed by **74 pure knowledge/index tests in 0.778s** using local
Python 3.14. This is pure-data validation, not the supported Python 3.12 API
gate. Exact global coverage assertions were updated without weakening scope or
identity checks. The current candidate contains **20 specific / 24 generic
components**. The local acceptance evidence below does not establish production
readiness or completion of the remaining components and knowledge library.

The initial supported Python 3.12 targeted selection passed 280 tests plus nine
subtests. A strengthened regression then exposed historical top-level cached
result fields surviving a fresh review. Value streams now publishes only the
fresh allowlisted evaluation while preserving raw owner notes and history. Its
two strengthened cached-output/no-effects cases passed in 3.05s. Earlier red
and interrupted-run evidence is retained rather than overwritten.

Root's final frontend check passed **537 tests in 2.720s** and ESLint. The final
audited build transforms 2,058 modules in 7.05s. Its unchanged strict emitted
graph checker accepts eleven primary/recovery pairs, 68 retry module identities
and 55 shared singleton identities. The earlier graph failure was a shared lazy
CSS shim; moving the unchanged stylesheet to the stable Builder shell removes
that shared failed dependency. The main-app 571.20 kB warning remains.

The compiled focused browser gate passed **two cases in 37.7s** at 390/1440px,
against the real isolated API and synthetic accounts. It covers all 93 fields,
18 original topics, save/reload, partial records, independent reported states,
atomic source-version conflicts and malformed/forged response rejection. These
cases overlap the broader gate and must not be added as unique coverage.

The isolated QA server initially served the old four-field schema because its
Gunicorn config preloaded the app; replacing workers alone retained the master
copy. Its normal local restart was performed only after verifying the dedicated
QA database and matching migration head. Startup's read-only Stripe identity
check found zero applicable purchases. Authenticated direct/proxied checks then
confirmed the 93-field schema. No production service or user database was reset.

The final compiled browser regression passed **67 cases in 594.874s**, with
zero skipped, unexpected or flaky cases and no runner errors. It includes the
two focused value-stream cases, nine module-loading/recovery cases and the
existing venture flows. The final compiled mobile document and desktop
automation screenshots were inspected; no overflow or relevant console errors
were observed. SHA-256 comparisons found all 415 frozen frontend/helper files
unchanged after that gate. Regular Playwright was used because the Browser
plugin was not available.

The 46-module supported-Python 3.12 selection finished with **3,134 passed,
18 passed subtests and one failure in 1,035.15s**, with 139,080 warnings and no
errors/skips. Its only failure was an older financial-index test still expecting
the three newly documented exact process IDs to be index-only. The correction
exempts only those three exact IDs, not their names or other process concepts;
the dedicated process tests verify their positive content and broader index-only
boundaries. Independent review confirmed the correction retains all existing
financial definition/formula/source and other index-only assertions.

The final overlapping **19-module knowledge/process selection passed 368 tests
plus 18 subtests in 70.49s**, with 9,865 warnings and no failures/errors/skips.
Its first launcher attempt collected no tests because of a path prefix error;
that non-pass is retained separately from the corrected `-v2` run. These counts
are not additive and do not represent a single fully-green 46-module rerun.
Only the expectation test changed after the broad run: the other 428 frozen
backend source/test files remained identical. No application or frontend changes
followed the compiled browser gate. Deprecation warnings remain technical debt;
parallel test execution does not establish benchmark performance.

The private business-plan readiness proposal was refreshed but remains unapplied
under the existing trusted-read bridge limitation. Next is original component 26,
operations/delivery; the complete 44-component / 13-foundation scope and separate
release/operator obligations remain open. Evidence is outside Git in
`outputs/value-streams-backend-20260920`, `outputs/value-streams-frontend-20260920`
and `outputs/value-streams-review-20260920`. Nothing has been committed, pushed,
deployed, sent to providers or written into the live business plan.

## Builder loading and bounded recovery — locally verified, 2026-09-20

The growing Builder has been split into seven per-kind discovery modules, a
remaining nine-kind lazy legacy group, and separate goals/foundations modules.
Analysis drafts and saved versions stay in the Builder owner. The source-picker
extraction preserved its complete existing component body and safeguards. This
changes existing feature loading, not the **19 specific / 25 generic** component
coverage or **90 concepts / 107 documented index rows**.

The first split built successfully, but real compiled Chromium fault injection
found that retrying a failed native import reused the cached failure. Four of six
cases failed in `loading-v2-results.json`; the two delayed-switch cases passed.
The preceding exploratory six failures were a test expectation error: the
authenticated shell already performs one venture-state refresh. That exact
startup request is now counted separately, and no other mutation is allowed.

A fixed build-time alternate module namespace now provides one explicit recovery
attempt, including separate URLs for the feature's lazy dependency closure.
React, contexts, API clients and resource caches remain shared. No page reload,
browser draft persistence, eval/blob imports or arbitrary runtime URLs were
introduced. Exhaustion remains a local error, with compose disabled and other
components still available. See [the loading contract](BUILDER_MODULE_LOADING.md)
for the limits, including component-local drafts after render crashes.

The corrected six-case network/switch gate passed in 14.8s. Root then ran **511
frontend tests in 2.068s**, ESLint clean, and built **2,049 modules in 6.58s** into
the external `build-verified`. The Builder chunk is **80.95 kB**, versus 505.82 kB
before splitting. This individual-file change is not a total-transfer or speed
claim. The shared 571.20 kB warning remains; the threshold was not raised.

The expanded targeted browser gate passed **nine cases in 20.347s**, with no
skips, unexpected or flaky outcomes. It verifies primary-entry and shared-shell
network failures, true recovery using alternate URLs, bounded failure exhaustion,
render-error containment, draft preservation, blocked form submission, late A/B
resolution, cached revisits and retained foundations across tabs at 390/1440px.
The first 64-case broad run was deliberately stopped after 17 passes and two
competition test failures: its ancestor-enumeration helper ran before the newly
lazy editor attached after reload, so it never opened the containing section.
Thirteen specs now explicitly await attachment before enumerating those controls;
assertions and timeouts were not relaxed. A final schema guard also passes an
explicit null kind for generic components, rejecting unrelated review projections
without loading them. The focused final selection passed **12 cases in 53.7s**,
including both previously failing competition cases and the mismatched-review test.

The final frontend rerun passed **519 tests in 1.994s**, ESLint clean, and built
2,049 modules in **6.03s** into `build-final`. The additional eight tests exercise
the reusable emitted-graph checker. Its actual final-build check verifies all ten
primary/recovery pairs, 64 namespaced modules and 55 singleton identities, with
no eager recovery module or shared initially-lazy dependency.

The final compiled gate passed **65 cases in 479.223s**, with zero skipped,
unexpected or flaky cases and no runner errors. It ran against the final external
build at `http://127.0.0.1:5185`, using the isolated real API on port 5190 and
synthetic accounts. Chromium mobile/desktop interactions cover save/reload,
version conflicts, source review, draft preservation and controlled module
failures. Final recovery screenshots at 390/1440px were inspected. Regular
Playwright was used because the Browser plugin was not available.

The final Builder chunk is **80,958 bytes** (SHA-256
`645EB00934317CF06052F2B8D9CDCDCD7BCDA319207D4871C9D6E1D1EDD258F5`).
Its generic static JS closure including the main app is **699,831 raw / 217,661
gzip bytes**, versus 1,124,682 / 319,774 before this increment. After the main
app has loaded, Builder additions total **128,635 raw / 42,613 gzip bytes**.
Recovery-only assets total **444,658 raw / 128,673 gzip bytes** on disk; they
are absent from the normal eager path. This trades more emitted files for
bounded recovery and smaller initial Builder loading, not a smaller whole app
or measured latency improvement. The shared main-app chunk remains 571.20 kB.

At closure, SHA-256 comparisons found no changes in **665 frozen source/test
files: 230 backend, 406 frontend, five build/checker files and 24 browser specs**.
Backend source is unchanged from the customer-success verification; backend
tests were not rerun for this frontend-only increment. Git whitespace checking
passes; existing line-ending warnings and unrelated worktree changes remain.

Evidence is outside Git in `outputs/builder-modules-20260920`, including the
frontend logs, `focused-final-results.json`, `compiled-final-results.json`,
screenshots, `final-graph.json` and the external build manifest/module graph.
The independent `graph-audit.md/json` compares the earlier `build-verified`;
the final graph is a separately checked artifact, not the same build by claim.
The business-plan readiness proposal was refreshed outside Git but remains
unapplied because of the documented trusted-read bridge blocker. Nothing has
been committed, deployed or applied to Google. Component 25 remains next; its
read-only scope and three bounded source candidates are prepared outside Git.

## Customer onboarding, service and success — locally verified, 2026-09-20

Original component 24 has been upgraded from a generic form to a scoped
customer-care workflow. Its [contract](VENTURE_CUSTOMER_SUCCESS.md) retains all
25 original topics and separates a process, one customer relationship and a
reported service case. Platform onboarding, account privacy operations,
notifications, reminders and external execution remain separate systems.
There are now **19 component-specific workflows and 25 generic forms**.
These are scoped local implementations, not full architecture or production
acceptance. The remaining original requirements are still active.

The schema has six groups and 97 unique fields. The public
review separates ten declared states, twelve dates and twelve selected facts,
with two review indicators and seven fixed-false execution flags. Scoped
acceptance identifies whose acceptance, of what, against which criteria.

Three source-checked concepts have been added privately using their exact
commercial index identities: customer onboarding, customer success and customer
support. Current knowledge coverage is **90 documented concepts across 107 of
2,454 rows**, leaving **2,347 index-only rows**. No health-scoring, service-recovery
or retention framework is marked implemented by association. The source is
[Salesforce's customer-success guide](https://www.salesforce.com/small-business/what-is-customer-success/),
read on 20 September 2026; its performance claims were not adopted.

Initial root verification: the new knowledge module test first failed because
the module did not exist; after implementation **five tests passed in 0.064s**.
The 16-module pure knowledge/index selection passed **69 tests in 0.833s**.
The first supported Python 3.12 feature/knowledge gate passed **eight tests in
2.193s**, 89 warnings, after three missing-workflow red tests. Root and the
independent reviewer both identified an event-only activation gap: observations
or dates under unknown activation/adoption/issue states must activate their
domain context checks as well as their general source checks. The candidate
has this bounded correction, covered by the expanded final regression below.

The first persistent browser run passed **two cases in 34.892s**, no skips,
unexpected or flaky results, at 390px and 1440px. All 97 schema fields are
addressable; the 25 original topics save/reload, three record types remain
independent, and seven execution flags stay false. Source conflicts preserve
the draft and atomically retain inputs, result, version and history. Malformed
dependency refresh preserves selected references disabled until recovery.
The synthetic founder onboarding snapshot and notification/reminder lists were
unchanged. Those lists may be empty: the stronger backend no-effects gate must
also seed nonempty operational rows and spy on the relevant mutation paths.
Desktop entry and mobile privacy-review screenshots were inspected, with no
observed clipping or overlap. Browser plugin not available; ordinary Playwright
is the recorded fallback. This first run precedes the final candidate freeze.

The expanded backend selection first returned three failures and 237 passes in
87.87s: all three failures were stale sales-only assertions in the adapted
offering-retirement tests, not application failures. Those artifacts remain in
`targeted.*`. The corrected and strengthened `targeted-v2.*` run passed **273
tests in 103.777s**, 10,109 warnings, including 268 feature tests and five knowledge
tests. It seeds existing founder onboarding/risk/state, notifications/reminders,
credit/ledger, consent, connection and action rows and verifies full-row equality,
with guarded privacy, notification, support, state and execution entry points.

Independent review accepted **3,783 actual backend-to-frontend enum/date cases**
and **49 source/event variants**, and rejected **343 forged execution flags**.
All 97 fields have EN/NL labels and all 25 topics appear once. Seven event-only
context cases now cover activation, adoption, issue and renewal under unknown
states. These bounded probes overlap durable tests; do not add their counts to
the supported API suite.

Root final frontend passed **487 tests in 2.862s**, zero skips/failures; ESLint
is clean. Vite built **1,969 modules in 7.47s** outside Git. The Builder chunk is
now **505.34 kB**, newly above the 500 kB warning threshold; the shared 571.19 kB
chunk warning predates this increment. Bundle splitting and slow-connection
acceptance remain open, not fixed by a successful build. No tracked `dist`
was replaced. The candidate freezes 230 backend Python and 387 frontend JS/JSX/CSS
files. The final persistent gate passed **two tests in 39.902s**, no skips,
unexpected outcomes or flaky results, after restarting only the isolated backend
to load the frozen event-only fixes.

The initial compiled regression passed **37 cases in 375.255s**, but inspection
of its start screenshot exposed a real presentation gap: unknown default select
values automatically opened the optional acceptance group. Those old green
functional results do not prove the intended progressive disclosure. A bounded
frontend-only fix excludes unknown optional select defaults for customer success,
while meaningful saved text/dates/states still disclose their details. English
section titles now use explicit human labels. A new durable test uses actual
new-record defaults, and the browser now asserts the group closed and its
process-state control hidden before entering answers.

The post-fix frontend passed **488 tests in 2.220s**, ESLint clean; Vite built
**1,969 modules in 7.53s** into separate `build-verified`. Its Builder chunk is
505.82 kB; performance warnings remain. The post-fix persistent run passed
**two cases in 36.780s**, zero skips/unexpected/flaky results. The start screenshot
was re-inspected: six primary fields, optional acceptance group closed and clear
section headings. This supersedes the earlier frontend freeze; the 230 backend
files are unchanged. Four of 387 frontend files changed, including the new test.

The frozen 34-module Python 3.12 selection passed **1,898 tests plus nine
subtests in 932.41s**, with 76,196 warnings. Its XML contains 1,907 cases with
zero failures, errors or skips. This includes the overlapping 268 customer-care
feature tests and five knowledge tests; do not add targeted counts again.
After that gate, two test-only guards were added for `prepare_execution` and
`claim_for_worker`; the separately rerun seeded no-effects case passed in
1.84s (108 warnings). No application source changed for that follow-up.

The final compiled browser gate passed **55 cases in 501.368s**, with zero
skips, unexpected or flaky results. It covers all 23 current venture spec files,
including the post-fix customer-care flow, at mobile and desktop widths. Root
inspected the current desktop start and mobile privacy-review screenshots.
The 230 backend and 387 frontend source hashes were unchanged through closure.
Only the verified-build preview on port 5185 was stopped; the user's UI on
5184 and isolated API on 5190 both still returned HTTP 200 afterward.

Test configs and evidence are outside Git in
`outputs/customer-success-review-20260920` and
`outputs/customer-success-backend-20260920`, notably `compiled-verified-results.json`,
`frontend-verified-test.log`, `frontend-verified-build.log`, `verified.xml` and
`execution-guards.xml`. These are not full-backend, native-PostgreSQL, provider,
payment or independent end-user acceptance results.

Two read-only next-step handoffs are preserved in the review output:
`builder-bundle-followup.md` describes the growing eager Builder payload and a
draft-preserving module split; `next-value-streams-scope.md` maps original
component 25's 18 topics without absorbing component 26. Neither proposal is
already implemented, and its proposed external knowledge sources still need
direct verification. The Google-plan readiness proposal was refreshed locally
but remains unapplied because the supported structure-aware writer is blocked.
Nothing has been committed, published, deployed or applied to the Google plan.

## Sales and commercial operations — 2026-09-20

Original component 23 now has a register covering all 25 original topics;
see the [sales contract](VENTURE_SALES_OPERATIONS.md). The backend now exposes
six groups with 87 unique fields and a 51-key public review. A process and one
opportunity are explicitly different record types. Qualification, contact
conditions, price approval, discount approval, agreement, outcome and payment
remain independent declarations. Nothing is sent, signed, collected or queued.
There are now **18 component-specific workflows and 26 generic forms**; neither
these records nor a completed form establish full architecture acceptance.

Three private source-checked concepts use exact commercial index identities:
sales process, lead qualification and forecasting. Coverage is now **87
documented concepts across 104 of 2,454 rows**, with **2,350 index-only rows**.
Statistical forecasting, pipeline automation and qualification frameworks are
not silently implemented through a matching name.

Independent executable review found two gaps before the application freeze:
explicit commercial event dates must not follow their review date, and a process
record reporting an actual agreement/payment needs scope reconciliation even
when opportunity/outcome status stays unknown. Both bounded fixes are in the
candidate. Neither changes the entered facts nor interprets proposals as events.

### Sales verification

- The first three feature tests failed against the missing workflow in 2.41s.
  The initial supported Python 3.12 gate then passed **eight tests in 2.443s**,
  267 warnings: three feature tests plus five private-knowledge tests. This was
  before the two reviewer fixes. The strengthened supported gate passed **240
  tests in 78.78s**, 7,985 warnings, including 235 feature cases and five private
  knowledge tests. Three additional test-only regressions then strengthened the
  final 32-module adjacent gate. They cover both reversed approval windows and
  the component-version fence. That final Python 3.12 run passed **1,625 tests
  plus nine subtests in 741.71s**, with 66,087 warnings. Its XML records 1,634
  cases, zero failures, errors or skips. It includes 238 sales feature tests and
  five sales knowledge tests; the corrected goals coverage assertion also passed
  within this selection. These overlapping runs are not additive test totals.
- Root knowledge test first failed on its missing module, then passed **five
  tests in 0.079s**. The full 15-module pure knowledge/index selection passed
  **64 tests in 0.683s**. A preceding command used the wrong index-test module
  name and was corrected; it is not counted as a successful run.
- Root frontend: **467 tests in 2.170s**, zero failures/skips; ESLint clean.
  Vite built **1,966 modules in 5.94s** into the external `build-final` directory,
  without replacing tracked `dist`. The existing 571.19 kB shared-chunk warning
  remains. The final candidate freezes 229 backend Python files and 382 frontend
  JS/JSX/CSS files. All 611 hashes remained unchanged through the final compiled
  browser gate; no source files were missing or added during that frozen run.
- Final persistent browser gate: **two passed in 30.571s**, no unexpected
  outcomes, skips or retries. Both 390px and 1440px flows saved all schema fields,
  reloaded independent process/opportunity records and retained separate currency
  and approval reports. Withdrawal/expiry did not change fit, agreement or
  payment. Deliberate source conflicts left inputs, result, version and retained
  history unchanged while preserving the unsaved draft. Malformed dependency
  refresh retained the selected reference disabled until explicit recovery.
- An earlier exploratory browser run failed twice while the candidate was still
  being edited. The test did not reopen a nested connection group after reload;
  another failure timed out finding the title. Explicitly revealing those
  controls and rerunning against the frozen candidate passed both viewports.
  Earlier artifacts remain in `persistent-browser`; final evidence is separately
  stored in `persistent-final-browser` and `persistent-final-results.json`.
- The compiled same-origin preview returned HTTP 200 JSON at its `/api/health`
  before the fresh regression selection. It passed **35 cases in 325.344s**,
  zero unexpected outcomes/skips/retries/flaky results. Preview port 5185 targeted
  the isolated API through `CP_API_PROXY_TARGET=http://127.0.0.1:5190`; no CORS
  permission or application configuration was broadened.
  The verified temporary preview process was stopped afterward; existing UI
  port 5184 and API port 5190 both returned HTTP 200. The tested build's
  `VentureBuilderPage-D4iZJDCy.js` SHA-256 is
  `B94A55D271DEA676005B86529D15955AD41DD3E01B53968CE65AF465CCE06041`.
- Independent bounded diagnostics accepted **3,636 pairwise enum/date payloads**
  and **57 source/event cases**, and rejected **228 forged execution flags**.
  Ten exact reviewer-fix cases, all 25 topics mapped once among 87 unique fields,
  16 frontend sales tests and nine knowledge/index tests also passed. These
  overlap the durable test suites; they are not additional full API regressions.
- Desktop price/discount and mobile outcome/payment screenshots were inspected:
  separate definition lists are readable in three columns and one mobile column.
  Playwright fallback reason: **Browser plugin not available**. Shared server
  messages are not all localized; new EN/NL controls do not imply full translation.

Artifacts belong outside Git in `outputs/sales-review-20260920` and
`outputs/sales-backend-20260920`. The supported 32-module adjacent gate passed;
this is not the entire backend suite and its warnings remain unresolved. The full
component, foundation, knowledge, lifecycle, Google-document and release/operator
obligations remain open. No production, provider, payment or publishing claim
is made.

The next original component, customer success, remains unimplemented as a
component-specific workflow. Its 25-topic implementation boundary is recorded
outside Git in `outputs/sales-review-20260920/next-customer-success-scope.md`.
Descriptive customer onboarding, support and offboarding records must not invoke
the platform's real account onboarding, reminders, data export or deletion.

The canonical business plan was read directly through Google Drive again:
metadata, tab inventory and the relevant current-readiness paragraphs are
accessible. Sections 1.5 and 10.1 still describe older software coverage and tests.
A scoped replacement proposal is outside Git in
`outputs/plan-alignment-20260920/proposed-readiness-update.md`; it is **not applied**.
The required Google Docs trusted-read bridge still rejects the actual Windows
workspace as non-absolute, before its protected-structure read. No unsupported
writer, duplicate document, financial-model replacement or sharing change was
used. This is a document-writing limitation, not evidence that Drive content is
unreadable or that the remaining local software work is blocked.

## Channels, distribution and access — 2026-09-20

Original component 22 now has a channel-arrangement register covering all
20 original topics. See the [channel contract](VENTURE_CHANNELS_DISTRIBUTION.md).
English/Dutch questions begin with one route, audience, offer, purpose and
accountable party, then disclose partner, rights, handoff, availability, cost
and observation context. Rights and availability remain independent accounts;
withdrawn access does not silently rewrite reported availability or execute a
provider change. Ongoing routes may omit a planned end date.

Four source-checked private concepts add route, direct/intermediary responsibility
and conflict checks. Catalog coverage is **84 documented concepts across
101 of 2,454 rows**, with **2,353 index-only rows**. There are now **17
component-specific workflows and 27 generic forms**. Neither completeness of a
record nor catalog coverage establishes working distribution, accessibility
certification, legal permission or full architecture completion.

Independent review identified and closed an observation gap: explicit conflict
observation text or its date now requests dated, record-specific source context
even when conflict state remains unknown. Condition/response-only plans do not
become reported incidents. The review never infers or changes the conflict state.

A separate real-API regression exposed an inherited canonical-graph gap: a
fully documented retired offering could become current after explicit target
acknowledgment. Live attention now validates offering records and preserves
review attention for reported deprecating/retired stages. Dates alone do not
retire an active offering; malformed data stays attention-worthy. No source
state, history or outgoing graph relation is rewritten. The regression first
failed in **6.42s**, then passed in the strengthened 191-case gate below.

### Channels verification

- Root frontend: **451 tests passed in 2.131s**, zero failures/skips; ESLint
  clean. Vite 6.4.3 built **1,963 modules in 5.82s** into the external
  `outputs/channels-review-20260920/build-final`, without replacing tracked
  `dist`. The pre-existing 571.19 kB shared-chunk warning remains.
- Initial supported Python 3.12 gate: **8 passed in 2.34s**, 267 warnings,
  comprising three feature tests and five private-knowledge tests. Three feature
  tests first failed against the absent component. The initial gate is
  superseded by the strengthened checks below, not final acceptance.
- Strengthened supported Python 3.12 gate: **191 passed in 88.30s**, zero
  failures/errors/skips, 8,551 warnings. This comprises 186 channel feature
  cases and five knowledge tests, including the canonical retirement fix,
  strict malformed-state handling, live common-context and source changes,
  scoped references, and seeded no-effect comparisons.
- The 30-module adjacent gate finished with **1,381 passed plus nine subtests**
  and one failure in **665.24s** (57,834 warnings). Its only failure was an old
  global knowledge-count assertion in the goals test (80 rather than 84), after
  that test's actual binding/privacy checks passed. After correcting only that
  assertion, the complete goals, financial-knowledge and channels-knowledge
  modules passed separately: **63 tests in 23.011s**, zero failures/errors/skips,
  4,206 warnings. This is combined evidence, not a fresh all-green 30-module
  run. Both original `verified` and `verified-expectation-fixed` XML/logs remain.
- Root pure knowledge selection: **59 passed in 0.628s**. The new five-case
  knowledge module first failed on its missing implementation, then passed.
  Exact source identities and unrelated index-only concepts are preserved.
- Exploratory real-API browser: **2 passed in 27.548s**, no unexpected outcomes,
  skips or retries. Both 390px and 1440px flows saved all 20 topics and auxiliary
  fields, reloaded separate partial records, retained EUR plans/USD reported
  costs and kept availability unchanged after access withdrawal/expiry. A
  deliberate source conflict preserved the unsaved UI draft and left persisted
  inputs, version, result and complete retained history unchanged. Malformed
  dependency refreshes preserved selection until recovery. After the canonical
  retirement fix and source freeze, the final persistent run again passed
  **2 tests in 48.848s**, including backend readiness time, with no unexpected
  outcomes/skips/retries/flaky results. The final same-origin compiled gate,
  expanded to include offering and value-proposition flows, passed **33 tests
  in 306.760s**, with zero unexpected outcomes, skips, retries or flaky results.
- Two compiled-preview attempts were stopped after diagnostic failures, not
  counted as passing QA. The first temporary preview sent relative API requests
  to its default target and returned HTML; an absolute-API diagnostic build then
  encountered the test backend's cross-origin restriction. The final preview
  retains the original relative-API build and sets
  `CP_API_PROXY_TARGET=http://127.0.0.1:5190` when starting Vite preview. Its own
  `/api/health` returned HTTP 200 with `application/json` and `{"status":"ok"}`
  before the fresh suite. No application code, CORS permissions or security
  controls were changed to make the preview work. Earlier artifacts remain
  separate; final evidence is in `compiled-proxy-final-results.json`.
- Independent bounded diagnostics accepted **7,200 actual backend/frontend
  enum/date projections**, plus **30 evidence variants**, and rejected **90
  forged true execution flags**. These are diagnostics, not extra full API
  regression tests. Six explicit-conflict cases and twelve offering-lifecycle/
  malformed-input cases also passed independent bounded checks; graph evaluation
  stayed nonrecursive and did not rewrite source inputs. The supported adjacent
  gate and expectation-only correction are recorded separately above; the final
  compiled-browser gate is green.
- All **228 backend and 377 frontend source files** retained their frozen
  SHA-256 hashes through the final browser run. The tested relative-API build's
  `VentureBuilderPage-CCpTrv0g.js` hash is
  `3316BCC25FFC056251C455F3B6BB1B8B050E273E731D698F0F275A09A69BF3D0`.
  Desktop entry/review and mobile input/cost screenshots were inspected: scoped
  definition lists become a readable single column on mobile. Playwright was
  used because the optional Browser plugin/skill is unavailable. New bilingual
  controls do not imply that every shared server message is fully localized.
  The verified temporary preview was stopped afterward; website port 5184 and
  API port 5190 both returned HTTP 200. No other runtime was stopped.

No provider connection, distribution, publication, monitoring, contact, consent,
payment, commit, push or deployment was performed. Artifacts are outside Git in
`outputs/channels-review-20260920` and `outputs/channels-backend-20260920`.
The full component/foundation/knowledge/lifecycle scope and document/release/
operator gates remain open.

## Marketing and demand generation — 2026-09-20

Original component 21 now has an independent activity register covering all
22 original topics. See the [marketing contract](VENTURE_MARKETING_DEMAND.md).
The progressive English/Dutch form separates audience/objective, planned
activity, reported results/resources, contact context and review conditions.
Reported completion is not verified delivery; reported contact basis never
grants sending authority or changes platform consent. Planned budget and
reported spend remain separate text, with no inferred ratios or conversion.

The current source-backed catalog contains **80 documented concepts across
97 of 2,454 rows**, leaving **2,357 index-only rows**. There are now **16
component-specific workflows and 28 generic forms**. The new targeting and
marketing-attribution bindings are deliberately bounded checks, not complete
theory or executed provider integrations.

An explicit original-row selector prevents the marketing definition of
Attribution from overwriting its psychological and ethical homonyms. Selectors
reject unknown, mismatched, empty, duplicate and non-string identities.
Enrichment now requires original source rows: it cannot relabel a previously
enriched, excluded definition as index-only. Existing invalid-content tests
were updated to use raw originals so they still test their intended failure.

Independent review also closed two substantive gaps. Results before the planned
start and reported completion before the planned end now request reconciliation
without rejecting the draft or rewriting its dates. Missing common context in
brand or marketing now remains visible to acknowledged dependent components,
matching the existing economics safeguard. Contact restrictions/withdrawal/
expiry take review priority and do not erase recorded facts.

### Marketing verification

- Root frontend: **437 passed**, zero failures/skips, **1.994s**; ESLint clean.
  Vite 6.4.3 built **1,960 modules in 6.19s** into the external
  `outputs/marketing-review-20260920/build-final`. The existing 571.19 kB
  shared chunk warning remains. No tracked `dist` replacement.
- Supported Python 3.12 initial gate: **11 tests plus nine subtests passed**,
  **3.35s**, 267 warnings. The expanded, pre-final-fix gate passed **161 tests
  plus nine subtests**, **37.14s**, 5,816 warnings. Its XML reports 170 entries
  including those subtests; these are not 170 ordinary pytest test functions.
  The 13 late timing/common-context regressions also passed in **9.029s**.
  The final strengthened gate passed **1,001 tests plus nine subtests** across
  **26 modules in 271.777s**, with zero failures/errors/skips and **35,706
  warnings**. Its 1,010 XML entries include the nine subtests. This final gate
  supersedes the overlapping diagnostic runs for the frozen candidate; it does
  not represent the entire repository test inventory or production acceptance.
- Root Python 3.14 pure knowledge run: **54 passed in 0.661s**. Independent
  inspection additionally checked 1,440 backend/frontend state/date combinations,
  12 timing cases, eight common-context cases and all 22 topic mappings. These
  are bounded diagnostics, not additional full API regression tests.
- Final persistent browser: **2 passed in 27.725s**. The frozen compiled-artifact
  adjacent browser gate passed **27 tests in 207.894s**. Both runs had zero
  unexpected outcomes, skips, retries or flaky tests.
  The marketing flows preserve all 22 topics, raw legacy values, independent
  partial records, source-version conflicts and malformed dependency refreshes.
  They also preserve reported completion during timing review, expired/withdrawn
  contact declarations, EUR planned budget versus USD reported spend and all
  three false execution flags. No external/publishing/payment/execution/AI
  request was attempted in the guarded flows.
- Screenshots of desktop/mobile entry, review, contact and budget sections were
  inspected. The new review has a scoped heading/definition-list hierarchy;
  it is not a new card-based dashboard. Regular Playwright is used because the
  optional Browser plugin/skill is unavailable. Localized new labels do not
  establish complete localization of every shared server message.
- All **227 backend source files and 372 frontend source files** retained their
  pre-browser SHA-256 hashes. The built `VentureBuilderPage-C-Cfwn6k.js` hash is
  `4F2CE56BCD41E8656A63834470E9B4125EEC98AD6F98B8B033B22A61C372B9ED`.
  The verified temporary preview on port 5185 was stopped after browser QA;
  existing website port 5184 and API port 5190 both returned HTTP 200 afterward.
  Repository-wide `git diff --check` passed (line-ending notices only).

Artifacts are outside Git in `outputs/marketing-review-20260920` and
`outputs/marketing-backend-20260920`. No campaign, outreach, consent grant,
advertising spend, provider call, commit, push, branch removal or deployment
was performed by this increment. The full remaining component/foundation/
knowledge/lifecycle scope and document/release/operator gates remain open.
The next original component is channels, distribution and access (20 topics);
its source-inspected implementation handoff is outside Git at
`outputs/marketing-review-20260920/next-channels-scope.md`, not implemented yet.

## Brand, reputation and narrative — 2026-09-20

Original component 20 now has a record-specific workflow covering all 17
original topics. See the [brand/reputation contract](VENTURE_BRAND_NARRATIVE.md).
Identity and intended perception remain separate from reported audience
observations. Testimonials, claims, case studies, material and watch plans have
their own sources and use context; they do not share blanket permission.

The current catalog contains **78 documented concepts across 95 of 2,454 rows**,
leaving **2,359 index-only rows**. Two concise definitions were checked against
the publisher's source; bindings record only checks actually applied. There
are now **15 component-specific workflows and 29 generic forms**. This does
not establish completion of the entire knowledge library or original scope.

Reported permission never authorizes publication. Expired, restricted and
withdrawn records remain saveable but request review. Dates and watch plans do
not become incidents, active monitoring or sent responses. Canonical source
and dependency checks retain owner/version boundaries, while partial drafts,
raw legacy data and historical records remain preserved.

Independent review identified and closed a content-routing gap: testimonial
and case-study text must activate claim/permission review even when a different
record kind was selected. The frontend also now rejects coerced array values
in its three brand-condition enums. Private identity scope was narrowed to
the actual audience/intended-perception check. A separate watch-date check
ensures that an isolated reported future observation cannot avoid validation.

### Brand verification

- Root frontend: **422 passed**, zero failures/skips, **1.693s**; ESLint clean.
  Vite 6.4.3 built **1,957 modules in 5.41s** outside Git at
  `outputs/brand-review-20260920/build-final`. The existing 571.19 kB shared
  chunk warning remains; tracked `dist` was not replaced.
- Supported Python 3.12 targeted gate: **129 passed**, zero failures/errors/
  skips, **40.146s**, 6,078 warnings; 125 brand cases and four knowledge cases.
  The broader, strengthened adjacent gate then passed **827 tests** across
  **23 modules**, zero failures/errors/skips, **236.178s**, with 28,709 existing
  warnings. It includes all prior economics regression cases, brand, shared
  architecture/relations/history, foundation/kernel/goals, API/route contracts
  and all twelve knowledge modules. This is a bounded selection, not a fresh
  whole-backend run. The 129 are included in, not added to, the 827.
  The final no-effects test compares existing seeded credit-account and ledger
  row values, not merely empty-table counts. Root independently parsed the
  final XML totals and module inventory against the log.
- Root pure knowledge checks: **45 passed**, **0.230s** on Python 3.14.
  These overlap the supported gate; they are not a whole-backend result.
- Independent bounded inspection exercised 640 actual backend/frontend
  projection variants and all 17 field mappings. These are separate diagnostic
  checks, not 640 additional API regression tests.
- Final persistent browser: **2 passed in 22.279s**. Compiled preview:
  **25 passed in 201.694s**, with zero unexpected outcomes, skips, retries or
  flaky tests. The two brand identities are included within the 25, not added
  to them. The compiled run also covers economics, advantage, strategy,
  business models, discovery, connections and goals at their mobile/desktop
  widths. Brand cases round-trip all 17 topics, separate records and raw legacy
  data; retain drafts after a source-version 409; recover from malformed
  dependency data; and preserve expired/withdrawn permission without authorizing
  publication, monitoring or a response. Browser guards recorded zero attempted
  external, publishing, payment, execution or AI calls.
- The initial test-only text assertion was corrected to match the existing
  end-date warning; no application fix was needed for that assertion. Page
  identity, meaningful content, console health, real save/reload interaction,
  horizontal overflow and desktop/mobile screenshots were checked. New brand
  labels are English/Dutch, but this does not certify every shared server
  message as localized. Regular Playwright was used because the optional
  Browser plugin/skill is unavailable.
- Root compared **226 backend Python source files and 367 frontend source/test
  files** before and after browser QA; hashes were unchanged. Built
  `VentureBuilderPage-CIJcqDBO.js` SHA-256 is
  `2BDE61934251825771615EBCA4038AA475574BEB45A3F2A2EDAAE024F1E9537C`.
  The verified temporary preview on port 5185 was stopped. Existing UI 5184
  and API 5190 both returned HTTP 200 afterward. Scoped `git diff --check`
  passed, with only the existing README line-ending notice.

Artifacts live outside Git in `outputs/brand-review-20260920` and
`outputs/brand-backend-20260920`. The next sequential component is marketing
and demand generation; its 22-topic scope has been inspected, not implemented.
No external publication, outreach, payment, permission grant, commit, push,
branch removal or deployment was performed for this increment. Full component,
foundation, knowledge, lifecycle, document-alignment and release/operator
acceptance scope remains open.

## Economic scenarios and arrangements — 2026-09-20

Original component 19 now extends its existing six-input calculator with all
32 original economic/pricing/payment topics in an optional arrangement register.
See the [economic-model contract](VENTURE_ECONOMIC_MODEL.md). Scenarios and
declared arrangements stay separate; narrative discounts, tax, funding and
payment terms do not silently change arithmetic or execute transactions.

Two primary-source-checked pricing definitions have been added without changing
the original index identities. Live catalog inspection reports **76 documented
concepts across 93 of 2,454 rows**, leaving **2,361 index-only rows**. The count
remains **14 component-specific workflows and 30 generic forms** because this
extends an existing specialized component.

The separate scenario cache preserves exact arithmetic during narrative-only
edits. Numeric/common-context edits require explicit re-analysis; reads do not
publish fresh numbers after invalidation. Generic output writes cannot replace
derived calculations. Cached and legacy projections are checked against the
bounded calculator before display. Partial drafts, raw unknown legacy values,
manual notes and component history remain preserved. Missing common context,
source changes and upstream dependencies request review rather than creating
approval or silently changing money.

Independent review reproduced and closed three specific risks: forged/extra
cache fields, incomplete common context missing from downstream attention, and
hidden metric values still appearing in a suppressed scenario's explanatory
text. Usage aggregation is now part of the declared pricing-context check.

### Verification for this economic-model candidate

- Root frontend run: **410 passed**, zero failures/skips, **1.854s**;
  ESLint clean. Vite 6.4.3 built **1,954 modules in 5.96s** into the external
  `outputs/economic-review-20260920/build-final` directory. The existing
  571.19 kB shared chunk warning remains. No tracked `dist` replacement.
- Supported Python 3.12 initial gate: **49 passed**, zero failures/errors/skips,
  **17.38s**. The expanded economics gate then passed **170 tests** in
  **59.59s**, with 9,229 existing warnings and no failures/errors/skips:
  124 new arrangement cases, 24 legacy arithmetic/decision cases, 18 financial
  knowledge cases and four pricing-knowledge cases. These runs overlap.
- Persistent local browser: **7 passed**, **38.829s**, no unexpected outcomes,
  skips, retries or flaky tests. Compiled preview: **23 passed**, **179.631s**,
  likewise clean. The seven are included within, not added to, the 23 identities.
  Paths cover economic arrangements, existing scenarios, connections, discovery,
  business models, advantage, strategy and goals at 390/1280/1440 px as applicable.
- The new arrangement flows persist all 32 topics, raw legacy values, a second
  partial draft, evidence and connections; retain exact 200/84 scenario results;
  preserve unsaved work through source-version 409 and malformed dependency
  refresh; distinguish USD narrative context from the EUR scenario; and render
  mixed findings without a financial-approval claim. Browser guards recorded
  zero attempted external, checkout/refund, execution or AI requests.
- Page identity, meaningful content, no framework overlay, console health,
  save/reload interactions and responsive screenshots were checked. Regular
  Playwright was used because the Browser plugin/skill is unavailable.
  An initial test-only failure queried a checkbox inside a closed disclosure;
  explicitly opening that existing disclosure corrected the test. No application
  code was changed for that failure.
- Root compared hashes of **225 backend Python source files and 362 frontend
  source/test files** before and after browser QA; they were unchanged. Built
  `VentureBuilderPage-C2G1DljY.js` SHA-256 is
  `E9F26C2D36F517A87FDB49B6E6FFE5A34C6104141AAF36DA06EC37164D48F9BD`.
  The temporary 5185 preview was stopped; existing 5184 UI and 5190 API both
  returned HTTP 200 afterward. `git diff --check` passed.

Artifacts are outside Git in `outputs/economic-review-20260920` (browser JSON,
screenshots, external build and frontend log) and `outputs/economic-backend-20260920`
(supported-runtime XML/logs). A root Python 3.14 pure-unittest run also passed
41 knowledge checks; this is separate and overlapping, not whole-backend proof.
The final strengthened, supported Python 3.12 bounded adjacent gate passed
**698 tests**, zero failures/errors/skips, in **184.16s**, with **22,627 existing
warnings** (`verified.xml`/`verified.log`). It includes both economics modules,
architecture, relations/history, foundations/kernel, goals, route/API inventory
and all eleven knowledge modules. Added regressions compare existing credit
and payment/ledger rows, follow missing common context through an acknowledged
dependent, exercise persisted connection deletion and explicit repair, check
binding-failure rollback and retain upstream versions. The 49/170-case runs and
host knowledge checks overlap this gate; do not add them into a total or present
this selected gate as a fresh whole-backend run. Source hashes were unchanged
again after the final gate.

Some existing shared labels and server messages remain English under the Dutch
locale; this increment does not establish complete application localization.

The next sequential implementation target is original component 20, Brand,
reputation and narrative, whose 17 source topics remain generic. Read-only
scope preparation is retained outside Git at
`outputs/economic-review-20260920/next-brand-scope.md`. It does not implement
brand monitoring, publish testimonials or authorize outreach.

The broader assignment is still incomplete. The full 44-component,
13-foundation, MBA, lifecycle, Google-document alignment and release/operator
obligations remain in force. No new publication, branch deletion, real-account
grant, provider call or payment is authorized by this progress entry.

## Competitive advantage claims and durability — 2026-09-20

The fourteenth component-specific workflow implements all **23 original
competitive-advantage topics**. Progressive English/Dutch entry separates a
claim, beneficiary and comparison from capabilities, possible mechanisms,
copying/substitution routes, durability conditions, observations and proposed
strengthening. Specific gaps request review; mixed or contradictory findings
take priority. No moat score, guaranteed superiority, legal/IP determination,
automatic external action or full framework execution is implied. See the
[competitive-advantage contract](VENTURE_COMPETITIVE_ADVANTAGE.md).

Existing outgoing canonical connections are referenced with explicit source-
component scope. Strategy and advantage share the picker/projection without
sharing each other's references or creating another graph. Full target review,
explicit acknowledgment, nonrecursive evaluation, source/component-version
conflicts, raw legacy preservation and malformed-refresh recovery remain the
relevant boundaries. No automatic capabilities reverse dependency is added.

Three source-checked definitions enrich three original index rows. Coverage is
now **74 documented concepts across 91 of 2,454 rows**, **2,363 index-only rows**,
**fourteen component-specific evaluators** and **30 generic forms**. This does
not complete the original 44-component/13-foundation/knowledge/lifecycle scope.
The existing business plan and financial model retain their identities; their
live alignment and separate release/operator acceptance gates remain open.

Root frontend verification passes **395 tests**, full ESLint and an outside-Git
production build in **6.24s** (1,949 modules). The existing 571.19 kB shared-chunk
warning remains. Independent review tightened malformed successful-response
handling: an aggregate current source status cannot override weak/stale source
conditions or missing observation/expiry dates. Dedicated regressions cover
those cases. The final source candidate remained frozen during browser checks.

The persistent-development-server Chromium selection passes **seven tests** in
**91.018s**, zero failures/skips/flaky results/retries. It covers advantage and
strategy at 390/1440px, plus canonical connections. All original advantage fields
are filled and reloaded through the real UI/API. Partial claims, raw legacy
inputs, a deliberate source-version 409 with explicit recovery, malformed
dependency refresh, unsaved draft preservation during canonical acknowledgment,
deeper upstream review, mixed findings and English/Dutch rendering are exercised.
Page identity, meaningful content, overlay, console, overflow and interaction
checks pass. Screenshots of mobile entry and expanded desktop review were read.
Synthetic isolated accounts only; no external action attempts. Browser plugin
unavailable; the frontend-testing skill used existing Playwright.

The supported Python 3.12 focused selection passes **290 tests**, zero
failures/errors/skips, in **165.79s** (14,933 warnings): 134 advantage cases,
four knowledge cases and 152 strategy cases. The initial red implementation
tests and an initial focused assertion failure are preserved: the latter used
the wrong public response key (`notes` instead of `analysis_notes`) and was
corrected without weakening the legal-boundary assertion or changing app code.
An earlier host Python 3.14 pure-knowledge selection passed 37 cases; it is not
added to the supported-runtime count.

The 27-file integration run completed with **1,618 passed and two failed** in
**788.70s**, no errors/skips, with 74,955 warnings. Both failures were stale test
expectations: the financial knowledge index-only exclusion list omitted the
three newly documented concepts, and a goals test still expected 71 instead of
74 documented concepts. The exact three names and new count were added; no
application code or behavioral assertions were weakened. The original failed
XML/log are retained. The corrected rerun passes **66 tests**, zero
failures/errors/skips, in **18.99s** (4,206 warnings): all 18 financial-knowledge,
40 goals, four advantage-knowledge and four strategy-knowledge cases. Both
previously failed test identities are present and pass. Those 66 and the earlier
290 overlap the 1,620-case selection and are not added to it. This is successful
coverage across the initial and corrected runs, not a single clean 1,620-test
run or a fresh whole-backend pass. All 224 application Python source hashes
remained unchanged; only the two stated test expectations changed for the rerun.
Warning debt remains unresolved.

The frozen compiled-artifact Chromium selection passes **29 tests** in
**275.314s**, zero failures/skips/flaky results/retries. It covers advantage,
strategy, environment, competition, market, business model, offering, value,
discovery, connections and goals. The seven development-server cases overlap
and are not added to that count. All 224 backend Python source files and 358
frontend source/test files retained their captured hashes through the successful
browser gate. The exact temporary preview process on port 5185 was stopped after
identity verification; persistent UI 5184 and API 5190 still returned HTTP 200.
The backend mount was verified read-only against this checkout. These local
checks are not hosted CI, publication or production acceptance.

Evidence is outside Git in `outputs/advantage-backend-20260920/`,
`outputs/advantage-frontend-20260920/` and `outputs/advantage-review-20260920/`.
This increment does not grant real-account access, modify Google documents,
call paid providers, commit, publish, merge or deploy. Some shared action/error
text and original component names still remain English in the Dutch app.

A fresh read-only `git ls-remote --heads origin` check on 2026-09-20 confirms
remote `main` is still `9344cfdeba972fe16908ac1c779d7556637bb0ad`, matching this
detached candidate's base. Four other remote branches still exist, so the
original only-main cleanup is not currently complete. The three phase-116
branches are ancestors of current main. `agent/readme-product-refresh` retains
two branch-only commits and is checked out in a separate clean worktree; it
must not be discarded merely because the other branches were merged. No branch,
worktree, commit or remote ref was altered by this check. The README-only delta
was subsequently read completely and selectively reconciled into the current
candidate: founder decision/evidence/action framing and the explicit usage-based
tariff are retained, while newer setup, privacy, deployment and incomplete-scope
notes remain authoritative. Older broad capability claims and obsolete setup
examples were not copied wholesale. This is content reconciliation, not a Git
merge or publication; preserve worktree ownership during final integration.

Next implementation scope: the 32 original Economic, pricing and payment model
topics. Its existing six-input Decimal scenario is already specialized and must
be preserved; do not route it through discovery in a way that erases calculated
metrics. Read-only preparation is retained outside Git in
`outputs/advantage-review-20260920/economics-handoff.md`. Proposed payment/tax/
accounting policies must not execute billing or impose Changepreneurship's
platform tariff on founder ventures. Completing this existing component's topic
coverage does not by itself increase the specialized-component count.

## Strategic choices and explicit decision review — 2026-09-20

The thirteenth component-specific workflow retains all **22 original strategic
choice topics**, with progressive English/Dutch entry, individually sourced
alternatives, an explicit selected option and separately sourced decision
conditions. Selection records a founder's choice, not approval or execution.
Reaching a review date never establishes an observation or initiates a pivot,
purchase, abandonment or external action. See the
[strategic-choice contract](VENTURE_STRATEGIC_CHOICES.md).

Accounts reference existing outgoing canonical component connections. The
existing full-target review and acknowledgment workflow remains authoritative;
the new account picker does not duplicate the graph or silently accept changed
information. Deeper changes request review without rewriting strategy history.
Base-only evaluation prevents recursive graph construction and preserves
attention for unavailable historical references. Explicit selection must be
cleared or changed before its option can be removed. Malformed successful
refreshes preserve drafts and block unsafe new selection.

Account, option and condition sources are independent, with a combined
1,000-reference occurrence bound and every reviewed version checked. Strategy
retains direct/behavioural source eligibility; it does not inherit the special
external-environment desk-research allowance. Raw legacy top-level JSON and
invalid stored containers retain the established preservation boundaries.

Four primary-source-checked concepts enrich six original index rows. Coverage
is now **71 documented concepts across 88 of 2,454 rows**, **2,366 index-only
rows**, **thirteen component-specific evaluators** and **31 generic forms**.
These are bounded qualitative/source checks, not proof of strategic fit,
option ranking, monetary opportunity-cost or make-or-buy calculations.
The remaining 44-component/13-foundation/knowledge/lifecycle scope remains
active. This increment does not grant real-account access, call providers,
publish, commit, merge or deploy.

Root frontend verification passes **384 tests**, full ESLint and a production
build in **5.52s** (1,946 modules), outside Git. The existing 571.19 kB shared
chunk warning remains. An independent source review identified three malformed
review-response coherence gaps; these were fixed and regression-tested before
frontend freeze. The final persistent-development-server Chromium selection
passes **five tests** in **51.431s**, zero failures/skips/flaky results/retries,
covering strategy at 390 and 1440px and existing connections. The interaction
path exercises all original narratives, source isolation, explicit selection,
partial drafts, real source-version conflict recovery, malformed dependency
refresh recovery, canonical connection acknowledgment and deeper review without
history rewrites. The final rerun also reloads the actual page after a deeper
upstream change and verifies the rendered connection requests review while
preserving the explicit selection. Synthetic accounts only; no external action
attempts.

The frozen compiled-artifact Chromium selection passes **27 tests** in
**234.713s**, zero failures/skips/flaky results/retries. It covers strategy,
environment, competition, market, business model, offering, value, discovery,
connections and goals against isolated API 5190. The five development-server
tests overlap and are not added to that count. Page identity, meaningful
content, overlay, console, interaction and horizontal-overflow checks pass at
both new-flow viewports. Expected source-version conflicts were exercised, not
counted as unhandled application errors. Initial exploratory browser failures
were test-locator assumptions about collapsed details and the source button's
load/refresh state; those were corrected before the passing gates. No app
behavior was weakened to make those checks pass.

The focused supported-runtime Python 3.12.13 selection passes **270 tests**,
zero failures/errors/skips, in **112.12s** (17,468 warnings): 152 strategy cases,
four strategy-knowledge cases, 81 discovery cases and 33 foundation cases.
An independent review parsed the XML and checked the durable tests. Earlier
new-test fixture failures were corrected without application changes: changing
expiry metadata correctly changes its reviewed basis, while a separate clock-only
expiry case retains it; graph/auth/binding wrappers now match their actual
contracts; upstream context changes use the public normalized-input write path.
The final **25-file integration selection passes 1,482 tests**, zero
failures/errors/skips, in **650.12s** (67,586 warnings) on Python 3.12.13.
This is the previous 1,326 cases plus 152 strategy and four strategy-knowledge
cases, not a fresh whole-backend run. API caller inventory (18 cases) and the
focused cases are included, not added again. XML/log totals and module counts
were independently checked and the test process exited zero; application source stayed unchanged throughout the
successful browser and backend gates. Warning debt remains unresolved. None of
these local gates stands in for hosted CI, publication or production acceptance.

Browser plugin unavailable; the frontend-testing skill used existing Playwright
without installing dependencies. The source-backed app runs on loopback 5184
and the isolated API on 5190. The exact temporary compiled-preview process on
5185 was stopped after browser QA; both persistent endpoints returned HTTP 200
afterward. The API source mount was verified read-only against this checkout. Entry,
option, condition and review screenshots were inspected at 390 and 1440px.
Original component names and some shared action/error text still remain English
in the Dutch application; this is not a complete localization claim.

A fresh connected Drive search and metadata read reidentified the existing
business plan and linked financial-model file on 2026-09-20. The plan's metadata
still shows anyone-with-link reader access (not public discovery), with last
modification on 2026-09-13. This was not a full document/formula/layout audit.
The Google Docs skill's required checked-in trusted-read bridge was loaded with
a complete byte check, but rejected the actual Windows workspace path with
`workspaceRoot must be an absolute path`. No alternate writer or structural
rebuild was used; no content, sharing, document identity or permissions changed.
Updating the older plan's implementation summary remains open until the required
read path works safely. This latest failure is distinct from the earlier stream
handoff failure recorded below.

Evidence is outside Git in `outputs/strategy-backend-20260920/`,
`outputs/strategy-frontend-20260920/` and `outputs/strategy-review-20260920/`.
The frozen frontend candidate is `build-final/assets/VentureBuilderPage-Db71LrWG.js`,
SHA-256 `7B2F8941D4FA914E8A920F6453CF9FA22AEC951580A82FD432CB329F6DE5942B`.
No tracked distribution assets were rebuilt. The next original component for
specialization is **Competitive advantage and defensibility (15)**, whose
23 topics still use generic inputs. This is a next-work target, not an
implemented advantage evaluator or validated competitive claim.

The read-only next-scope audit proposes one advantage claim per account:
beneficiary, comparison, mechanism, replication/substitution routes, declared
durability horizon, erosion conditions and separately reported observations.
Retain all 23 original narrative topics rather than a generic moat score. Reuse
explicit outgoing owned connections for strategy, competition and capabilities;
do not automatically add a reverse dependency to capabilities, which already
has a static competitive-advantage prerequisite. New knowledge applications
need primary-source checking and exact bounded bindings before implementation.
Intellectual-property, regulatory, proprietary-data and exclusivity statements
remain declarations, not findings of legal validity or enforceability.

## External environment and signal review — 2026-09-20

The twelfth component-specific workflow retains all **18 original external
environment topics**, grouped for progressive English/Dutch entry. Optional
individual signals distinguish watch plans, reported observations and possible
responses. Unknown plans need no invented observation; other reported states
need their own dated sources. A review deadline never implies that an event
happened. See the [external-environment contract](VENTURE_EXTERNAL_ENVIRONMENT.md).

Each signal owns its evidence links independently of account-level sources.
Desk research is eligible source context only within this component; it is not
independent verification, and other discovery components retain their stricter
policy. The register's 1,000-reference occurrence limit bounds source checks;
duplicate source IDs are fetched once but every reviewed version is checked.
The shared source picker now rejects malformed successful responses and unsafe
pagination, retaining drafts while blocking acknowledgment until recovery.
Typed market links carry the complete reviewed account and re-evaluate deeper
customer/problem conditions. Raw legacy top-level JSON remains preserved.

Three primary-source-checked concepts enrich four original rows. Coverage is
now **67 documented concepts across 82 of 2,454 rows**, **2,372 index-only rows**,
**twelve component-specific evaluators** and **32 generic forms**. All remaining
44-component/13-foundation/knowledge/lifecycle requirements stay in scope.
This increment does not monitor external events, forecast, execute responses,
grant real-account access, call providers, publish, commit, merge or deploy.

Frontend verification passes **369 tests**, full ESLint and a production build
in **6.54s** (1,940 modules), outside Git. The existing 571.19 kB shared-chunk
warning remains. The initial real-API Chromium pair passes at 390 and 1440px in
**48.2s**, including partial drafts, source isolation, a real API rejection of a
controlled outdated source snapshot, malformed source-page recovery, market
version conflicts, deeper problem review and English/Dutch controls. Synthetic
records only; external provider/payment routes were blocked, with no attempts.

The focused Python 3.12.13 selection passes **272 tests** in **152.39s**, zero
failures/errors/skips (16,522 warnings). It includes 126 environment cases, four
knowledge cases, 33 foundation cases and 109 competition cases. These overlap,
and are not added to the final integration total. Final integrated verification
passes **1,326 tests**, zero failures/errors/skips, in **541.04s** (60,022 warnings)
on Python 3.12.13. This is a 23-file selection, not a fresh whole-backend suite:
the previous 1,195 cases plus 127 environment cases and four new knowledge cases.
The final environment selection includes an additional oversized-ID case and
strengthened checks for outdated versions at multiple positions among 1,000
references. Foundation and API caller inventory cases are included, not added
again. Terminal exit was zero; XML and log totals were directly checked.
Warnings remain and are not represented as remediated by this increment.

The frozen compiled-artifact Chromium selection passes **25 tests**, zero
failures/skips/flaky results/retries, in **191.444s**. This covers environment,
competition, market, business model, offering, value, discovery, connections
and goals against isolated API 5190. The additional final development-server
selection passes **five tests** in **46.529s**, covering environment and
connections; these overlap the compiled suite and are not added to its count.
Both new-flow viewports (390 and 1440px) pass page identity, meaningful content,
overlay, console, interaction and horizontal-overflow checks. Entry, editor and
signal-review screenshots were inspected. No unhandled app errors were observed;
the two deliberately exercised version conflicts per new-flow test are expected.

Browser plugin unavailable; the frontend-testing skill used existing Playwright
without installing dependencies. The compiled artifact ran on loopback 5185;
that exact temporary process was stopped after QA. The existing 5184 server
remains running and returned HTTP 200 afterward. API 5190 returned healthy and
its source mount was verified read-only against this checkout. Original
component names and some shared action/error text remain English in the Dutch
application, so this is not a full application translation. Other engines,
real-provider behavior and production acceptance were not established.

Evidence remains outside Git in `outputs/environment-backend-20260920/`,
`outputs/environment-frontend-20260920/` and
`outputs/environment-review-20260920/`. The verified frontend candidate is
`build-final/assets/VentureBuilderPage-BY5wtRe0.js`, SHA-256
`98DE5430B5FA900410E63863B396D68CF3D96484EEB7AF79616F4792B8F94F76`.
No tracked distribution assets were rebuilt. The original objective's SHA-256
was rechecked unchanged. All listed local checks remain separate from hosted
CI, publication, deployment and operator acceptance.

Next original component for specialization is **Strategic choices (14)**,
whose 22 topics still use generic inputs. The read-only scope audit identifies
explicit alternatives, selection rationale, sacrifices, resources and separately
sourced decision conditions as the next workflow, using existing component
connections rather than a second dependency graph. This is a work target, not
an implemented or source-checked knowledge claim. The already-specialized
assumptions/evidence component does not complete the wider lifecycle scope.

## Competition, substitutes and ecosystem — 2026-09-20

The eleventh component-specific workflow retains all **24 original topics**,
including internal solutions, doing nothing, complementors and structural
conditions. The English/Dutch editor starts with the stakeholder outcome and
scope, then supports optional individual comparisons one at a time. Each keeps
its declared role, criterion, both accounts, comparison judgment, dated source
and limitations. Partial answers remain drafts; difference is not superiority,
and the software does not create rankings, market shares or verified claims.
See the [competition contract](VENTURE_COMPETITION_ECOSYSTEM.md).

Reviewed market links include the normalized full account, estimate and common
context, and re-evaluate customer/problem source conditions. Stale content
requires acknowledgment; unresolved deeper conditions still require review.
Raw legacy top-level data uses the market preservation policy for this component,
including omissions and full-draft echoes, without entering new calculations.

Four primary-source-checked concepts enrich five existing index rows. Current
coverage is **64 documented concepts across 78 of 2,454 rows**, with **2,376
index-only rows**, **eleven component-specific evaluators** and **33 generic
forms**. The complete original 44-component/13-foundation/knowledge/lifecycle
scope remains open. No real-account grant, provider call, publication, commit,
merge or deployment is included in this increment.

Frontend verification passes **357 tests**, full ESLint and a production build
in **6.03s** (1,936 modules); output is outside Git. The existing 571.19 kB
shared-chunk warning remains. Twenty-five pure knowledge checks also pass locally;
these overlap the supported-runtime selection and are not added to its total.
The focused Python 3.12.13 selection passes **113 cases** in **58.58s**, comprising
109 competition cases and four knowledge cases. Final integrated verification
passes **1,195 tests**, zero failures/errors/skips, in **451.71s** (51,628 warnings)
on Python 3.12.13. This is a 21-file selection, not a fresh whole-backend suite:
the previous 1,082 cases plus 109 competition and four competition-knowledge cases.
The API caller inventory's 18 cases are included rather than added again. The
terminal exit was zero and the XML/log totals were checked independently.
Warnings remain; this increment is not a warning-remediation or production audit.

The initial real-API Chromium pair on the development server passes at 390 and
1440px in **29.477s**. It covers all original answers, four alternative types,
non-comparability, a partial fifth row, persistence, full-draft raw legacy values,
market conflict/review/retry, a deeper problem change, malformed source responses,
English/Dutch controls and draft preservation. External provider/payment routes
were intercepted, with no attempts. The final frozen compiled-artifact selection
passes **23 tests**, zero failures/skips/flaky results/retries, in **161.842s**.
It includes competition, market, business model, offering, value, discovery,
connections and goals. Page identity, meaningful rendering, absence of overlays,
console health, actual interactions and responsive screenshots passed. The entry,
editor and comparison-preview screens were visually inspected. Original component
names and some common controls remain English in the Dutch application; this is
not a full application translation.

The compiled artifact ran on loopback 5185 against isolated API 5190. Browser
plugin unavailable; installed Playwright was the frontend skill's fallback,
without new dependencies. The temporary 5185 process was stopped after QA;
the existing 5184 server remains available. Evidence is outside Git under
`outputs/competition-backend-20260920/`, `outputs/competition-frontend-20260920/`
and `outputs/competition-review-20260920/`.

A final **five-test** competition/connections check on the existing 5184 server
passes in **39.460s**, with no failures/skips/flaky results/retries. It overlaps
the 23-case compiled suite and is not added to that unique-case count. The
React and frontend-testing skills informed component isolation, safe source
refresh, raw-draft preservation and the desktop/mobile interaction checks;
domain modeling keeps declared comparisons distinct from verified advantage.

Initial failed evidence is retained: two browser fixtures encountered HTTP 502
while the isolated API was restarting, before login or UI interaction. The test
now waits for its health endpoint before seeding. An initial backend selection
passed 312 cases and failed one new test that incorrectly expected the persisted
default confidence to be `unknown`; the actual default is `low`. The corrected
assertion verifies that confidence remains unchanged, without changing app logic.
Neither initial failed run is represented as final success evidence.

Next implementation priority is original component 12, External environment:
retain its 18 topics and connect dated external observations, scenario drivers
and early-warning indicators without presenting hypothetical scenarios or entered
signals as predictions. Full semantic coverage, lifecycle/history, authoritative
Google-document alignment and production/operator acceptance remain open.

## Market, category and demand — 2026-09-20

The tenth component-specific workflow preserves all **22 original market topics**
as separate answers, including three distinct overall/reachable/obtainable scope
fields. Progressive English/Dutch groups connect market boundaries, size, demand
patterns, access, category expectations, opportunities and observations. Added
observation-method and limitation fields separate reported behaviour from
estimated opportunity. See the [market contract](VENTURE_MARKET_DEMAND.md).

Optional numerical estimates share declared unit, population, geography, period,
source, method and assumptions. Strict bounded decimal strings distinguish blank
from zero and reject ambiguous or malformed input. Complete ordered estimates
produce decimal arithmetic shares; zero denominators remain unavailable, and
missing context or inconsistent hierarchy suppresses ratios. The founder declares
comparability; the application does not verify semantic scope, infer demand or
sales, aggregate markets, convert currencies or produce a validated forecast.

Reviewed customer links include the complete saved customer account and current
underlying problem/evidence conditions. Changes require explicit source review;
deeper problem changes request downstream reconsideration without rewriting the
market record. Failed loads, malformed responses and conflicts retain drafts.
The read-side ratio renderer rejects unexpected fields and incompatible context,
status or hierarchy. Platform-wide component titles and common-form localization
remain incomplete; this is not a full application translation.

Five source-checked private knowledge concepts bring coverage to **60 concepts
across 73 of 2,454 index rows**, leaving **2,381 index-only rows**. There are now
**ten component-specific evaluators and 34 generic forms**. Original identities
remain intact; selecting a reference is not recorded as executing a method.

Two preservation defects were reproduced before the final run: omitted legacy
market notes were dropped, and normal full-draft UI echoes coerced structured
legacy values or discarded null. The market-only fix retains unknown outer
fields as storage-only raw JSON, including explicit raw replacements, without
passing them into new knowledge selection or calculations. Known fields retain
their validation contracts. Both original red runs remain available; nine focused
scope/preservation cases pass in 5.10s. This is not a claim that real user records
were lost or automatically recovered.

Final frontend verification passes **341 tests**, full ESLint and a production
build in **6.02s**, with output outside Git. The existing 571.19 kB shared-chunk
warning remains. The final real-API Chromium selection on that compiled artifact
passes **21 tests**, zero failures/skips/flaky results/retries, in **147.898s**.
It exercises market, business model, offering, value, discovery, connections and
goals. Market cases at 390/1440px cover all original fields, exact ratios,
inconsistent hierarchy, zero denominators, partial second records, reviewed
customer links, conflict/review/retry, deeper problem changes, malformed source
responses and the actual UI round trip of raw legacy text/object/list/null/false.
Blank irrelevant currency fields remain hidden while existing currency values
remain available for explicit correction. English/Dutch editing was checked.

Page identity, nonblank rendering, absence of framework overlays, console health,
save/reload behaviour and responsive screenshots passed in the final market
cases. Initial views, estimate editors and numerical review were visually
inspected. The compiled artifact ran locally on 5185 against the isolated 5190
API; a separate final **five-test** market/connections selection on the existing
5184 development server passes in **39.210s**, with no retries. These overlap the
21 cases and are not added to that count. External provider/payment routes were
blocked in the market cases, with no attempts. Browser plugin unavailable;
installed Playwright was the skill-prescribed fallback, with no dependencies added.

Earlier browser evidence is retained separately: the initial two market cases
passed before the preservation fix; one wider run timed out on a now-hidden
currency field during frontend refinement, and another encountered a Vite dynamic
module-fetch failure before the connections page rendered. The module later
returned HTTP 200; its precise transient cause was not established. The frozen
compiled suite and the focused development-server rerun pass without weakening
assertions. These earlier failures are not final success evidence.

Final integrated backend verification passes **1,082 tests**, zero failures,
errors or skips, in **392.78s** (46,084 warnings) on Python 3.12.13. This is a
19-file regression selection, not a fresh complete-backend suite: the previous
878 cases plus 200 market cases and four market-knowledge cases. The API caller
inventory's 18 cases are included, not added again. The earlier 279-case
market/knowledge/value selection passed in 77.03s before the preservation fix;
it is not final-candidate proof. Pure source/knowledge checks also pass 21 cases
locally; these overlap the supported-runtime selection. Independent review
confirmed the final XML/log and closed the bounded source findings, including
exact arithmetic, raw-container preservation, scoped links and full-draft legacy
echoes. The temporary compiled preview was stopped after QA; the existing 5184
development server remains running. Evidence is retained outside Git under
`outputs/market-backend-20260920/`, `outputs/market-frontend-20260920/` and
`outputs/market-review-20260920/`.

Full semantic coverage, lifecycle/history, authoritative Google-document alignment
and production/operator acceptance remain open. This increment does not grant
real-account access, execute provider/payment calls, publish, commit or deploy.
Next priority is original component 11, Competition, substitutes and ecosystem:
preserve all 24 topics, distinguish direct/indirect competitors, substitutes,
internal solutions and doing nothing, and connect reviewed market/customer
context without treating unsupported competitor claims as independently true.

## Business model and value architecture — 2026-09-20

The ninth component-specific workflow preserves all **21 original business-model
topics** as separate saved fields. Progressive English/Dutch groups distinguish
value creation, delivery and capture, activities/resources/relationships,
costs/funding, exchanges/platforms and dependencies/observations. Platform detail
is optional. Existing common-form and canonical component localization limits
remain; this is not a complete application translation.
See the [business-model contract](VENTURE_BUSINESS_MODEL.md).

Optional structured exchanges distinguish resources, information and money,
sender/recipient, conditions and risk responsibility. Partial records remain
saveable; unknown kinds, incomplete parties, missing conditions and same-party
exchanges receive review conditions. These are descriptions, never payments,
data transfers, accounting entries or executed risk allocation. No unsupported
currency, revenue, grant award, profitability or network-effect measurement is
inferred from narrative text.

Models cite explicitly reviewed offering snapshots, including full saved offering
details, common context, applicability and current source/value conditions. The
typed review basis is owner/venture scoped. Problems, customers, promises and
offerings are re-evaluated through the dependency chain without rewriting the
business model. Deprecating or retired offerings require review even after their
current version is acknowledged. Existing optimistic concurrency protects the
edited component, not atomic locking of every linked record.

Malformed source responses, failed refreshes and conflicting saves preserve
draft work. Whole-register omission preserves stored answers; explicitly submitted
items are replacements, with omitted flow arrays defaulting to empty. The editor
preserves raw nested legacy data and prevents unsafe flow edits/removal. Original
framework names and private application metadata remain outside public results.

Seven source-checked knowledge concepts bring coverage to **55 concepts across
68 of 2,454 index rows**, leaving **2,386 index-only rows**. There are now **nine
component-specific evaluators and 35 generic forms**. Original index identities
are preserved. Reference selection is not recorded as method execution.

Final integrated backend verification passes **878 tests**, zero failures/errors/
skips, in **333.29s** (40,377 warnings) on Python 3.12.13. This is a 17-file
regression selection, not a fresh complete-backend suite. It includes 103
business-model tests, four new knowledge tests and the previous 771-test
selection. The API caller inventory's 18 tests are included, not added again.
Independent review verified the terminal XML/log and found no remaining blocker
in this bounded implementation. Frontend checks pass **333 tests**, full ESLint
and production build (**6.30s**, outside Git;
the existing 571.19 kB shared-chunk warning remains). Pure knowledge checks pass
17 cases locally. The initial supported-runtime selection passes 181 cases,
including 90 business-model, four knowledge and 87 offering cases; this precedes
the final raw-input guard and is not final integrated proof.

The first integrated run passed 877 cases and failed one financial-knowledge
inventory assertion (346.10s): its explicit list of documented non-financial
concepts omitted the seven additions. Only those seven exact names were added;
unknown entries must still remain index-only with no invented definition. The
application was unchanged by this test correction. The original failing XML/log
are retained as `pre-allowlist.xml` and `pre-allowlist.log`.

Final review found an inherited recovery defect: unreadable raw input containers
could be treated as empty and overwritten, or cause a server error. All five
discovery components now reject such writes, including unrelated common-field
updates. Reads report a blocked/malformed review instead of retaining an old
successful result, without mutating stored bytes, versions or history. A valid
empty object remains writable. Six failing pre-fix cases and the subsequent
13 passing regression cases are retained separately; an independent reviewer
also checked all five kinds against four malformed container types. This is a
preservation guard, not an automatic repair or evidence of actual user-data loss.

The new backend tests retain their pre-implementation failing evidence. Initial
browser failures were test-fixture issues: an ambiguous nested disclosure selector
and a mixed-funding customer fixture that correctly requested funding review.
Both were corrected without weakening application checks; the initial two browser
flows then passed. The final real-API Chromium selection passes **19 tests**, zero
failures/skips/retries, in **152.460s**. It covers the new model flow at 390/1440px
alongside offering, value, discovery, connections and goals regressions. Actual
sign-in, all 21 topics and auxiliary fields, three exchange kinds, partial nested
drafts, save/reload, source-context 409/review/retry, deeper problem changes,
reported offering retirement and malformed-response recovery were exercised.
Initial screens and the English/Dutch editor were inspected; no horizontal
overflow, blank page, framework overlay, page error or unexpected console error
was observed in the final business-model cases. External provider/payment routes
were blocked in those cases and no attempts occurred. Browser plugin unavailable;
installed Playwright was used as the recorded fallback.

Evidence belongs outside Git under
`outputs/business-model-backend-20260920/`, `outputs/business-model-frontend-20260920/`
and `outputs/business-model-review-20260920/`.

This remains local, uncommitted development. Full remaining semantic knowledge,
component lifecycle/history and external/operator acceptance are open. No real
account grants, provider/payment calls, deployment or external publication are
part of this increment.

Next implementation priority is the currently generic Market, category and demand
component: preserve its 22 original topics, connect reviewed customer context and
keep market-size estimates, assumptions and measured demand distinct. Existing
assessment market notes and evidence-strength scores are not market-size data or
independent proof of demand; this follow-up must not silently convert them into
such claims.

## Offering and portfolio — 2026-09-20

The eighth component-specific workflow implements all **29 original offering
topics** as separate saved fields: offering forms, variants/packages, features,
capabilities, deliverables, stock identifiers, bundles, service commitments,
documentation, accessibility/localisation, lifecycle, roadmap, versions and
withdrawal. Service-only or product-only offers can leave irrelevant forms blank.
The English/Dutch editor works on one offering at a time with progressive groups;
additional offering forms are collapsed until needed and reopen for saved answers.
Shared canonical component names and some existing common-form prompts remain
English; this increment does not claim complete application localization.
See the [offering contract](VENTURE_OFFERING_PORTFOLIO.md).

Offerings cite explicitly reviewed value-promise snapshots. Scope includes the
saved promise, four common context fields, applicability, owner, venture and
record type. Changed customer/problem/source conditions flow through the promise
into offering review without rewriting downstream answers or history. Malformed
source responses and failed/conflicting writes preserve draft work; acknowledgment
requires a complete readable snapshot. Optimistic source-record protection does
not provide atomic locks across all related records.

Bounded checks cover offering form/output, acceptance criteria, delivery/support
conditions, recorded guarantee limits, documentation/access/localisation, version
and roadmap distinctions, reported retirement dates and transition planning.
Operational states are founder reports, not inferred market lifecycle stages or
commands to launch, publish, retire or delete. No text-presence check establishes
fit, warranty enforceability, accessibility compliance or independent delivery.

Four source-checked reference concepts bring the documented library to **48
concepts across 59 of 2,454 rows**; **2,395 rows remain index-only**. With this
increment there are **eight component-specific evaluators and 36 generic forms**.
Original index identities and unknown entries are preserved; private application
metadata records only bounded checks actually run, not reference selection.

Final integrated backend verification passes **771 tests**, zero failures/errors/
skips, in **272.53s** (32,650 warnings), including 87 offering tests and four new
knowledge tests alongside the previous selection. This is a 15-file regression
selection on Python 3.12.13, not a fresh complete-backend suite. Frontend verification
passes **315 tests**, full ESLint and production build (**6.58s**, outside Git;
the existing 571.19 kB shared-chunk warning remains). Pure knowledge checks also
pass 13 cases locally. The final real-API Chromium selection passes **17 tests**,
zero failures/skips/retries, in **107.061s**, including offering and value at
390/1440px plus discovery, connections and goals regressions. Actual login,
all offering fields, reviewed promise links, partial and reported-retired records,
save/reload, stale-context 409/review/retry, deeper problem changes and malformed
response recovery were exercised. Screenshots were inspected; no horizontal
overflow, blank page, framework overlay, page error or unexpected console error
was observed in the final offering flows. Browser plugin unavailable; installed
Playwright used as the recorded fallback.

An intermediate browser run exposed a test-navigation race: deliberate full-page
navigation after login aborted an old document's pending successful assessment
response. A bounded 500ms delay of that real response reproduced the exact console
error in five of five runs. The connections fixture now awaits the actual response
JSON before deliberate navigation; the same delayed-response check then passed
five of five runs without console/page errors. Application code and strict console
checks were unchanged. Failed/intermediate evidence is retained, not replaced by
the controlled test result. The final API caller inventory was rechecked after
the fixture-only line changes: **18 tests pass**, zero failures/errors/skips,
**56.42s**. This overlaps the 771-test selection and is not added to that total.

Independent review found and corrected a due-retirement priority inconsistency:
time-sensitive transition review now precedes a generic request for evidence.
All Venture Builder responses now include private/no-store and no-referrer
headers, not only history/connections. Eight actual local HTTP requests verify
the policy for catalogue, compose/update success, validation400, version409 and
missing-authentication401 responses. The isolated gateway repeats the same
no-referrer policy; both observed values match. This is preventive hardening,
not evidence that a disclosure occurred.

A real browser test before implementation failed because the offering editor did
not exist; its result is retained at `outputs/offering-review-20260920/pre-implementation-red.json`.
Earlier backend failures are retained separately; corrected fixture expectations
distinguish the existing structure-defined maturity from claimed operational
state and follow the actual authentication return contract. No original tests
were discarded to make the new feature pass.
Application artifacts and logs stay outside Git in `outputs/offering-backend-20260920/`
and `outputs/offering-review-20260920/`.

This is local, uncommitted development. Full remaining semantic knowledge,
component lifecycle/history scope and external/operator acceptance are open.
No provider/payment calls, real-account grants, deployment or external publication
are part of this increment.

## Value proposition and positioning — 2026-09-20

The seventh substantive component evaluator now covers all **21 original value-
proposition topics** as distinct saved fields, including five benefit categories,
parity/difference, positioning, proof, claims and substantiation. The progressive
English/Dutch workflow works on one promise at a time. Additional test-design
fields separate a hypothesis, method, measurement and decision rule from an
actually observed result. Planned tests cannot count as supportive observations.
See the [value-proposition contract](VENTURE_VALUE_PROPOSITION.md).

Promises cite explicitly reviewed customer-group snapshots containing the group's
saved details, common context and applicability. Changes to that content require
new acknowledgment. The underlying problem and source conditions are evaluated
live, even when the customer snapshot itself is unchanged. Downstream component
connections see value-review conditions. Reads do not rewrite the promise or its
linked records. Partial drafts, omitted registers and failed/conflicting writes
retain existing work; malformed source responses cannot silently replace a loaded
review snapshot.

Acknowledgments are snapshot-based: the source component has optimistic version
protection, but related customer/problem/evidence records are not atomically
locked across a save. Later reads detect subsequent changes. The existing unique
component-identity migration remains a supported-runtime prerequisite.

The evaluator prioritizes reported contradictory/mixed findings, missing context
or claim support, dated reviews, incomplete/unobserved tests and changed upstream
information. These are bounded structure/source-condition checks, not narrative
truth, measured audience perception, semantic fit, causation, verified uniqueness,
claim legality or launch permission. Private framework bindings remain server-side.

Six newly source-checked knowledge concepts bring coverage to **44 concepts across
52 of 2,454 index rows**; **2,402 rows remain index-only**. There are now **seven
substantive evaluators and 37 generic component forms**. Original index identities
and all unknown entries are retained. The knowledge tests verify real names,
source/version provenance, component scope and detached metadata; selection alone
is never recorded as execution. The contract links the primary sources and marks
the public HBR publisher summary as distinct from the unread paid article.

Final integrated backend verification: **680 tests passed**, zero failures,
errors or skips, **207.33s** (26,800 warnings). Frontend: **302 tests**, full ESLint
and production build pass (**6.42s**; existing 571.19 kB shared-chunk warning remains).
The persistent real-API Chromium selection passes **15 tests**, no retries/skips,
in **83.134s**. It includes the value journey at **390/1440px** plus existing
discovery, goals and connection regressions. Actual sign-in, all schema fields,
partial second promises, explicit customer review, save/reload, changed common
customer context with 409/review/retry, upstream problem impact and malformed
successful-response recovery were exercised. Screenshots were inspected; no
horizontal overflow, framework overlay, page error or unexpected console error
was observed in value flows. Browser plugin was unavailable; installed Playwright
was used as the recorded fallback.

A real-browser regression exposed an inherited gap: changing only common problem
context left linked customer/value reviews current. Acknowledgment fingerprints
now cover the four common context fields and applicability as well as the problem
item, owner, venture and record type. Normalized readable previews expose those
facts before explicit review. The failing browser case and six targeted backend
regressions were retained; the final suites pass with this fix. Old item-only
acknowledgments remain stale until explicitly reviewed, never silently rebased.
Invalid preview types/choices and failed refreshes preserve drafts and prevent
acknowledging an incomplete snapshot. Independent review found no remaining
blocking issue within this bounded increment. Earlier intermediate failed runs
are retained separately and are not presented as final verification.

Evidence: `outputs/value-backend-20260920/` and
`outputs/value-review-20260920/`; persistent regression:
`playwright/tests/venture-value.spec.js`, isolated local API only.
This is local, uncommitted implementation, not a deployment or full-assignment
completion. Full remaining component semantics, individual knowledge coverage,
lifecycle/history scope and external/operator acceptance gates remain open.
No provider/payment calls, real-account grants or external publication occurred.

## Component connections and downstream review — 2026-09-20

All 44 components now support typed, owner/venture-scoped connections: depends
on, informed by and reported conflict. This implements the original common-record
dependency requirement and makes saved component changes inform next-focus review.
See the [connection contract](VENTURE_CONNECTIONS.md). These relationship types
are an implementation choice, not an invented quotation from the original scope.

The Brain checks changed/unavailable/excluded targets, dates, source conditions,
dependency cycles and downstream review impact. Reported conflict affects both
endpoints and their dependents without silently writing reciprocal declarations.
Acknowledging reviewed facts does not resolve conflict, validate narrative truth,
raise confidence or authorize launch. Acknowledgment metadata is excluded from
business fingerprints, avoiding endless re-review loops.

The collapsed English/Dutch editor presents one connection at a time, with
readable saved target facts and explicit review. Separate unsaved analysis answers
survive saves, refreshes, failed loads and version conflicts. Changed target facts
can be reviewed and retried; stale source-record versions remain locked pending
explicit review. Existing canonical component names are still English.

Reads do not initialize or write records. Dedicated writes require the source
version and preserve legacy dependencies. Malformed dependency/history containers
disable writes rather than discarding unknown data; invalid outputs/private
context remain unchanged. Generic updates cannot bypass managed relations.
Target review is snapshot-based, not a cross-record locking guarantee: fresh
post-save projection and later reads re-evaluate changes.

Verification found and fixed a React duplicate-key error and a malformed-JSON
fallback that could otherwise normalize preserved data. Regression tests cover
both. Final frontend verification: **284 tests**, ESLint and production build
pass (6.41s; existing 571.19 kB shared-chunk warning remains). The persistent
real-API Chromium selection passes **13 tests**, no retries/skips, **66.643s**:
connections at 390/1440px, all-44 graph checks, and existing discovery/goal flows.
Connection tests check actual login, save/reload, target-change review, both 409
recovery kinds, preserved analysis drafts, malformed reads, scope isolation and
read-only history. Screenshots were inspected; no horizontal overflow, page error,
framework overlay or unexpected console error was observed in connection flows.
Expected conflict responses are explicitly asserted, not treated as unexplained
success. Browser plugin was unavailable; installed Playwright was the fallback.

The frozen backend selection passes **488 tests**, zero failures/errors/skips,
in **144.61s** (14,459 deprecation warnings): 108 connections, 31 history,
18 architecture, 81 discovery, 40 goals, 192 route/error contracts and 18 API
caller-audit tests. This supersedes the earlier overlapping 478-test run for this
candidate. Independent read-only review included seeded graph closure checks,
private-data boundaries and exact malformed-value preservation.

Evidence: `outputs/component-relations-backend-20260920/` and
`outputs/connections-review-20260920/`; persistent browser regression:
`playwright/tests/venture-connections.spec.js`, requiring an explicitly selected
isolated local API. This increment does **not** increase the six substantive
component evaluators or 38-concept knowledge coverage: 38 components still need
substantive evaluators and 2,409 MBA rows remain index-only. Full semantic
reasoning/lifecycle, long-term history and external/operator acceptance remain
open. All work is local and uncommitted; no deployment, migration, real-account
grant, provider/payment call or publication occurred.

## Problem and customer discovery — 2026-09-20

The next implementation adds substantive problem/opportunity and customer/user/
beneficiary workflows. Each has a persisted register, one-case-at-a-time UI and
five progressively disclosed question groups. All 21 and 28 original topics
have individually addressable fields, including separate willingness/ability
to pay and separate user, decision-maker, budget-holder and payer roles.
See the [discovery contract](VENTURE_DISCOVERY.md).

The Brain checks reported contradictions, mixed findings, funding roles, missing
details, dated opportunity windows, source condition and scoped customer-to-problem
links. Changed linked content requires explicit review. Reads recompute current
conditions without rewriting drafts/history. Malformed legacy values are retained,
not silently cleaned; ambiguous IDs and malformed link fields cannot overwrite
hidden data. Omitted registers preserve previous answers on both write paths.

Eight additional sourced concepts now have individual definitions and bounded
application descriptions. Coverage is **38 concepts across 45 of 2,454 rows**;
**2,409 rows remain index-only**. There are now six component-specific evaluators
and 38 generic component forms. Complete topic persistence is not full semantic
analysis: narrative truth, causal proof, demand, fit, legal sufficiency and source
relevance are not automatically established. Discovery results never authorize
launch or raise confidence merely because answers are present.

Verification: **436 backend tests passed** (79 discovery, five knowledge and 352
related regressions; zero failures/skips, 32,070 deprecation warnings, 121.942s).
Real-browser testing then exposed a recovery bug: the generic 409 handling locked
the draft after changed linked evidence, even after explicit review. Source-link
conflicts now carry a distinct discriminator; retry retains the original base
version, while record-version/ORM/unknown conflicts remain locked. That fix has
**218 passing backend tests** (overlapping, not additive; 72.598s), a red-before-
green regression and independent read-only review. **276 frontend tests**, ESLint
and the production build pass (6.01s; existing shared-chunk warning remains).

The real-API Chromium discovery journeys pass at **390/1440px**, including actual
sign-in, all topic fields, direct source linkage, partial saves, reload, changed
problem review, 409 draft preservation, explicit version acknowledgment and retry.
Both English/Dutch questions and values were checked. Controlled malformed-read
responses demonstrate disabled ambiguous IDs/null-link pickers without writing
malformed records. Screenshots were inspected; no horizontal overflow, runtime
error, blank page or framework overlay was observed. Browser plugin/skill remains
unavailable; installed Playwright is the recorded fallback.
The final persistent discovery plus existing goal-register browser selection
passes **10 tests**, zero retries/skips, in **50.5 seconds**, including both kinds
of partial discovery save and the pre-existing source refresh/failure contracts.

Evidence: `outputs/discovery-backend-20260920/` and
`outputs/discovery-review-20260920/`; persistent browser regression:
`playwright/tests/venture-discovery.spec.js` (isolated local API only).
This increment does not supersede remaining external/operator gates or imply a
deployed release. All implementation remains local and uncommitted; no migration,
real-data edit, provider/payment call or external publication was performed.

## Component history review — 2026-09-20

The continuing goal remains completion of all open work. The prior goal turn
made verified code/runtime progress; this increment adds an actual founder-facing
history workflow rather than restating those results.

- Every component now has a collapsed **Previous decisions & changes** review,
  in English and Dutch. It loads only when opened, compares adjacent saved
  versions, and lets the founder inspect the saved common-record sections.
  Missing predecessors are disclosed instead of inventing a before/after state.
- The new authenticated history endpoint is owner/venture-scoped and strictly
  read-only: no record initialization, autoflush, restoration or write. Private
  Brain metadata is removed recursively. Responses, including failures, have
  private/no-store and no-referrer headers.
- Existing storage still retains at most 30 post-change snapshots. Older or
  malformed history is not reconstructed. Invalid entries are disclosed and
  left unchanged in storage. New snapshot times include a UTC offset; legacy
  timezone-free times are explicitly labelled as such, not reinterpreted.
- Browser interactions preserve unsaved analysis while changing history versions
  or retrying a failed read. Saving new answers refreshes the open history.
  A review found that nested goal/evidence identifiers were being hidden as
  root-level metadata; nested IDs, versions and dates are now retained in the
  renderer, with regression coverage.

Verification: **239 backend tests passed** (31 history, 18 architecture and 190
route/auth/error checks; 1,611 warnings, 16.37 seconds), plus **18 API caller-audit
tests** (48.18 seconds, no retention exception), **269 frontend tests**,
ESLint and the production build passed (6.97 seconds; existing shared-chunk
warning unchanged). **Two real-API Chromium journeys passed** at 390/1440px,
zero retries or skips, in 10.8 seconds: real sign-in, saved-version comparison,
draft preservation, simulated server failure and malformed-success rejection
with retry, and a new write reflected in
history. Both screenshots were inspected; no horizontal overflow, runtime error,
blank page or framework overlay was observed. The Browser plugin/skill is not
available; installed Playwright is the recorded fallback. This is scoped history
verification, not a rerun of all product flows or deployment acceptance.

Evidence is outside Git in `outputs/component-history-20260920/` and
`outputs/history-review-20260920/`. No migration, real-data edit, provider call,
payment, publication or Git commit was performed. Only the already-isolated
synthetic backend was restarted to load the changed source.

**Remaining:** component-specific analysis for the other 39 components, remaining
individual knowledge content, typed relations, evidence-led lifecycle/confidence,
semantic conflicts/downstream propagation and longer-term history retention.
The saved-snapshot review does not establish a complete semantic audit ledger.
Next component acceptance has been reconciled to the hash-verified original:
problem/opportunity contains 21 required subtopics and customer/user/beneficiary
contains 28. These must become meaningful persisted, evidence-aware workflows,
not 49 compulsory text boxes or a claim that name coverage is functionality.
External/operator/Drive requirements below remain open.

## Stakeholder component increment — 2026-10-14

Implemented locally: a progressive, bilingual `stakeholder_system` register for
group-level effects, participation plans, separately dated and sourced reported
input, limitations, response and accountable follow-up. It uses the existing
owner-scoped component/evidence/connection paths and keeps framework concepts
inside the Brain. It rejects unknown schema/lifecycle fields and does not collect
named-person profiles, score influence, infer consent or representation, contact
anyone, or claim that a plan is engagement.

Verification: backend files pass `py_compile`; frontend ESLint and the Vite
production build pass (existing 571 kB shared-chunk warning remains). Focused
backend tests were added but could not execute because this environment's Python
does not have pytest or Flask-SQLAlchemy installed. No migration, live user data,
provider operation, deployment or external publication was performed. Backend
runtime/API and browser acceptance remain open.

## Historical completion checkpoint — 2026-09-19

Final candidate verification completed on 2026-09-20 (Europe/Amsterdam).

At this 2026-09-20 checkpoint, source inspection found four substantive
component evaluators, 40 generic component forms, and 2,419 index-only
knowledge rows. These counts describe that historical increment only; later
implementation and current coverage are recorded in the dated continuation
below and in the architecture audit. They were unfinished development, not
merely deployment or permission prerequisites.

Implemented in this increment:

- Public bilingual `/privacy-notice`, linked before registration and from login
  and the landing footer. It states its unfinished production status instead of
  inventing a legal operator, contact, retention schedule or processor approval.
  Route entry starts at and focuses the heading; changing language retains focus.
- Real first-value browser acceptance: public registration, seven intake answers,
  saved component, real owned evidence, foundation review, sign-out/sign-in and
  recovered inputs/source selection. CI selects `@first-value` with explicit
  disposable-account opt-in; missing opt-in fails CI before account creation.
- The resource API keeps its stricter `no-referrer` header after global response
  processing. Denied/error responses retain private/no-store and the canonical
  `success: false` envelope. The intake caller uses the supported static-audit
  URL form without changing its endpoint or authentication handling.
- `docker-compose.resources.yml` prepares explicit backend-only private mounting
  and allowlist configuration. Missing settings fail; mounts are read-only and
  do not create missing host paths. This was configuration-checked only: no real
  user ID has been inferred or granted access and no deployment was applied.
- Fresh dependency findings corrected: Nano ID 3.3.18, pypdf 6.16.1 and pip 26.2.1.
  Patched pip is included in both Docker builder and offline-installed runtime.
  See [dependency scope and advisories](SUPPLY_CHAIN_REVIEW.md).

Verification already completed:

- **265 frontend tests**, full ESLint and the production Vite build pass. The
  existing shared-chunk size warning remains (571.19 kB). Generated build output
  stays outside Git, preserving the user's tracked distribution changes.
- **3 complete first-value Chromium cases** pass at 390/768/1440px, zero retries
  or skips, 34.8 seconds on the final dependency candidate. They check real API
  saves/readback, console/page errors, viewport overflow, accessible privacy entry
  and locale changes. This is one synthetic journey, not every phase/component.
  The scroll-position bug was first reproduced by a failing viewport assertion.
  An earlier isolated foundation-save timeout did not reproduce in subsequent
  runs; its root cause is unconfirmed and its assertions were not weakened.
- **71 tests in the native PostgreSQL selection** passed: one live migration,
  two migration configuration guards, 67 runtime-boundary and one retention/hold
  case; zero failures/errors/skips, 408 warnings. They
  used newly created PostgreSQL 16.15 containers and synthetic data. These ran
  before the dependency-only patch; application/schema source was unchanged.
- **Five additional native PostgreSQL exact-billing cases passed** on the rebuilt
  dependency candidate: legacy preservation/round-trip migration, sub-cent and
  extreme finite amount storage, and guarded downgrade refusal for new exact
  reversals. Zero failures/errors/skips, 1.56 seconds. The independent temporary
  PostgreSQL database contained only synthetic fixtures; no real payments ran.
- A separate **native logical backup/restore drill passed on the rebuilt runtime**:
  current schema, Unicode/foreign-key/sequence fixture, actual dump and
  transactional restore, sentinel/revision checks, 93 table counts and 90
  sequence states matched. Exact target cleanup independently returned zero
  remaining targets. This was same-disposable-cluster proof, not production
  disaster recovery, retained-artifact or ownership/ACL restoration acceptance.
- **67 dependency/PDF/deployment/compliance regressions** passed on rebuilt
  Python 3.12.13 runtime, including valid uploads and hostile-input rejection.
  Frontend production/full graph, Playwright and Python constraints audits report
  no known vulnerabilities. Frozen pnpm 10.4.1 installation and pip check pass.
- **2,748 whole-backend tests passed**, zero failures/errors, 74 skipped and
  41,896 warnings in 471.81 seconds on the rebuilt Python 3.12.13 candidate.
  The skips require explicit disposable PostgreSQL URLs; this SQLite result
  does not count them as passes. The separate native selection above covers
  69 of those 74; the five exact-billing cases complete separate native coverage
  of all 74 skipped test identities. This is not one combined production run;
  the earlier selection's dependency boundary is stated above. Existing warning
  debt is not declared resolved.
  Prior broad runs and corrected failures remain in the evidence folder.
- An independent read-only dependency-patch review found no concrete bypass or
  regression in the scoped changes. Runtime versions, transitive resolution,
  PDF guard compatibility and active installation pins were checked; this is
  not a security review of the whole dirty working tree or deployed service.

Evidence is task-local, outside Git: `outputs/completion-20260919/`, including
`browser-patched-final/`, `postgres/`, `postgres-exact-billing/`,
`postgres-restore/`, dependency regressions and full-backend reports.
Disposable database containers were removed after
verification, discarding only their newly created synthetic tmpfs data. Existing
databases, accounts and volumes were preserved.

Connected Google reads on 2026-10-14 confirmed the existing plan/model identities
and both files' **anyone-with-link reader** permissions with `allowFileDiscovery:
false` (link access, not public discovery). The financial model's previously
inspected structure has eight native tabs and seven charts; this does not
reverify every formula, link or full-document layout. Sections 1.5 and 10.1 of
the existing business plan were updated with revision-guarded Google Docs
requests and read back: the current component and knowledge coverage and the
latest local verification results are reflected. The financial spreadsheet,
sharing permissions and document identity were not changed; no Drive file was
duplicated or deleted.
The older plan ID remains unavailable (404) and was not acted on.

### Remaining completion work and decisions

1. Build and verify the remaining component-specific inputs/reasoning, individual
   knowledge content, typed record relations, evidence-led lifecycle/confidence,
   semantic conflicts, downstream propagation and history review. Preserve the
   complete [architecture audit](VENTURE_ARCHITECTURE_GOAL_AUDIT.md) scope.
2. Confirm the legal operator/privacy contact, controller policies and processor
   approvals before publishing the production privacy notice. These details were
   requested; they have not been invented from a username or company nickname.
3. Identify the intended real deployment and immutable ID of the nominated
   existing user before enabling the company catalogue. No QA substitute.
4. Complete remaining business-plan content and source checks; preserve detailed
   financial assumptions and calculations in the existing linked spreadsheet.
5. Complete full release/browser/container/license evidence and actual operator
   acceptance. Publication, Git commits/merges, paid provider/payment activity,
   account grants and production recovery require their applicable authorization.

At the historical checkpoint recorded in this release-plan entry, no commit,
push, merge, production deployment, provider/payment operation or live access
grant was performed. Subsequent branch consolidation and documentation commits
are recorded above. Local verification does not complete all assignments or
establish that the application is production-ready.

## Recovered instruction register — 2026-09-13

Robert explicitly reaffirmed the recovered messages as instructions for
Changepreneurship to execute. This register restores their requirements to the
active project handoff. It does not mean all requirements have been implemented.
Assistant suggestions remain proposals unless the user adopted them; short
continuation/approval messages apply to their original task, not unrelated work.

The recovery covers **17 user messages**, including three answers to questions,
from 6 September 2026, 00:00 Europe/Amsterdam, until the first missing-history
report on 12 September at 14:39. The complete attachment and 118 assistant
responses/progress messages are retained separately. This is coverage of the
available local task source, not proof that every account/device was recovered.

Private originals are outside Git in the task workspace:
`outputs/history-recovery-20260912/Prompts-vanaf-6-september.md`,
`Bijlage-productopdracht.md`, `Gesprek-vanaf-6-september.md`, and
`bronextractie.json`. Prompt numbers below match that recovery, including its
timestamps and source-line references. Do not copy raw conversations, private
document links or financial payloads into the public repository.

Status labels: **recorded complete** means the recovered transcript reports
completion, not a new live-provider verification; **local** means implementation
and dated local evidence exist; **open** means follow-up or acceptance remains.

| Prompt | Recovered instruction | Reconciled status / continuation |
| --- | --- | --- |
| 1 | Continue the ongoing product development. | Continue the existing architecture scope; not a fresh duplicate website task. See [architecture audit](VENTURE_ARCHITECTURE_GOAL_AUDIT.md). |
| 2 | Align a comprehensive business plan, professional website and genuinely working software; preserve progress and prove the release. | **Open umbrella assignment.** The full attachment remains authoritative for scope; the checklist below preserves its acceptance obligations. |
| 3 | Allow the existing plan to remain viewable by anyone with its link, including approved confidential additions. | **Live metadata confirmed 2026-10-20:** anyone-with-link reader; `allowFileDiscovery: false`. Not permission to put its contents in public code or broaden other files' access. |
| 4 | Continue updating the same business plan. | **Recorded complete for that increment.** Preserve the existing document identity; subsequent alignment remains ongoing. |
| 5 | Replace dense plan tables with professional visuals. | **Recorded complete for that increment.** Later financial migration supersedes duplicated financial tables/charts in the plan. |
| 6 | Keep the existing Changepreneurship visual style. | Navy/turquoise with calm white backgrounds remains the requirement; see [current UI design/evidence](UI_UX_OVERHAUL.md). |
| 7 | Move detailed finances to a visual Google spreadsheet linked to the business plan. | **Recorded migration, live bounded check 2026-10-20:** existing eight tabs, seven chart definitions, reciprocal links and218 arithmetic comparisons confirmed. Keep detailed calculations there and a concise summary in the plan. Assumption/accounting, whole-workbook and rendered-visual acceptance remain open; no model inputs/formulas changed. |
| 8 | Approve the browser-import alternative for that spreadsheet. | Historical approval of that import, not a new upload request. |
| 9 | Confirm the upload prerequisite was ready. | Historical continuation context; do not repeat the import. |
| 10 | Let anyone with the financial spreadsheet link view it. | **Live metadata confirmed 2026-10-20:** anyone-with-link reader; `allowFileDiscovery: false`. Preserve viewer-only intent. |
| 11 | Continue after the financial migration. | Continue remaining product obligations; do not create a second model. |
| 12 | One website containing the landing, access to the tool, and an overview of important company files using the supplied intranet as context. | **Local:** public website, authenticated app and `/resources` exist. Real private-catalogue acceptance remains open; see [hub contract](PROJECT_RESOURCE_HUB.md). |
| 13 | Continue the document centre. | Same hub work, not a separate feature or duplicate catalogue. |
| 14 | Give the nominated existing account access to internal documents. | **Open:** verify its immutable ID in the target database before granting the scoped access. The exact nomination and fail-closed requirements are in the hub contract; no substitute QA account. |
| 15 | Compare the older plan, consolidate relevant content into the current plan, then remove the old version. | **Recorded complete:** targeted additions and recoverable removal reported on 6 September. Do not repeat the deletion or reintroduce the retired catalogue link; live Drive state was not rechecked here. |
| 16 | Assess whether V13 still contains relevant material. | **Recorded complete as an assessment, not an import.** Candidate knowledge, question examples, writing assistance and funding-overview ideas remain proposals for scoped validation. Do not import fake integrations, unsupported scores or unverified book summaries. |
| 17 | Overhaul the entire UI/UX into a modern, clear, structured, gradually guided experience. | **Local implementation and dated QA recorded:** see [overhaul report](UI_UX_OVERHAUL.md). No publication, full later-stage acceptance or live-provider acceptance implied. |

### Full product assignment that remains in force

The first release is a measurable milestone, not a silent reduction of the
existing 44-component / 13-foundation architecture scope. Preserve these duties
from prompt 2 and its original attachment:

- Inspect existing code, project decisions and actual Google Drive sources before
  replacement; update the existing plan identity rather than creating duplicates.
- Maintain the plan's executive summary, vision/goals, problem, audience/use
  cases, value proposition, dated market/competitor evidence, positioning,
  pricing, acquisition/sales, onboarding/retention/support, capabilities and
  release limits, technical feasibility/dependencies/scaling, organisation and
  operations, privacy/security/licensing/legal issues, risks and validation,
  priorities, dependencies, milestones and measurable success criteria.
- Keep three-year pessimistic/base/optimistic costs, revenue, cash requirement
  and break-even traceable to explicit assumptions in the linked spreadsheet,
  following prompt 7. Preserve the separate five-year vision. Forecasts are not
  customer validation, actual revenue or approved financing.
- Provide a truthful, accessible mobile/tablet/desktop website: audience,
  problem, usage, capabilities, limitations, pricing where applicable, real
  product examples, FAQ/support and a working entry to the application.
- Complete actual interface/backend/persistence/authentication and necessary
  integrations; verify save/reload, errors, access boundaries and principal
  end-to-end outcomes. No simulated delivery, fabricated metrics or fake saves.
- Keep plan, website and software aligned as implementation changes. Record
  decisions, source links, checks and outstanding work durably. Proceed with
  safe in-scope work, preserving existing work and external approval boundaries.
- Deliver checked plan/site/tool links, operational/configuration/recovery
  guidance, verification evidence and explicit remaining limitations. Distinguish
  local tests, preview, publication and production acceptance.

### Resume order and non-replay boundaries

1. Read this register and the linked architecture, hub and UI evidence. Recheck
   current code/runtime before treating dated test results as current proof.
2. The two documented later-stage backend follow-ups are repaired locally in
   the development increment below. Continue complete relevant venture-flow
   acceptance; neither these regressions nor clean route renders prove every
   outcome across all seven stages.
3. Verify the nominated real account and private catalogue in the intended
   environment before completing hub access. Keep access closed while unresolved.
4. Reconcile remaining business-plan inputs, current source research and the
   existing spreadsheet against product changes, retaining their identities.
5. Complete the release gates below: supported-runtime coverage, PostgreSQL
   upgrade/concurrency/restore, security/privacy/licensing and operator readiness.
   Provider/payment tests and publication require their applicable approvals.

Do not recreate the old plan, duplicate the financial model, bulk-port V13,
expose frameworks as a compulsory founder curriculum, or replay completed
external mutations merely because a conversation disappeared. These are not
newly approved tasks. Recovery itself made no product/runtime, Google Drive,
account, permission, Git publication or native Codex-index changes.

## Development execution — 2026-09-13

Robert subsequently requested actual development from the restored instructions.
This increment implements part of prompts 2 and 17 (working persistent product,
truthful guided progress), rather than only recording them. The umbrella scope
and external gates remain open.

- Action-loop completion reads the real owner-scoped action model. A recorded
  negative outcome still counts as learning-loop use, not business success.
- Financial tracking saves a new JSON value, so repeated updates survive a
  database reload without dropping existing analysis. Invalid/nonfinite amounts,
  negative savings, invalid booleans and overflowing calculations are rejected.
  Zero savings/runway remains valid recorded data, not evidence of readiness.
  Malformed legacy analysis is preserved and requires review before updating.
- The financial graduation check uses the latest owned persisted runway record,
  not a nonexistent profile model or another user's/historical profile.
- Graduation requires all canonical phase validations and three core approvals.
  Seven supplementary points cannot override required phase, approval, blocker
  or final-decision gates; failed evaluation is not a successful check.
  STOP, PIVOT, PAUSE and unknown decisions do not pass the operating criterion.
- Workspace roadmap preview reuses the canonical Brain decision's roadmap,
  including the appropriate closure/review plan rather than a generic operations
  plan. Unfinished journeys do not gain a roadmap. Missing/unknown final decisions
  require review instead of defaulting to ready-to-operate.

Verification: **114 backend tests passed**, including **55 new regressions**,
with zero failures/errors/skips. Suites cover the new persistence/HTTP paths,
existing post-journey decisions, authentication and action authorization.
Initial regressions reproduced missing-model errors, invalid financial
handling, absent roadmap preview and unsafe graduation outcomes before repair.
An independent read-only source review was performed. `git diff --check` passed.

Tests use Python 3.12.13 in a disposable container with read-only source mount
and in-memory SQLite fixtures, not the live user database. The run reports
592 warnings; this is not a warning-clean or full backend-suite claim. Machine
evidence is outside Git at task-relative
`outputs/development-recovery-20260913/backend-regressions.xml`.
No browser/UI retest, PostgreSQL upgrade/restore, live provider/payment call,
production account grant or deployment was performed for this backend increment.
The earlier UI report retains its historical verification boundary.

## Earlier milestone record — 2026-09-06

The sections below preserve the earlier milestone snapshot, not current live
claims. The recovered register above supersedes its stale financial-table and
document-deletion status. Later UI verification is owned by `UI_UX_OVERHAUL.md`.

## Purpose and source of truth

**Venture-building simplified.** Changepreneurship connects venture facts,
evidence, decisions and next steps. Business frameworks belong in the Brain,
not in a compulsory curriculum presented to the founder.

The current assignment adds business-plan, public-site and working-product
alignment. It does not cancel the larger 44-component, 13-foundation and complete
concept-content scope in [the architecture audit](VENTURE_ARCHITECTURE_GOAL_AUDIT.md).
The narrower release below is a milestone, not a replacement completion target.

An existing product-specific business plan has been found and read in Google
Drive, with older plans and a historical forecast inspected for relevant context.
Preserve its original document identity. Private links, financial assumptions
and business-plan staging remain outside this public repository. The owner has
explicitly approved the existing sharing setting and confidential plan additions.
The original plan has now been updated in place; its sharing setting is unchanged.
No plan was duplicated or deleted.

## First coherent release boundary

A founder can understand the public offer, register/sign in, complete a relevant
intake, open the venture workspace, record and recover facts, connect evidence,
review a target/economic/cash/test scenario, and return to a justified next step.
Changed sources and conflicting writes must retain the draft and request review.
Existing assessment and team paths remain available; do not replace them merely
to make a new marketing narrative fit.

The current milestone is not an autonomous company builder. Investor matching,
complete component reasoning, automatic legal compliance, provider/payment
acceptance and a production external-action loop must not be advertised as done.
A subsequent approved external-action release still requires real operator,
recipient, provider, consent, cost and delivery evidence. No public release until
the security, privacy, billing, migration and recovery gates pass.

## Execution sequence

1. Completed: resolve the owner's sharing choice and update the same Drive plan.
   Preserve prior strategic decisions; distinguish corrections from proposals.
2. Reconcile current capabilities and pricing with source code, not old test
   counts or roadmap descriptions. Keep private finances outside public docs.
3. Complete three-year scenarios with explicit assumptions, cash timing,
   sensitivity and break-even; retain the existing five-year vision separately.
4. Repair the public entry path: modal keyboard access, accessible privacy
   information before registration, honest language and deployment limits.
5. Align intake and Builder entry with the next relevant venture decision.
   Initialize component selection, saved inputs, version and result together;
   never redirect an already edited draft because a recommendation changes.
6. Verify website -> real isolated registration -> intake -> saved venture ->
   evidence -> review -> sign-out/sign-in -> recovery at mobile/tablet/desktop.
7. Complete full supported-runtime tests, native PostgreSQL upgrade/concurrency/
   restore, privacy/auth boundaries, dependency/license checks and operational
   readiness. Historical passing counts are not containing-candidate proof.
8. Prepare hosting/domain/secret configuration and release rollback. Publication,
   real provider/payment activity and new spending remain explicit approvals.

## Acceptance and evidence

| Outcome | Required evidence | Current state |
|---|---|---|
| One maintained business plan | Existing identity, revision-safe edit, native readback, owner-approved sharing | Targeted update completed; identity, source links, financial table and unchanged permissions verified |
| Truthful public offer | Every promise maps to code and tested flow | Existing landing retained; independent route audit completed |
| Accessible entry | Keyboard containment/return focus, mobile dialog reachability, public privacy notice | Bilingual landing/auth flow verified at 390px; modal reachability verified at 390/1280px. Privacy notice content remains open pending factual controller/contact/retention details |
| Coherent first value | Real isolated end-to-end browser proof from public entry | Local synthetic first-value journey passed at 390/768/1440px against an isolated ephemeral SQLite API; native PostgreSQL/hosted acceptance remains separate |
| Safe persistent work | Scope/version/source checks, history, recovery and PostgreSQL evidence | See architecture audit; native PostgreSQL gate open |
| Commercial operation | Reconciled actual usage and signed payment/provider events | Local exact billing implemented; external acceptance open |
| Public availability | Verified live URL/TLS, operator runbook, release/restore evidence | No new publication authorized or performed |

## Resume here

Latest local frontend verification: **629/629 unit tests**, ESLint, production
build to a separate temporary directory, bilingual landing/auth at 390px, and
the synthetic first-value browser journey at 390/768/1440px all pass. The browser
journey uses an isolated ephemeral SQLite API; see the continuation-verification
record for exact boundaries and the hosted-main CI status. Do not mistake local
browser/API evidence for production acceptance.

The private forecast check passes three scenarios over three years, reconciles
the exact 2.5x formula and reproduces the existing base-plan totals. Its cash
assumptions and remaining monthly/actual-accounting gaps are explicit. It is not
provider billing acceptance or an approved financing plan.

The authorized Drive content update is complete:
product/billing status, motto, release sequence, source notes and three-year
scenarios now reflect the inspected candidate and explicit assumptions. The
existing five-year base numbers and original native tables are preserved. The
financial model was rerun successfully. Native readback verified all nine scenario
rows and the new source links/date chip. PDF export and targeted page inspection
succeeded; a full-document visual pagination audit was not performed. Remote
`main` and branch/PR state are refreshed in the continuation-verification record;
no code was merged, pushed, publicly deployed, or permission-mutated in this
continuation. Remaining business inputs and legal/competitor review are still
open. The local preview `http://127.0.0.1:5184/` is not counted as production.

Read this file, `VENTURE_ARCHITECTURE_GOAL_AUDIT.md`, `WEBSITE_HANDOFF.md`,
`ACCEPTANCE_TESTS.md`, and the private task status outside the repository.
Refresh file state and test results before extending claims. The private staging
location for this task is `outputs/private-changepreneurship-product-plan/` in
the task workspace, not inside the Git worktree. Do not copy it into public docs.

No customer study, demand validation, revenue, institution agreement or production
readiness is implied by this plan. Research proposals and forecasts are not facts.

## Continuation verification — 2026-10-14

- Rechecked GitHub directly: remote `main` is `340b256490c57aa8fbbb17781ccfda9b57acd616`,
  with 29 remote branches and 28 open pull requests. The local checkout is a
  detached ancestor two commits behind; those two upstream commits only add
  Dependabot configuration and clarify the Hetzner deployment target. The
  latest CI/SBOM runs on `main` (2026-10-13) fail on stale vulnerability pins
  and an E2E image build pinned to Alpine package revisions no longer available
  in its configured repository. CI reports two high frontend advisories
  (`nanoid` 3.3.17 and `source-map-js` 1.2.1) and 17 backend findings across
  `pip`, `pypdf`, `urllib3` and Werkzeug. The current dirty worktree contains
  corresponding updated package pins and Alpine revisions, but these changes
  have not been published or run through hosted CI, so the remote failures are
  not yet proven fixed. PR #102 has all checks green but remains a draft; PR #97
  has all checks green but changes 19 files (202 additions/155 deletions) and
  its title says Python 3.15 while its branch/body say 3.14. Neither was merged,
  and no remote branch was deleted; all 28 non-main heads are associated with
  open PRs and should be preserved until those PRs are resolved.
- Rechecked the live canonical Google Doc (`11IDYXsJEbr3uaI7Mmz6pYQop78KOH9JnDmhc3M0uZ50`)
  for legal entity, registration, privacy contact and retention facts. It does
  not supply verified controller/contact/registration details or an operational
  retention schedule; retention appears as a future Trust Center topic. No
  factual privacy notice or account grant can be completed from that plan alone.
- The opt-in `@first-value` Chromium journey completed **3/3** times at 390,
  768 and 1440px against a dedicated loopback Flask API on ephemeral SQLite.
  Each run used a unique synthetic account and exercised registration,
  onboarding, component/evidence saves and readback, foundation review,
  sign-out/sign-in, and recovered inputs/source selection. API traffic was real
  within this isolated local stack; provider/action execution was blocked. The
  dedicated processes were stopped and the disposable QA database was removed
  after collection. This closes the local browser-journey gate only; it does not
  establish native PostgreSQL, hosted CI, production, provider or operator
  acceptance.
- The test's expected public-entry CTA now matches its explicitly selected
  English locale, and the visible builder-page assertion allows the actual
  authentication/onboarding route time to settle (15s) without bypassing the
  route or weakening save/readback assertions.
- Re-ran the complete frontend verification on this worktree: **629/629 unit
  tests passed**, ESLint passed, and Vite produced a successful production build
  (2,243 modules; existing 571.21 kB largest-chunk warning). The build was
  directed to a unique temporary output rather than replacing the already-dirty
  tracked `dist`; Windows denied cleanup of that generated directory, which
  remains at `%TEMP%\cp-build-check-7818550c4c994f28aa68d61df6755a69`. The local
  `pnpm` command is version 11.25.0 while this package pins 10.4.1; v11 ignores
  the package's `pnpm.overrides` settings and attempted a dependency refresh,
  which safely aborted before removing `node_modules`. The direct Node test,
  ESLint and Vite commands above used the already-installed project tools.
- The selected bilingual landing/authentication flow was rechecked in the local
  Chromium browser at 390px: **1/1 passed**. EN/NL switching updates page and
  modal copy, persists through reload, and switching inside the modal preserves
  the in-progress registration form. The preview is running at
  `http://127.0.0.1:5184/`. The optional no-global-login Playwright mode had a
  stale hard-coded session-state path; its project config now uses an empty
  session when that mode is explicitly selected.
- Rechecked all **13 distinct `@landing` Chromium cases** against a fresh Vite
  server at `127.0.0.1:5184`: 12 passed in the first run; the remaining 1440px
  case timed out only on its first cold `page.goto`, then passed when rerun alone
  (12.8s). This is Playwright evidence because the in-app Browser skill is not
  available. EN/NL selection, persistence, page/modal language, form preservation,
  keyboard focus, FAQ interaction and 320–1536px overflow checks passed. Desktop
  and mobile screenshots were inspected. The temporary preview was stopped;
  generated Playwright reports/screenshots remain in the system temp directory
  because shell cleanup was blocked by policy.
- Refreshed the plan and financial model to the latest comparable 2024 business-
  demography series: CBS reports 2,424,297 active Dutch enterprises and 197,710
  births (2024 provisional); Eurostat reports 34 million active EU enterprises
  and 3.5 million births. The spreadsheet now labels both cohorts as 2024 and
  links both official sources. Its formula-driven Dutch universe/SAM now reads
  197,710 / 49,428 users and €71.18m / €17.79m annual envelopes respectively;
  the €360 and 25% inputs remain unvalidated assumptions, not demand evidence.
- Re-read the current canonical Google Doc and linked native Google Sheet. Kept
  both existing identities and reciprocal links. Updated one stale product
  readiness paragraph in the plan using the current local architecture audit:
  36 component-specific evaluation paths across 35 of 44 components (9 remain
  generic-only), and 162 source-checked concepts across 182 of 2,454 source-index
  rows (2,272 remain index-only). The update was revision-guarded and read back.
- Financial formulas remain consistent with the plan's Year 5 snapshot:
  €12.30m revenue, €1.719m EBITDA, €1.515m year-end monthly usage revenue,
  and 53.0% blended gross margin. The bounded eight-tab audit found no formula
  error values. Updated the spreadsheet Sources tab cell C8 to record the
  2026-10-14 financial cross-check while preserving cell formatting, model
  formulas and chart structure. The spreadsheet API response read back the new
  value and the existing wrapped, merged C:H source-note layout; a rendered
  visual check was not completed because the browser-control call timed out.
- The previously supplied older document ID still returns Drive 404. No second
  deletion was attempted; project history records that the old plan was already
  moved to Drive's bin at the owner's request. No sharing permissions changed.
- The live nominated username remains unverified against a target account
  database; no resource-centre access was granted. The old document-centre
  account gate remains open.
- Earlier aggregate-run status at the start of this continuation: one background run ended
  with its log at 84% and no pytest summary or traceback; a subsequent
  foreground session reached 27% before its session handle disappeared. Neither
  run is counted as pass or failure. Existing focused Python 3.12 evidence is
  866 passed plus 51 subtests across component/knowledge/recovered-journey tests,
  resource access, exact credit and purchase reversals, deployment/release
  guards, Stripe checkout, dependency-lock checks, and AI-provider/privacy-
  failure behavior. Four additional bounded venture-domain batches completed:
  964 passed across advantage through customer-success; 460 across knowledge,
  discovery, economic decisions/register, environment, experiments, external
  relationships, goals and governance; 881 across identity, IP/innovation,
  kernel, market, marketing, offering, operations and organisation/people; and
  792 across planning, purpose, quality, sales, stakeholders, strategy, supply
  chain, technology architecture, value streams and value. Each produced a
  complete pytest summary with zero failures. Those four batches add 3,097
  passing executions, not necessarily unique tests, and report 144,204
  `datetime.utcnow()` deprecation warnings. Earlier focused groups overlap, so
  totals must not be presented as unique coverage. These scoped passes do not
  replace the aggregate result below.

- The complete backend aggregate subsequently finished on this candidate:
  **5,910 passed, 75 skipped, and 42 subtests passed** in 4,622.13 seconds;
  the independently captured process exit code is **0**. Full output is in
  `outputs/backend-aggregate-2026-10-14.stdout.log` and the exit code in
  `outputs/backend-aggregate-2026-10-14.exitcode`. The run reported 173,282
  existing `datetime.utcnow()` deprecation warnings. The skipped tests and
  native PostgreSQL, hosted CI, provider-account, live deployment and
  operator-acceptance gates remain open. Counts are overlapping executions,
  not unique test cases.

- Subsequent performance/learning increment: the new component connects
  question, measure, intended change, source, method, scope, limitations,
  privacy boundary, review date and follow-up without producing a success score,
  causal claim, verified-impact claim or individual performance assessment.
  It reuses the versioned component registry, source ledger and typed relation
  graph. Two previously documented concepts receive component-specific CDC
  evaluation applications; KPI and impact-measurement knowledge reuse their
  existing goal and ethics/impact source records. Coverage now stands at **37
  component-specific evaluation paths across 36 components**, with **8 of 44
  generic-only**, and **164 documented concepts across 184 of 2,454 index
  rows** (2,270 index-only). Source values were read from the live local
  `VentureKnowledgeCatalog.documented_coverage()` result.
  Verification: **148 backend tests passed** across the new performance tests,
  shared component coverage, governance, discovery and architecture suites;
  the full frontend suite passed **597/597**; targeted ESLint passed; an
  isolated temporary production build transformed 2,179 modules. The backend
  selection reported 11,672 existing `datetime.utcnow()` warnings; the build
  retains the existing 571.20 kB shared-chunk warning. No dedicated interactive
  browser/API test was run for this editor. The earlier 5,910-test backend
  aggregate predates this increment and must not be described as validating it.
  Native PostgreSQL, hosted CI, provider-account, live-deployment and operator
  acceptance remain open at that historical checkpoint; no commit, push, merge
  or deployment was performed in that specific increment.

## Follow-up verification — 2026-10-14: risk, controls and response

The `risk_control_audit` component now has a founder-facing English/Dutch
register for uncertainty, scope, possible consequences, existing measures,
accountable review role, warning signal, response/fallback, remaining
uncertainty and dated/source-backed reported conditions. Planned risk records
are not treated as reports; a reported condition needs its own scope, date,
interpretation limits and current linked source. ISO 31000 concepts remain
internal; NIST SP 1314 is used only as bounded information-security/privacy
response context. Founder UI stays framework-free. See
[the risk/control scope](VENTURE_RISK_CONTROL.md) for source limits.
It calculates no likelihood, impact or aggregate risk score; verifies no
control, audit or compliance claim; and never authorizes risk acceptance or
executes continuity actions.

Local source coverage now reads **38 component-specific evaluation paths
across 37 of 44 components**, leaving **7 generic-only**; **168 documented
concepts cover 188 of 2,454 rows**, leaving **2,266 index-only rows**. The
documented counts were read from `VentureKnowledgeCatalog.documented_coverage()`.
New focused tests cover the strict register, source/date rules, private
knowledge boundary, component relation registration and versioned API round
trip. Verification: **7 risk-control backend tests passed** after the final
finding-state validation change; the broader six-module backend regression had
**153 passed** before that final narrow change, and the risk/knowledge modules
had **12 passed** after source-scoping updates. The frontend suite passed
**601/601**, targeted ESLint passed, and an isolated production build transformed
2,187 modules successfully (retaining the existing 571.20 kB shared-chunk
warning). No dedicated interactive browser/API test was run for this editor.
These are local checks, not release or live acceptance. PostgreSQL, hosted CI,
deployment, provider/payment and operator gates remain open. No external system
was changed and no commit/push/deployment was performed.

## Follow-up implementation — 2026-10-14: security, privacy and continuity

The `security_privacy_resilience` component now has a founder-facing
English/Dutch register for the area and data in scope, current safeguards,
accountable review role, known gaps, planned responses, source/evidence,
review date and follow-up. A plan is kept distinct from a reported event or
exercise; reports need their own scope, date, interpretation limits and linked
evidence. The Brain can link this component to related venture components and
owner-scoped evidence while keeping security/privacy frameworks and specialist
terminology out of the founder workflow. See
[the security/privacy/continuity scope](VENTURE_SECURITY_PRIVACY.md).

Source use is deliberately bounded: NIST CSF 2.0 and the NIST Privacy Framework
provide high-level voluntary outcome/risk context, not controls, certification,
legal compliance or a privacy assessment. NIST SP 800-34 Rev. 1 is presented as
an older, federal-information-systems contingency-planning reference, not as a
current or universally suitable recovery procedure. The editor does not assess
security posture, certify controls, handle alerts, execute incident response,
activate fallback plans or verify recovery.

Local knowledge coverage now reads **39 component-specific evaluation paths
across 38 of 44 components**, leaving **6 generic-only**; **172 documented
concepts cover 192 of 2,454 source-index rows**, leaving **2,262 index-only
rows**. Counts came from `VentureKnowledgeCatalog.documented_coverage()` and the
component evaluation catalogue.

Verification for this increment: **80 backend tests passed** across the new
security/privacy component, source knowledge, risk and architecture regression
selection; the complete frontend suite passed **605/605**; targeted ESLint
passed; an isolated temporary production build transformed **2,195 modules**.
The build retains the existing 571.20 kB shared-chunk warning. Backend output
reported existing `datetime.utcnow()` deprecation warnings. No interactive
browser/API test was run specifically for this component, so rendered and
authenticated end-to-end acceptance remains unverified. These local results do
not close native PostgreSQL, hosted CI, provider/account, live deployment or
operator-acceptance gates. Existing dirty and untracked work was preserved; no
commit, push, merge, deployment or external system change was performed.

## Follow-up implementation — 2026-10-14: ownership and rights

The `ownership_rights` component now gives founders a scoped place to describe
proposed or reported ownership arrangements, roles and contributions, economic
and decision terms, change/transfer questions, human accountability and review.
Plans remain distinct from reports. Reported observations require dates,
interpretation limits and appropriately scoped evidence. Existing component
connections and the versioned owner-scoped register connect this context to
venture identity, governance and finance while keeping source frameworks
internal. See [the ownership-rights scope](VENTURE_OWNERSHIP_RIGHTS.md).

The implementation does not establish title or entitlement, verify signatures
or agreement execution, calculate share allocations/cap tables/dilution, decide
tax or compliance, or provide legal/financial advice. OECD corporate-shareholder
principles supply bounded internal context only, not local law or a universal
venture structure. This increment's focused backend selection passed **64
tests**; the complete frontend suite passed **610/610**; targeted ESLint passed;
and an isolated production build transformed **2,203 modules**. The existing
571.20 kB shared-chunk warning remains. Backend tests emitted existing
`datetime.utcnow()` deprecation warnings. The targeted Playwright check also
passed for switching to Dutch, reloading with the saved preference, opening
registration, and changing the same modal back and forth between Dutch and
English at mobile width. PostgreSQL, hosted CI, authenticated API, deployment
and operator review remain separate gates.
The landing page already has a persistent English/Dutch switch, and the auth
modal reads the same locale; that user-selected direction is therefore already
reflected in the current implementation. Existing dirty work is preserved; no
commit, push, merge, deployment or external system change is performed.

## Follow-up implementation — 2026-10-14: physical footprint

The `physical_footprint` component adds a founder-facing, bilingual register for
operating settings, broad geography, work patterns, access and inclusion,
physical resources, utilities/materials context and continuity assumptions.
Plans are distinct from dated reports; reports require current evidence, dates
and interpretation limits. It connects to the canonical component relation
register and owner-scoped versioned API. See the
[physical-footprint boundary](VENTURE_PHYSICAL_FOOTPRINT.md).

Its internal source context is limited to corporate boundary and purchased or
value-chain inventory questions in GHG Protocol material, checked 2026-10-14
while standardization work was underway. The product does not calculate a
physical or greenhouse-gas footprint, compile an inventory, verify a facility,
assess accessibility or safety, establish resource availability, or determine
environmental or legal compliance. It discourages exact private addresses and
other sensitive site details.

Verified local catalog counts after this increment: **41 component-specific
evaluation paths across 40 of 44 components**, leaving **4 generic-only**;
**180 individually documented concepts map to 200 of 2,454 index rows**, leaving
**2,254 index-only rows**. Historical entries above record their own dated
counts; these are not retroactively changed. Runtime acceptance, live database,
hosted CI, deployment and operator review remain separate gates.

Focused local verification for this increment: **12 backend tests passed** across
the physical-footprint and ownership component selections; the full frontend
suite passed **613/613**; targeted ESLint passed; and an isolated production
build transformed **2,211 modules**. The existing 571.20 kB shared-chunk warning
remains. Backend output includes existing SQLAlchemy `datetime.utcnow()`
deprecation warnings. No live browser/API, PostgreSQL, hosted CI, deployment,
or operator acceptance was run for this physical-footprint increment.

## Follow-up implementation — 2026-10-15: explicit no-agreement alternative

The external-relationship register now includes the plain-language prompt “If
no agreement is reached, what is your best alternative?” Only this dedicated
founder-reported field activates the source-bound internal BATNA concept;
generic dependencies or alternatives do not. When a proposed or selected
relationship has a planned arrangement but no alternative, the review asks in
plain language what the venture would do if it does not proceed. The evaluator
records an alternative as founder-reported but never assesses its feasibility,
ranks it, infers a counterparty view, or changes readiness. Framework
terminology remains out of the founder-facing prompt and action.

Verification: the focused frontend draft-preservation tests passed **4/4**. A
direct backend check under an ephemeral Python 3.11 environment verified the
positive/negative activation boundary, source-catalogue binding and plain-language
next-action trigger. The focused
pytest suite did not complete in this environment, so this does not establish
full backend integration, browser behavior, or production acceptance. No
database migration, external service change, commit, push or deployment was
performed.

## Follow-up audit — 2026-10-15: bilingual UX and business-plan alignment

The selected direction—fully bilingual public landing page with a visible
language switch—was already implemented. A focused Chromium suite passed
**13/13** across 320, 390, 768, 1280, 1440 and 1536px, including locale
persistence and handoff into the authentication modal; the i18n unit test passed
**1/1**. This was a local Vite UI-only run without a backend, so it did not test
registration, authentication, API persistence or deployment.

On 15 October, the i18n unit test was rerun (**1/1**) and the specific Chromium
scenario for switching to Dutch, persisting through reload, opening the signup
modal and switching both ways without closing it passed again (**1/1**) against
a temporary local Vite server. The code already matched the selected direction,
so no duplicate UI change was needed. This still does not test a live backend,
account creation, authenticated persistence or production deployment.

The existing Google business plan was updated in place using a required-revision
write and read back. Sections 1.5 and 10.1 now report the 15 October source audit:
**44/44** component-specific evaluation paths, **202 concepts across 222/2,454
index rows**, and **2,232 index-only rows**, while clearly distinguishing local
unpublished work from GitHub `main`. The public pricing snapshot now reflects
official LivePlan and Upmetrics pages checked 15 October; CBS's provisional
2024 totals and Eurostat's 1 October 2026 release were confirmed against their
official sources. The remaining competitor/legal-source entries were not
comprehensively rechecked and remain open for release-stage review.

The existing financial model remains unchanged. Live metadata shows eight tabs
and seven charts; Overview outputs are formula-linked to the Forecast, Scenarios
and Assumptions tabs. The plan's Year 5 revenue, EBITDA and proposed pre-seed
snapshot agree with the displayed workbook values. This was a headline
consistency check, not a full formula audit or visual pagination review. No
sharing, identity, permission, sheet content, deployment or publication changes
were made.

## Financial-model read-only audit — 2026-10-15

A bounded read-only review scanned **346 formulas across all eight tabs**. It
found no effective formula-error values, direct blank-cell references,
unresolved cell references, dependency cycles, volatile `INDIRECT`/`OFFSET`
calls or external import/finance formulas. The workbook has seven charts in its
metadata. Read-only inspection of all seven chart editors confirmed these
source ranges and chart types:

- Overview — revenue, column, `C57:D61`; EBITDA, line,
  `C57:C61,E57:E61`; cash before funding, line, `C65:F68`; pre-seed allocation,
  column, `C73:D78`.
- Forecast — revenue by channel, line, `C34:E39`; operating expenses, column,
  `C35:C39,F35:F39`.
- Economics — contribution and gross margin, line, `C46:E51`.

The ranges align with the corresponding visible label/value tables and five-year
forecast series, except cash before funding which deliberately shows three
scenario years. Visual review showed the Overview charts side-by-side and the
forecast/economics charts rendered with their titles and axes. No workbook
values, formulas, chart settings, access or sharing were changed.

This does not establish sensitivity behavior after changing assumptions,
independent financial-model correctness, or acceptable page breaks for all
users. Read-only print preview showed 15 pages for the Economics tab at its
100% default scale, two pages when temporarily previewed “Fit to width,” and 36
pages for the whole workbook at “Fit to width.” The preview was cancelled; no
printing or workbook changes occurred. A full per-tab pagination/accessibility
review remains open. The spreadsheet remains the authoritative detailed
financial model.

## Verification refresh — 2026-10-15

Re-ran the complete frontend unit suite against the current local worktree:
**630 tests passed, 0 failed**. ESLint completed with exit code 0. A Vite
production build completed successfully to a fresh directory under the system
Temp folder, transforming **2,243 modules**; this avoided replacing the dirty
repository `dist/` tree. The existing largest-chunk warning remains at about
**571.21 kB** before gzip. These results cover the local frontend only; they do
not establish backend integration, hosted CI, PostgreSQL, authenticated
browser/API behavior, deployment, payment/provider operations or operator
acceptance. The previously recorded landing-specific browser checks remain
local Vite-only evidence.

The complete backend suite was also run in an isolated Python 3.12 environment:
**5,970 passed, 75 skipped, 42 subtests passed, 0 failed**. Pytest reported
**174,881 warnings**, including `datetime.utcnow()` deprecations; this volume
needs its own warning-triage task. The run took 3,626.27 seconds. It exercised
the local test environment only and does not establish PostgreSQL upgrade or
restore behavior, hosted CI, production integrations, deployment or operator
acceptance.

The bilingual public privacy notice now has a focused Chromium regression for
the current unconfigured-owner state. It verifies both Dutch and English copy,
the explicit “not yet a production privacy notice” warning, absent controller
and contact facts, no fabricated mail link, and mobile-width layout. The test
passed **1/1** against the temporary local Vite preview with no backend. This
proves the fail-closed presentation only; it does not supply the factual
controller, contact, retention, jurisdiction or processor approvals needed to
publish an approved production notice. No privacy values were configured.

### Knowledge coverage increment — game-theory foundations — 2026-10-15

The internal overlay now documents ten exact concepts from the previously
uncovered 54-row **Game theory and behavioural economics** family: game theory,
player, strategy, payoff, dominant and dominated strategies, best response,
Nash equilibrium, Prisoner’s dilemma and coordination game. Definitions and
venture-specific diagnostic questions were paraphrased and individually
mapped to relevant stakeholder, competition, relationship, strategy,
governance and operations components. Source checks used the
[Stanford Encyclopedia of Philosophy’s Game Theory entry](https://plato.stanford.edu/archives/sum2026/entries/game-theory/)
and [Open Yale Courses ECON 159 lectures 4 and 5](https://oyc.yale.edu/economics/econ-159/lecture-4).
The internal scope explicitly treats these as formal models, not predictions
about actual people; it forbids inferring counterpart preferences, scoring,
negotiation advice, manipulative design, collusion or competition-law
determinations. No concept is exposed as a founder-facing curriculum.

Coverage is now **212 documented concepts across 232/2,454 exact index rows**;
**2,222 rows remain index-only**. The family has 10/54 covered concepts; its
remaining concepts, behavioural-economics sources and component-specific
decision use are still open. The combined knowledge/architecture regression
selection passed **36 tests** in isolated Python 3.12.13/SQLite, with **1,429
warnings**. This validates indexing and private routing contracts, not
substantive evaluator integration, human behaviour, legal conclusions,
PostgreSQL, hosted CI or production acceptance. The already-updated Google
business plan still contains the prior 202/222 counts and has not yet been
refreshed for this increment.

### Knowledge coverage increment — behavioral decision concepts — 2026-10-15

Eleven further source-checked concepts are now attached to exact rows in the
existing 54-row **Game theory and behavioural economics** index family:
bounded rationality, behavioural economics, prospect theory, reference
dependence, loss aversion, framing effect, anchoring, availability and
representativeness heuristics, status-quo bias, and the endowment effect. The
original catalog JSON remains unchanged. Primary-source checks covered Simon's
bounded-choice model, Tversky and Kahneman's 1974 judgment paper, Kahneman and
Tversky's 1979 risky-choice model, the 1981 framing article, the 1991
reference-dependent choice model, Samuelson and Zeckhauser's 1988 status-quo
experiments, and Kahneman, Knetsch and Thaler's 1990 endowment experiments.
Primary-source links: [Simon, QJE 1955 (Carnegie Mellon archive)](https://digitalcollections.library.cmu.edu/node/48694);
[Tversky & Kahneman, Science 1974 (PubMed)](https://pubmed.ncbi.nlm.nih.gov/17835457/);
[Kahneman & Tversky, Econometrica 1979 (article text)](https://web.mit.edu/curhan/www/docs/Articles/15341_Readings/Behavioral_Decision_Theory/Kahneman_Tversky_1979_Prospect_theory.pdf);
[Tversky & Kahneman, Science 1981](https://doi.org/10.1126/science.7455683);
[Tversky & Kahneman, QJE 1991](https://doi.org/10.2307/2937956);
[Samuelson & Zeckhauser, 1988](https://doi.org/10.1007/BF00055564);
and [Kahneman, Knetsch & Thaler, JPE 1990](https://doi.org/10.1086/261737).
These works describe particular experimental or theoretical settings; their
findings do not diagnose founders or customers, establish universal behavior,
predict an individual choice, or prescribe intervention. The overlay forbids
profiling, manipulative framing, dark patterns, exploitative sales tactics and
action authorization. Vocabulary remains behind the Brain.

Coverage is now **230 documented concepts across 250/2,454 exact index rows**;
**2,204 rows remain index-only**. This family has **21/54** individually
source-checked rows: ten formal game-theory concepts and eleven behavioral
decision concepts. The new focused knowledge test and five affected
knowledge/architecture test modules previously passed **36 tests** with 1,429
existing warnings in isolated Python 3.12.13/SQLite. A finance/capital tranche
now adds seven source-checked internal concepts (time value of money, present
value, net present value, capital budgeting, incremental cash flow, debt
financing and equity financing) against exact Corporate Finance index rows.
These concepts route as private context only; no financial calculations,
default discount rate, financing recommendation, eligibility finding or legal
interpretation was added. Source checks use [HM Treasury's Green Book 2026](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026)
for time-based appraisal concepts and the [U.S. SBA investment-capital overview](https://www.sba.gov/loans/additional-funding-opportunities/investment-capital/)
for debt/equity distinctions. Their jurisdiction and purpose limits are kept
explicit; no government social discount rate is transferred to a founder.
The focused finance/knowledge regression selection passes **20 tests** with
`--noconftest`; the normal test bootstrap remains blocked in this checkout by
the branch-consolidation venv's incompatible `pypdf` private import.
Source/index integrity and internal routing are verified, not evaluator impact,
empirical behavior in this venture, expert review, PostgreSQL, hosted CI,
deployment or operator acceptance. The existing Google business plan's Sections
1.5 and 10.1 were updated under a revision guard and read back with the corrected
230/250/2,204 counts; its document identity and sharing remain unchanged.

### Full backend verification refresh — 2026-10-15

The complete local backend suite ran to completion in isolated Python 3.12.13:
**5,985 passed, 75 skipped, 2 failed, and 42 subtests passed** in 4,239.05
seconds, with 175,064 warnings. Both failures were stale knowledge-test
expectations: a prior exact catalog count and an expected competition context
that omitted game-theory concepts already explicitly mapped to that component.
The exact counts and component-scoped expected set have been corrected; the two
affected test modules then passed **8/8**. The full suite was not rerun after
these test-only corrections, so a completely green full-suite run is not
claimed. Warnings remain predominantly `datetime.utcnow()` deprecations. This
local SQLite/test-environment result does not establish PostgreSQL migration or
restore behavior, hosted CI, production integrations, deployment or operator
acceptance.

### Resource-centre browser contract — 2026-10-15

Added a Playwright acceptance test for the full local resource-page access
states. Against a temporary Vite preview at `http://127.0.0.1:5174`, **3/3
Chromium tests passed**: anonymous visitors are not sent to the catalogue API
and receive the resource-specific login path; an authenticated but unapproved
synthetic user sees a denial with no catalogue items; and an allowed synthetic
catalogue supports search/reset plus current/archive views. The allowed state
was checked at 1440px and 390px with no horizontal overflow or page exceptions.
Screenshots were saved outside the repository. The Browser plugin was not
available, so repository Playwright was used. The API session and catalogue
were synthetic/intercepted; this is rendered UI acceptance, not real target-DB,
account-allowlist, catalogue-mount, live Google-file, deployment or operator
acceptance. No real user ID or access permission was changed.

### Business-plan and financial-model verification refresh — 2026-10-15

The current business plan was updated in place with a revision-guarded Google
Docs write and paragraph readback. Section 10.1 now records the full backend
run truthfully: 5,985 passed, 75 skipped, two stale knowledge-test assertions
failed, then the corrected assertions passed 8/8; the full suite was not rerun,
so no fully green aggregate is claimed. It also records the new 3/3 synthetic
resource-centre browser evidence and keeps real account/deployment acceptance
open. The document ID and anyone-with-link reader permission were preserved;
link discovery remains disabled.

The linked native financial workbook was reviewed read-only. Its metadata lists
eight tabs and seven charts. The inspected A1:Z120 ranges show no formula-error
values; independently recomputed five-year base revenue, provider cost, gross
profit and EBITDA checks match the displayed formulas, and funding allocation
shares sum to one with a zero allocation-difference check. The reciprocal link
to the current plan is present. No model inputs or formulas were changed. This
is a bounded formula/reconciliation check, not a full audit of every cell,
native recalculation behavior, source assumptions, rendered chart layout, or
financial/accounting validity.

### Public-site language acceptance — 2026-10-15

The landing page supports English and Dutch through an always-visible EN/NL
switch. The selected language is persisted through the existing app locale
preference, and the account modal follows that selection while still allowing
the user to change it. The Playwright Chromium flow passed for both initial
locales (2/2), checking translated navigation, process steps, overview, FAQ,
closing section and footer, modal copy, saved preference, and 390px document
width without horizontal overflow. Focused ESLint and the production Vite build
passed; build output was written to the OS temporary directory to preserve the
repository's existing generated `dist/` deletions. Desktop English and mobile
Dutch screenshots were manually inspected; no page exceptions were observed.
This is local browser evidence only, not deployed/live acceptance.

### Economic scenario knowledge routing — 2026-10-15

The existing single-offering monthly Decimal scenario now connects its exact
calculated cost and revenue inputs to three additional source-checked knowledge
concepts: fixed cost, variable cost and revenue. This complements its existing
contribution-margin, break-even and cost-volume-profit bindings. The scopes
state that founder-entered amounts are not independently verified, scenario
revenue is not recognized revenue or cash received, and “profit” and
cash-flow-statement concepts are not claimed. The calculation and its six
inputs were not changed; tax, accounting treatment, funding suitability and
customer demand remain outside its evaluator.

The focused finance-knowledge module passes **4/4 tests**, checking source-row
identity, exact concept bindings, bounded calculation values, and the absence
of applied concepts when required inputs are invalid. A standard pytest run
with repository fixtures passed **105/105 tests** across finance knowledge,
architecture service and venture discovery (8,838 warnings, predominantly
`datetime.utcnow()` deprecations). This includes a persisted, versioned API
composition proving the public response omits applied concept IDs while the
owner-scoped private `brain_context` retains them. This is local Python
3.12/SQLite regression evidence, not PostgreSQL, hosted CI or production
acceptance. An earlier `--noconftest` attempt is excluded because that mode
omits the app fixture.
Source-map integrity imports report **180 valid concept/component
bindings across 41/44 components with zero invalid pairs**; coverage remains
**230 documented concepts across 250/2,454 rows**, leaving **2,204 index-only**.
This is a bounded private-context improvement, not completion of the 32-topic
economic workflow, full source coverage, production or operator acceptance.

### Economic arrangement review — credit-risk context — 2026-10-15

The economic review now treats a founder-entered credit-risk description as a
signal to check that payment method, timing, billing frequency, invoicing,
payment terms and promised-versus-received status are also described. It only
flags missing context; it does not assess creditworthiness, recommend terms or
authorize collection. The focused economic-register suite passes **128/128**
in isolated Python 3.12/SQLite, including the full persisted register,
versioning, evidence, relation and privacy regression cases. The only reported
warnings were 6,718 existing SQLAlchemy `datetime.utcnow()` deprecations. This
local result does not establish PostgreSQL, hosted CI, deployment or operator
acceptance. It closes one bounded completeness gap, not the remaining
32-topic workflow or broader evidence/confidence semantics.

### Current frontend regression and release-dependency merge — 2026-10-15

The complete frontend unit suite passes **632/632**; ESLint completes with no
diagnostics; Vite 6.4.3 builds **2,245 modules** to a unique temporary directory
so the repository's existing generated `dist/` state is untouched. The build
retains its existing **571.21 kB** main-chunk warning. The package-manager
shim attempted its configured install/update phase and safely aborted because
no interactive terminal was available; direct Node.js commands ran the
repository test, lint and build programs without changing the dependency tree.
These are local checks, not browser, PostgreSQL, hosted-CI or production
acceptance.

The previously authorized branch-consolidation task was rechecked against live
GitHub. PR #101 (`chore: align runtime, Redis and pnpm, CI, and dependency
security`) was merged to `main` as
`57e2a357346a7be1dbce9dd37c61fdab302bf412`; its source branch was removed.
README PR #13 was superseded by the verified README commit
`aa021d0ce2c550d3450bf349db5ea506630604b4`; the PR and source branch were
removed. Subsequent verified merges include the security-policy entry point
(PR #103, `90275755929d3c07e51434b4b6b6335f3e7065e2`), `greenlet` update
(PR #84, `9998b97755d62ba14eeec9b0883314ee1c7d9622`), and consolidated
frontend dependencies (PR #105, `24af5de86ff3e92e07a2b961b24e7d34515ffb58`).
PR #86 was closed without merge because the selected psycopg release declared
LGPL-3.0-only, which is outside the repository's approved license policy.
PR #78 (Caddy digest) was merged at `6ba0689bf2981f8f9b399a2a88e6ec55ccf9bb1d`.

The fresh live inventory after safe branch cleanup has 6 remote refs including
`main` (5 non-main branches) and 5 open PRs: #79, #89, #91, #94, and #102.
PR #79 (Alpine 3.24 digest) was reconciled with the Caddy update at exact head
`6e3031502eadd8443806e7108288f2ef9725acd0`; its backend, frontend, Compose,
e2e, secret-scan, import, and license/SBOM checks passed. PRs #89 (cryptography
50.0.2), #91 (coverage 7.16.2), and #94 (filelock 4.1.0) likewise passed their
substantive CI and SBOM checks. GitHub did not start the required
`Repository CI gate`; its check-run annotation reports failed recent account
payments or an exceeded Actions spending limit. The new #102 head was also
blocked before runner startup by the same account condition. No branch
protection was bypassed, so these five applicable heads remain unmerged pending
account-owner resolution and successful reruns.

PR #97 (Python 3.15, incompatible with the verified Python 3.12 baseline), #80
(PostgreSQL 16-to-18 operator migration), and #104 (AGPL-3.0 license choice)
were closed without merge and their remote branches deleted under the explicit
branch-cleanup request. Their pull-request records retain the proposed diffs;
no PostgreSQL backup, restore, cutover, or licensing change was performed.
Relevant pypdf security work from the obsolete Python branch is preserved in
#102. PR #102's pypdf hardening is now reconciled with current `main` at exact
PR head
`a89ac74ee0a918f67fcb97256e4e346b3e50cd95`. It advances pypdf from 6.19.0 to
6.20.1 and adapts bounded extraction to the updated parser API. The upstream
[pypdf changelog](https://pypdf.readthedocs.io/en/6.20.1/meta/CHANGELOG.html)
records stream-work limits in 6.20.0 and cycle handling in 6.20.1. Independent
review caught a text-width compatibility regression in the candidate wrapper;
the fix keeps a 256-entry maximum width cache and adds controls for named,
dictionary, and literal text encodings. On this exact candidate, the resume
upload, deployment-config, and dependency-lock tests passed (56 tests); after
adding the dictionary-encoding assertion, the resume-upload module passed
(17 tests). The remote GitHub jobs for `a89ac74` all failed before starting
because of the same account billing/spend-limit annotation, so this security
change is prepared but not merged or declared fully verified.

AGPL-3.0 remains unadopted pending an explicit licensing choice; the closed
PR #104 record is retained. No production migration, deployment, or
branch-protection bypass was performed.

Local Python 3.12 backend regression ran across the full `tests` suite: 5,990
passed, 75 skipped, 42 subtests passed, with three stale exact-coverage and
economic-knowledge expectations failing against the expanded catalog. The
three assertions now explicitly include 250 documented rows / 230 distinct
concepts and source-backed revenue, fixed-cost, and variable-cost scope. The
three directly affected test modules then passed (26 tests); the complete suite
was not rerun after these assertion-only corrections. This is local test
evidence, not hosted PostgreSQL or production acceptance.
