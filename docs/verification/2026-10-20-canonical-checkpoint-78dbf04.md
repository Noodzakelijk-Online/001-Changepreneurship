# Canonical checkpoint — 78dbf04, 2026-10-20

This is an incomplete release checkpoint, not promotion or deployment approval.
Draft PR #136 targets `inspection`; `main` remains separate. The daily version
heartbeat remains **PAUSED**, as Robert requested.

This record distinguishes frozen `78dbf04` runs from later source overlays and
asset regeneration. It is not a claim that every listed test ran against the
latest PR head. Follow-up commits do not rewrite the original red broad result.

## Frozen source and frontend build

Tested source: `78dbf04b5ad16d5bcf326e5e9c88cbe98374e140`.
The source archive was exported with both `core.autocrlf=false` and
`core.eol=lf`; its SHA-256 is
`7C7B70584B751F8A7A5399A6DB3C454E95F4428D1D2D2C8258EAE865BAFAC012`.
The independent frontend/backend exports matched. No Windows dependencies or
uncommitted source were copied into the build.

The unchanged frontend Dockerfile's build stage produced image
`sha256:3a516a1bd005981bc88ce7f710fb61e36b8b76fe6f0884a6849f8214bab5d8ce`.
Its actual runtime reported Node 26.12.0, npm 12.2.0, pnpm 12.14.0 and Alpine
3.24.2. QA ran without network, ports or provider credentials, with no
healthcheck/restart and a two-CPU/four-GiB bound.

- Frozen offline installation, **731 tests** (zero failures/skips), lint and
  both additional shipping builds passed.
- The Dockerfile output and both repeat builds were byte-identical: **195
  files**, **11,487,198 bytes**, tree SHA-256
  `8be3349cf5a4daf4d1cf681cb69fbdb85169b7409c30dcf6b0942123d4f77d08`.
- The emitted Builder graph passed all **31** primary/recovery pairs, with
  181 chunks, 160 recovery modules and 48 shared singletons.
- The aggregate QA container exited **1**, not zero: freshness comparisons
  against both the committed assets and the old dirty worktree correctly
  failed. The original assets were unchanged during this test.

## Recoverable local asset regeneration

After that genuine freshness failure, the entire old dirty `dist` was moved
intact to a verified dedicated backup, including all untracked files: 191
files, 11,438,386 bytes, tree SHA-256
`350687a01039c5f89ab72925d44a5407a837165d3c5d12a69d9084fdbac089ba`.
Its before/after inventories match. No files were deleted.

The new local `dist` matches the canonical 195-file tree above exactly. It is
**not staged or committed** in this checkpoint: committed `78dbf04` assets
remain stale. Preserve the backup, and do not advance HEAD while the frozen
backend harness checks that same HEAD. A later asset commit needs its own
freshness check and final-candidate provenance.

## Persisted compiled-app routes and defects found

The real compiled checkpoint assets, not a Vite development server, were served
at container-local `http://127.0.0.1:5184`, proxying to a separate Python 3.15
backend over a shared isolated network namespace. No ports were published,
provider keys were absent, and the backend used a dedicated unseeded synthetic
SQLite database. These resources were bounded and are now stopped.

- **Five browser cases passed**, with no retries/skips: real public account
  creation/onboarding/component/evidence/foundation paths at 390/768/1440px,
  and guided Phase 1 review/save/idempotent failure recovery, Phase 2 draft
  navigation and canonical unknown-versus-loaded dashboard state at
  390/1440px. The API reported one validated phase, zero draft-complete phases
  and two evidence items to review. Nonzero draft-complete UI was not covered.
- **One post-restart case passed**, checking both guided accounts through
  actual UI sign-in: profile IDs, canonical phase summaries and the saved text
  draft survived an owned backend restart. SQLite `quick_check` was `ok` and
  the 103-table schema was unchanged. The restart test's two new login sessions
  and owner audit events were the only observed row-count changes.
  The browser runner exited zero. The later operator stop of the owned backend
  exceeded Docker's shutdown grace period and exited 137, with OOM false; this
  was shutdown after the assertions, not a passing production shutdown drill.
- The intentionally held post-save canonical refresh explains the temporarily
  locked route strip in the result screenshot. Releasing the same real server
  response unlocked the idea stage. This is not evidence of a dropped refresh,
  and no optimistic gate or context change was introduced.
- These passing cases do **not** establish error-free autosave. Retained trace
  evidence proves a real sparse matrix answer received HTTP 400 and was absent
  from subsequent response reads. Text-draft persistence alone had hidden this
  gap. A separate bounded draft validator now accepts only supplied active
  matrix rows/columns with integer ratings 1–5. Autosave alone uses it; strict
  full-answer validation, submit and completion remain unchanged. Three
  sparse-cell route regressions failed with HTTP 400 before the repair; the
  repaired Python 3.15 overlay passed **181 tests** (22 new cases plus complete
  assessment/collection/fixture/financial selections), zero failures/errors/
  skips; pytest also reported 4,556 warnings, so this is not warning-free proof.
  Tests verify incomplete drafts cannot complete or open market research
  and invalid replacements preserve existing cells. This is a two-source-file
  working-tree repair, not part of frozen `78dbf04` or its broad test result;
  repeat compiled-app persistence proof is still pending.
- Visual review found English canonical action/activity labels on the Dutch
  dashboard. A shared presentation-only helper now maps canonical action and
  activity identities to EN/NL labels in the dashboard and journey overview.
  Unknown/custom copy, reasons, clearance requirements, routes and access
  policy remain unchanged. The frozen follow-up build and UI proof are pending.
- After these source repairs, the independent source-contract selection passed
  **250 tests**, zero failures/flaky/skips, on native Node 26.12.0 / Playwright
  1.64.1. It inspected the actual workspace, with global auth setup disabled
  and no browser/server/provider activity. This is source-guard evidence, not
  end-to-end application acceptance.
- Actual Chromium CSS probes reproduced the result card's lost gutters when
  shared styles arrived after the result stylesheet. A scoped specificity
  repair now passes both stylesheet orders at 390/1440px (20/32px gutters,
  no horizontal overflow). The first probe omitted the application's global
  border-box reset; that setup error and the corrected red/green runs are
  preserved separately. The compiled application needs rebuilding and repeat
  UI validation before this working-tree change is accepted.

At that stage the regenerated local assets still represented frozen `78dbf04`,
**not** these new uncommitted follow-up source changes. Initial harness
failures, the genuine matrix HTTP 400, and expected injected HTTP 503 messages
are retained rather than excluded from the record.

## Frozen frontend follow-up build

An exact LF frontend-only `78dbf04` archive (SHA-256
`38E75F23FDDF80242E4AFEC700522A95C4D5CF9F401E810EAA332D91E3A610D0`)
plus exactly five reviewed frontend overlays formed a separate immutable input.
Those overlays are the shared dashboard-presentation helper and tests, its
dashboard/journey consumers, and the result-card CSS specificity repair.
Package manifests and lockfiles are unchanged.

Host/Linux manifests agree on **795 files**, **30,780,768 bytes**, source tree
`c1e73f0399be92e57e9c756c0483da63b8c54980364e5c31618043e994086eca`.
All copied application inputs matched before and after offline QA, which used
the same verified builder image, Node 26.12.0/npm 12.2.0/pnpm 12.14.0, without
network, ports or provider credentials.

- **772/772 frontend tests passed**, zero failures/skips/cancellations,
  including 41 new action/activity EN/NL presentation regressions; lint passed.
- Two production builds were byte-identical: **195 files**, **11,489,226
  bytes**, tree SHA-256
  `be77c639c08da0e50e462549c321437c79844ae9b69679d7cb125fc60864d595`.
- All **31** primary/recovery Builder graph pairs passed; QA exited zero,
  source stayed unchanged and OOM was false. No equality assertion against the
  old image's known-stale bundled assets was misrepresented as a fresh pass.

This verifies the explicit source overlay, not yet a committed final candidate
or refreshed deployment image. The compiled-app follow-up used that exact
bundle and the separately tested two-file backend draft repair.
Recoverable local asset replacement has now passed: the previous complete
195-file `8be3349c…77d08` tree was moved intact to a new verified backup, then
the local `dist` was copied and hash-checked against the new 195-file
`be77c639…4d595` build. Both backups, including the original dirty 191-file
tree, remain intact; **zero files were deleted**. HEAD/index were unchanged.
The local assets match the tested frontend overlay, but committed `78dbf04`
assets remain stale until a later commit and final-candidate freshness check.
Overall console/application acceptance is not inferred from this replacement.
Source-only staged `git diff --check` passes. The full staged check reports
five whitespace-only lines inside an emitted vendor CSS template string in
`UnsavedDraftGuard-CYTZvsEA.js`; the canonical generated bytes were preserved,
not hand-edited or hidden with a whitespace-ignore configuration. This remains
an explicit generated-output formatting advisory, not a clean full-diff claim.

### Compiled follow-up routes and restart

All **five** repeated real-account UI cases passed without retries/skips in
150.34 seconds; a separate **one-case** server-restart check covering both
390/1440px accounts passed in 10.7 seconds. The original public first-value
routes remained selected at 390/768/1440px. The new guided assertions verify:

- A real single-cell matrix autosave returns HTTP 200 with completion false.
  Reload restores exactly that one cell without filling missing answers;
  market research remains locked. Text drafts/profile IDs also survive restart.
- Canonical next-action and warning labels render in Dutch and English, while
  the actual CTA destination is unchanged. Result gutters are 20/32px at
  390/1440px and the saved-result heading receives focus.
- Page identity, meaningful content and actual interactions pass without a
  framework overlay. Both guided consoles contain only the two deliberately
  injected HTTP 503 errors; the complete backend log has zero matrix HTTP 400
  responses. This is not a claim that every application route is console-clean.
- SQLite still has 103 tables and `quick_check` is `ok` before/after restart.
  Both owned containers are now stopped. The browser runner exited zero; the
  later backend operator stop was exit 137/OOM false, not shutdown acceptance.

Root visually inspected actual desktop/mobile result and Dutch dashboard
screenshots: gutters, translated labels and readable layout are present without
overflow. The Browser plugin/skill was absent; pinned Playwright was the
recorded fallback. Screenshots/traces remain outside Git.

The minimal matrix/localization/console assertions are now in the existing
repository `playwright/tests/guided-experience.spec.js`, preserving its original
API-registration/UI-login setup and prior idempotency/gate assertions. A fresh,
separate exact-spec run passed **both 390/1440px cases**, zero retries/skips,
in 38.98 seconds. Its frozen spec SHA-256
`0BEB4B07B80366D63F9B3A020F7FE16FC1598632B1DD068F77C344D20AFE3871`
matches the repository file after the run. Both new containers were stopped;
matrix HTTP 400 count was zero and SQLite `quick_check` remained `ok`. This
durable regression result is separate from the five-case public-UI matrix and
one restart case, not their reuse or a full browser/queue verdict.

## Remaining gates

The frozen `78dbf04` Python 3.15 broad run terminated **exit 1** after 37m32s:
**6,348 normal cases passed**, **two failed**, 42 additional subtests passed,
zero errors/skips. JUnit contains 6,392 entries including those subtests. The
runner reported 178,618 warnings; it did not claim warning-free output. Both
failures were the obsolete migration-head tests in `test_release_guards.py`
and `test_workspace_migration_head.py`. Requirements/source before-and-after
guards passed; OOM was false and restart count zero. The result remains red.

Their separate test-only repair
now exercises all five missing migrations, with an independent lineage guard,
seeded historical balances/receipts/provenance, exact upgrade/downgrade
preservation and foreign-key checks. The two-file test-only overlay passed
**28 tests** on Python **3.15.0**, zero failures/errors/skips. This is separate
from the frozen broad run and is not a complete passing final-head matrix.
The fresh PostgreSQL stage against that same frozen snapshot finished **exit
zero**: **141 tests passed**, no failures/errors/skips, in 949.77 seconds,
including all 35 supported migration transitions, exact-amount/reversal
migrations, concurrency, retention and legal hold. Actual server PostgreSQL
**16.14**, client tools **16.15**, Python **3.15.0**; this is the pinned CI
baseline, not PostgreSQL 18 migration acceptance. Source/requirements hashes
and HEAD were unchanged through the final guard.

The guarded same-cluster live logical backup/restore drill also passed,
checking **106 tables**, **103 sequences** and **43 rows**. Its unique
disposable target was dropped and the remaining-target count was zero. This
does **not** test a retained encrypted archive, another machine/cluster,
production roles/ACL recovery or the preserved local volumes. Those acceptance
flags remain false. Original older QA resources were not changed.

The hold on HEAD is now released for the next candidate. Neither these passing
frozen PostgreSQL tests nor the separate focused repairs make the complete
final-candidate matrix green.
Final-candidate broad/PG reruns, complete browser/queue/visual acceptance,
current backend dependency migrations, refreshed SBOM/license/image scans and
real operator/provider/privacy acceptance remain open.

The refreshed Playwright Node 26 Dockerfile built as
`sha256:8ffc0f470f12db7ef4bafaee1a8bfe8f2aeea9289060f71320e51b819aa45e71`.
Its first constrained runtime probe stopped on Firefox profile initialization.
The identical failure also reproduced on the unchanged pinned Node 24 base.
Adding only a 64-MiB writable temporary container HOME resolved it on both
images. No host home, credentials, extra capabilities, seccomp changes or
sandbox disabling were used.

Sequential Node 26 probes then launched Chromium 156.0.8078.4, Firefox 157.0
and WebKit 27.2, loaded static DOM, executed JavaScript and closed successfully.
Node 26.12.0, Playwright 1.64.1, glibc 2.39, removed npm/old Node and the
retained Node license were verified. Original failed evidence remains
preserved. This is a three-engine bootstrap check, not application browser
compatibility or a fresh image vulnerability/license verdict.

Raw reports, manifests, source snapshots and the recoverable asset backup stay
outside Git. Their scope does not establish hosted CI, retained production
backup recovery, paid provider behavior or deployment readiness.
