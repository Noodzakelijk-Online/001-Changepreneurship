# Canonical action proposal renewal — 2026-10-23

Status: scoped renewal repair verified in selected tests, not production acceptance.
The full recovered 17-message / 44-component / 13-foundation assignment remains
active. Main/inspection, provider permissions, deployment, retained data and
paused maintenance automation are not changed.

## Actual failures

After approval expiry was enforced, an exact request could keep returning the
same expired PROPOSED/legacy REVIEWED action, which could no longer be approved.
State sync also reused a same-version expired or explicitly STALE action.
Fresh state-sync and phase-loop actions omitted the existing 72-hour review
deadline altogether. The MVP journey had a separate pending-action reuse path
that bypassed central freshness checks.

The native SQLite reproductions retain these actual results:

| Attempt | Failed | Passed | JUnit seconds | Peak bytes | Datetime warnings |
| --- | ---: | ---: | ---: | ---: | ---: |
| `red-renewal-qa01` | 7 | 135 | 41.030 | 278659072 | 2418 |
| `red-renewal-qa02` | 9 | 137 | 44.901 | 279195648 | 2485 |
| `red-renewal-qa03` | 12 | 135 | 52.312 | 304472064 | 2499 |

All REDs have exit 1/no OOM and zero cgroup memory-cap events. The final RED
adds workspace-hold response assertions and a genuine NOT NULL insert failure:
the old sync action's STALE transition was committed even though its replacement
failed to save. The expanded result separates missing API metadata from the
actual unsafe retirement; these are not reported as all being duplicate sends.
No provider, real delivery or production database is involved.

Final read-only review found a further sync selection gap: a workspace action
was protected across ventures only while pending. APPROVED/manual-send work
from a different venture could still be retired. A new narrow RED reproduced
six failures / one pass (155 deselected, 5.994s, 132 datetime warnings, peak
228618240 bytes, exit 1/no OOM/cap events). Five failures expose incorrect
replacement metadata; the sixth compares the complete retained record and
shows its actual STALE transition. The former equal-input-hash test explicitly
expected cross-venture staleness; that assertion is replaced with the stronger
whole-record preservation requirement, not removed. Personal/workspace and
pending/approved/manual controls now test alternating between ventures and
reuse of each venture's original action, without manufacturing a third row.

## Implemented behavior

- Central retry selection skips obsolete **personal pending** PROPOSED/legacy
  REVIEWED records, preserving the unchanged owner/binding/hash domain. A new
  explicit request can create a fresh proposal with the existing 72-hour window;
  repeating it reuses that fresh action. Direct renewal does not rewrite the
  older action, its payload, timestamps, binding, audit or task history.
- Already approved/queued/executing/manual-send/connection/draft safety holds
  remain retry stops regardless of their original proposal deadline. Recent
  success-window and unresolved ambiguous-failure dedup paths remain. A newer
  expired pending row cannot hide the tested older ambiguous failed match.
  This is not a global reconciliation of inconsistent historical actions.
- Workspace-scoped pending work is held rather than silently replaced with a
  personal action. Owner self-approval remains denied. Proposal/sync responses
  identify `renewal_blocked: WORKSPACE_REVIEW_REQUIRED`; existing explicit
  reject/cancel and resubmission processes remain required. No automatic
  workspace membership, review grant or inherited permission is created.
  Read-only review caught a legacy REVIEWED omission in sync's candidate query.
  A narrow actual RED reproduced one incorrect 201 personal replacement / three
  passing controls (5.177s, 145 deselected, 93 warnings, peak 226197504 bytes,
  exit 1/no OOM/cap events). REVIEWED is now included for compatibility reads,
  not created as a new state; both pending statuses are tested for the hold.
  A later mixed-history RED found five actual failures: a newer personal row
  hid an older workspace review hold through proposal/sync/journey, and direct
  owner approval of that personal duplicate succeeded. The canonical matching
  review hold now takes precedence; direct approval also checks that hold.
  Unknown workspace venture scope fails closed, while a proven different
  owned venture is preserved without blocking the current venture. Sync scans
  pending workspace rows in batches of 100; its linear resolution cost remains
  an open scale gate, not an indexed PostgreSQL concurrency proof.
- State sync takes the existing stable owner lock, then locks/refreshes the
  selected action. Both pending-workspace and general open-row selection resolve
  canonical venture scope before any reuse/retirement; proven other-venture
  actions remain unchanged and unknown scope conflicts. Same-version reuse excludes obsolete pending and explicit
  STALE rows. TTL-only retirement appends `proposal_review_expired` without
  falsely claiming source inputs changed. The old payload/source version is
  preserved. Retirement and replacement commit together, with explicit rollback
  on failure; there is no commit of an orphan retirement.
- Fresh state-sync and phase-loop writers use the same central 72-hour deadline
  helper as ordinary proposals. Legacy migration and retained null deadlines
  are not backfilled. Test helpers are not production writers.
- The MVP journey no longer immediately returns obsolete personal pending
  work; it defers to canonical proposal/dedup. Existing non-pending execution
  holds and workspace scope remain separate. No second approval state machine
  or new live executor is introduced.

SQLAlchemy's official
[populate-existing guidance](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/orm/queryguide/api.rst)
was checked through Context7 before the locked refresh change. Refresh can
overwrite unflushed state; this sync route owns its transaction, rather than
presenting the refresh as a general caller-transaction API. SQLite does not
establish PostgreSQL lock ordering/serialization or indexed retained-data scale.
Final read-only specialist review found the cross-venture selection repair
addressed and no further scoped code blocker. It ran no tests or services;
runtime results are reported separately below. Exact-request retry protection
is not a redesign of all same-venture changed-source execution arbitration.

## Verification status

Final serial selections pass on the final production/test bytes. A first GREEN launch refused the unchanged
700 MiB host-RAM floor before creating a fixture; it is neither a test failure
nor a live wait. A later fresh read showed 1533924 KiB free and the same bounded
fixture then started. Python 3.15.1 AST checks pass for all four changed modules
and the test module. Syntax checks are not runtime acceptance.

The subsequent combined 189-case main selection reached the unchanged lifetime
guard near its end: container exit 90/no OOM, no completed JUnit, memory peak
303534080 bytes and zero cgroup cap events. It is not counted as a passing run.
Log SHA-256:
`d6cbe5a093b66bb123ab5817a0510fc7c0f119e3f2911a33b6c3c84770b27113`.
The same file selection is split into binding and support groups without
lowering coverage or increasing resource/time limits. The original main group
is retained unchanged; the wrapper adds those two GREEN selections and one
narrow workspace-renewal RED selection. Final counts come from completed reports,
with duplicate identities excluded using case-sensitive ordinal comparisons.

Before the final cross-venture selection repair, the serial binding/support/
regression/delivery/worker groups passed 156/42/41/48/55 cases. Their completed
results remain on disk, but are intermediate evidence, not the final-source
verification count. Fresh final runs after the scope repair and added controls
complete as follows; the upstream group is included only here.

| Final group (`renewal-scope-qa01`) | Passed | JUnit seconds | Peak bytes | Datetime warnings |
| --- | ---: | ---: | ---: | ---: |
| binding | 168 | 49.909 | 306311168 | 2952 |
| support | 42 | 18.551 | 239849472 | 1136 |
| regression | 41 | 20.740 | 248156160 | 829 |
| delivery | 48 | 13.442 | 237072384 | 345 |
| worker | 55 | 5.089 | 224387072 | 70 |
| upstream | 90 | 31.631 | 236912640 | 1129 |

All six containers have terminal exit 0/no OOM. JUnit reports zero failures,
errors and skips; every supervisor cgroup counter is zero. Independently counted
JUnit classname/name identities total **444 distinct selected passes**. Existing
datetime deprecation warnings remain. Final source/tests and fixture inputs
were not edited between these serial runs; each wrapper also verifies its
bound inputs before/after execution. This is not the full regression suite.
Publication preflight uses the restored, hash-verified Gitleaks 8.30.1 with
terminating shell errors and an explicit executable existence check. The staged
diff scan passes with no leaks; this is not a whole-history secret scan.
Read-only final QA independently verified all six final receipt pairs, the
444 case-sensitive identities, reported timings/warnings/peaks and terminal
fixture states. It ran no tests or services. The repair/test commit is
`dcd826588929870f88435e0e74fc6072e1197ef1`; a following documentation-only
precision update does not change the tested application or test sources.

The unchanged native fixture uses cached-image Python 3.15.1/pytest 9.1.1 plus
eight attested SQLAlchemy 2.1.6 native modules, not a new canonical install/build.
One nonroot/read-only/network-none fixture runs at a time, 512 MiB/no swap,
one CPU/64 pids, 90-second PID1 ceiling. Host RAM/disk floors are not lowered.
No image pull, application dependency install, provider, database service,
retained volume, production data or browser server is used for these tests.

Final external fixture SHA-256: `run.ps1`
`0998d69727f5b7716f2e7a65841cd511ad8664357088058c572f32ee8b1d80f9`;
`run_fixture.py`
`7f670fa568e80033ff313014d9ca1a96192d5bd2fa6f277abf02cfc7e9f3571c`.
The wrapper checks bound source/tests/diagnostics/runner bytes before and after
each workload. The final general-scope RED selector differs from the earlier
workspace/mixed RED selection; final GREEN groups have no `-k` filtering.

## Approved portable GitHub CLI patch

Robert approved only the portable GitHub CLI 2.103.1 patch. The official
[release](https://github.com/cli/cli/releases/tag/v2.103.1) amd64 ZIP is exactly
15195839 bytes. SHA-256 matches both the official release-asset digest and
the published checksums file:
`a1d22e6f0dea586cf69478aaccbc6e3370dbc954c383cd412b9959635591dc5f`.
It is extracted under a new task-only temporary folder; executable SHA-256 is
`87631dc83705c83b94630c8e17e3b1f2baa914af146457246f047449c918df54`.
`gh --version` reports 2.103.1 (2026-10-23), and authenticated read-only PR136
readback succeeds with base inspection, OPEN/DRAFT. No system install, global
PATH, login, account permissions or recurrence setting was changed. The prior
checkpoint's pending-patch statement describes its earlier state, not this one.
This patch does not establish that every project dependency/tool is current.

## Retained receipts and open gates

Raw logs/JUnit remain outside Git under
`C:/Users/NO/AppData/Local/Temp/cp-action-binding-20261023-qa01`.
Each pair lists log SHA-256; JUnit SHA-256.
All 26 listed log/JUnit hashes plus the timed-out run's log hash were read back
and match (27 retained receipts). Intermediate results are never added to the
444 final selected cases.

- `red-renewal-qa01`: `0606743faadfd26cecab7dde1e8bd5cfc96098f9667ef0a51ae4229d0cfc7935`; `905f3ff0d0fa3a8b09b32a34cf1b2307409c77ef437159ed66bdb70faec7c4c7`.
- `red-renewal-qa02`: `84e54242a3a70797d3d06234410650419bacc60ece9b5fca8b37504908352f46`; `b73d1d1db77e69b14cdb9c28164122bc549b459bc52bb9beded2272968382c30`.
- `red-renewal-qa03`: `7b1f73585aa25aecfeeb28ceb3be513dac909c4bc6ab90484daa0b1748fde4ed`; `32793971b4f39eec6e9fa316b81598140fdb78835a785ed84b9b4f8a44861dfa`.
- `renewal-red-reviewed-qa01`: `0fdac9cce4a8b81f50e7eebbb9057e424c616c619a378ccabb06ea91a447f460`; `5e9bd605733ca3701ab1ef1c120da8663afd72c704f684c9f1a4d97305e66f9f`.
- `binding-renewal-qa01` (intermediate 149 passes, before mixed-history repair): `3a588d05abc6fc0a4207be84b22df26b7d879c7dc2255a539752cdfb604af932`; `936be02548ec81ac4e8ba1e5f64e36a73c783d621ec9cc0d432013771a0b5ba0`.
- `renewal-red-mixed-qa01` (5 failed / 4 passed / 145 deselected, 6.662s, peak 227745792 bytes, 200 datetime warnings, exit 1/no OOM/cap events): `f7f2f64db06375dbcf23154e4e01768e1d49f27de6ce0b79700365dcf4bde032`; `1a33f3a8aeee1643f6dae2feab3c2be1309545098af9fba1d447c507cc974772`.
- `renewal-red-scope-qa01`: `0bd9f54366134672913a1ee28ce6d780e3ce78fb8f1233f88897f6f90d33bc02`; `63ccecb5d468334c318bafe5dd0f6f32e02f3b943ecfdd0eba989fa8b54123e9`.

Final `renewal-scope-qa01` log/JUnit SHA-256 pairs:

- binding: `53ad4f4c631571a595da1b7f1ab47f6d9da532d20e3ca0a01f8af14d265fba86`; `a8a772be2d69a414e525ad0137e2c1f84fdc778a32abf9682a6b515a8465597e`.
- support: `410c6b42cd6921fd6f2f4290a5a944cd96731c621f4e59b6f24a028db90cae01`; `a9a88d11e46c93cf82cd2020ed161ec9643992bbc70b1de49d6611fd9054d993`.
- regression: `80d36207dfcff1c4797965c62913f5ff9d300f486ee93790b9ae3bc4993dc6c0`; `93112c5af415e79f85f37ff95305bad0f23d1e8386b08a0c0255c908dd05de9b`.
- delivery: `ab8b846bd7f80d1214e486710e581cef9aa86197a7ecf961b160fc8310333eca`; `5cb7db26869f27b4cf42f966282f6b2593d567fc05f6d9f9b6241308e7e6a2eb`.
- worker: `8e3ab8f58b1340fcd072949ab22a66f8ce34f0d9840abae8242652a77754e99c`; `a77388bc8aaa75d3480d961e2b6bbbf79d0aad8408f1aacf2633239f240bad34`.
- upstream: `2f66cf01cd0586509703edb0f42ddcd5452d017567298acf2bf4cb2b5f38f89c`; `2b1e5833d77de9c9b0c2cb5879ef10f87593d1d51da28f2f5e2d79951112bcef`.

Initial frontend investigation identified the three screens but made no UI
edits. No matching listener was found on the known 5184/5173 ports. Rendered
expiry/review messaging and refreshed-proposal UX remain open; source scans
and backend tests are not browser/visual proof. No frontend install/build or
server is started under the light-check permissions. The read-only specialist
does not run tests/services or change files.

The separately requested PostgreSQL race and expanded canonical-build approvals
remain pending. Historical reconciliation/review/indexing, full canonical build/
audit/SBOM/notices/regression/restore, PostgreSQL upgrade/concurrency, Windows/
browser, real provider/payment/operator and full recovered product/site/plan/
workbook/hub acceptance remain open. Earlier migration results are not rerun or
relabelled; no main/inspection promotion or automation activation occurs.
