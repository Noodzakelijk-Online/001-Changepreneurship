# Prewarmed SDK registry and bounded request startup — 2026-10-23

Status: targeted verification passed, not public activation or release
acceptance. Parent `bc1fa774e53cf622fa380add3c41e1c1e5af4767`; draft PR #136
targets `inspection`. Main promotion, deployment and cleanup are excluded.

## Reproduced cause, not a settlement pass inferred from an earlier stage

The parent checkpoint's settlement-ACK-loss case repeatedly stopped before its
intended injected fault. Actual `fault4` metadata measures controller budget
8.226s, registry preparation2.605s, then native startup through5.231s without
native ready/admission. Outcome is NOT_DISPATCHED/DEADLINE, not a settlement
error. Its frozen archive is
`8369f5209f7f7ea50142e98aa2662ea5f39be4907b21b97986b8913398cc5cd5`.

The request15s budget reserves2.25s outer cleanup,4s financial/disclosure,
2s registry completion and1s native cleanup. Cold imports compete with the
remaining SDK window. The test wrapper imports HTTPX before native ready;
production imports the SDK after admission. Neither path deserves a larger
deadline merely to turn the fixture green.

An intermediate overlapping-cold-bootstrap prototype still failed on the
single-CPU fixture (`fault5`, archive
`1e902f874ad8b46bd7657696c009bd224122af0ebf179f0a485e1d2cafd1ea69`).
Its three native-ordering controls passed, but that did not fix the actual
HTTP path. The prototype callback and its tests were removed, not shipped as
the solution. Initial full prewarm (`warm1`, archive
`60f0bb536a735febe6d1b94adacc9d9a588407348f64f59774f01117451ff26f`)
then exceeded the original10s HTTP startup limit while importing every model
in four children. That failed run remains evidence, not a pass.

## Implementation

The fixed SDK registry module now has two private phases. `warm` arms the
original native process, imports its fixed mapper/FK closure and configures
its engine using only the database configuration and generated incarnation.
It does not open a database connection, select founder rows, create an owner
claim, reserve credit or prepare an AI execution. The HTTP worker completes
this phase before its warm-ready ACK, within the SAME startup deadline supplied
by its supervisor. The supervisor uses private HTTP protocol4; registry uses
protocol2. No user input can choose a worker, endpoint or bootstrap deadline.

The marked route checks the actual same-database warm capability before
charging. Known reader/write poison, unsolicited queued frames, dead process,
closed state or earlier use fails this gate. A subsequent race still fails
closed, not as an automatic refund or a replay permission. Only after the real
committed charge does the single-use `prepare` frame bind the exact owner,
reservation, attempt and outer HTTP binding using the existing production
helper. The preparation RPC is bounded separately from the later execution/
cleanup lifetime; its positive reply still follows COMMIT.

The owned controller refuses cold registry fallback. Standalone callers retain
the conservative compatibility constructor, with scalar validation before
spawn and bounded cleanup if post-warm preparation fails. A missing prepare
ACK remains uncertain even when its SQL committed. No claim reconstruction,
new token, second prepare, speculative refund or second SDK request follows.

Outer primary/sealer and SDK registry now import only their actual model/FK
closure rather than unrelated workspace/VOS/notification modules. All original
service helpers, canonical advisory/User/outer-row locks, before-flush owner
guard, SQL transition guards and consent checks remain. The sealer still has
no preparation/binding/recreation command. This is not a second raw-SQL policy.

Idle warmed control contains no account/claim and remains explicitly owned by
the original HTTP process with parent-death protection; no expiry is treated
as account erasure or provider cancellation. HTTP normal exit requires the
retained channel's cleanup. Controller/SDK/disclosure tails are unchanged.
There is no public listener/pool activation or caller-controlled bypass.

## Verification

The initial successful actual settlement replay is `warm3`, archive
`6b2fc9b1a85e8b9733a06be69fa3bf1371da3f8ea38464367f73b955e406bbd6`.
It reaches the real settlement COMMIT, loses its injected acknowledgement,
returns503/pending without report/usage receipt or fabricated charge certainty,
performs one loopback SDK POST, and retains the charge/reconciliation marker.
Startup10/request15/node120 limits are unchanged. Complete JUnit and container
exit0, no OOM, and graceful disposable PostgreSQL stop are confirmed.

`warm2` passes all13 existing PostgreSQL controller cases and20 real native
SDK checks. Its new seven-case module initially had one invalid expectation:
it explicitly invoked the legacy administrative refund helper after a
no-execution lock stall and assumed that helper's separate policy had changed.
The controller had correctly retained the charge. The corrected test asserts
that retained charge/no automatic refund, and tests the existing explicit
refund denial only for the actual committed unresolved execution. No production
financial policy was changed to satisfy the test. The first run exits1 and is
not described as a green aggregate.

Final frozen-source selections pass296 distinct scoped checks, not a complete
product/release matrix:

| Selection | Passing checks | Scope |
| --- | ---: | --- |
| `warm4` | 33 | 7 new prewarm/fault/health/cleanup,20 native outer control,6 auth RPC |
| `warmhttpa` | 69 | 5 actual registered failure modes,64 protocol controls |
| `warmhttpb` | 20 | 4 actual registered cases,13 owned HTTP controls,3 original erasure phases |
| `warmcore` | 174 | 13 PG controller,20 native SDK,52 outer policy/auth,39 registered report,10 preparation,40 shared policy |

All9 registered HTTP scenarios and original erasure3/3 pass. Missing-ACK retains
the earlier work deadline and original15s total; owned SQL/stall controls keep
their original2s requests. The13-case owned module completes in114.55s under
its unchanged120s node cap; that small scheduling margin is not broad load
acceptance. The intermediate successful settlement replay and earlier overlapping
native/controller runs are not counted again.

Frozen archive SHA256 identities, in the table's order:

- `bab757862d1d2b4d027fa2bbc26e143dc61a2e7179de4fdf75ddc84d1454ed9a`
- `22465800bd3aa813e564bea72d713fdfd0391b823fc65cc296dbf4da72b01dee`
- `75da190dfb6b2b99d55d7ce9b4bc4951297aca3898187e32fdcfdb3794ce9677`
- `15d75972411cf933d4c7566be460494c30f441c2c184da22fe060437b11a12ba`

All four containers exit0 with complete JUnit for pytest nodes, explicit native
probe exit0, no skips/errors/failures/OOM, and graceful disposable PG shutdown.
Their changed Python bytes match the final staged source; no test-only result
substitution establishes SQL commits, actual SDK POSTs or native exit. No real
provider or production/retained data is involved. Selections are serial,
network-disabled, nonroot, read-only, fixed to one CPU, with unchanged512/768MiB
profiles and RAM floors. Immutable fixture image is
`sha256:619c003c5341b5b523f511de059a7f64be47afb9be40e4bfa6754ae976b3cf71`.
Its Python3.15.1/PG18.6/Redis8.10.2/Groq1.7/psycopg3.3.6 environment uses the
repository's current dependency inputs; only LF line endings are normalized
and compared, not package versions substituted. This does not close pending
latest-stable dependency-update/SBOM/license gates.

Tool release metadata was rechecked at the official GitHub latest-release
endpoints this turn: [PowerShell7.6.8](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.8),
[GitHub CLI2.103.0](https://github.com/cli/cli/releases/tag/v2.103.0),
[Git2.56.0.windows.3](https://github.com/git-for-windows/git/releases/tag/v2.56.0.windows.3)
and [Gitleaks8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1).
Portable tools do not change system installations or global PATH; paused
recurring maintenance was not reactivated.

## Still required for production

The next coherent user-facing path is authenticated privacy-runtime status plus
NL/EN consent/deletion waiting states. Current source inspection confirms:

- `ConsentSettingsPage.jsx` silently turns failed initial loading into an empty
  status, and toggles a local boolean after saving without execution status.
- `routes/safety.py` consent status/revoke responses omit execution-lifetime
  status; consent withdrawal must not be presented as confirmed local stop.
- `pages/privacyDeletionRecovery.js` lacks explicit AI-stop/reconciliation
  pending handling. Its generic fallback omits `preserveOperationId`, and
  `PrivacyPage.jsx` clears that protected operation ID for the fallback.
- Anonymous completed-receipt recovery must stay completed-receipt-only. Use a
  separately authenticated aggregate status read for pending work; no claims,
  execution identifiers, provider details, inferred remote cancellation or
  automatic deletion/retry. No execution blocker is not deletion completion.

That path still needs real loading/error/save/reload/owner-change and bilingual
interaction coverage, not only source-shape checks. No UI/API status change is
claimed by this backend startup increment.

Complete supported-runtime/Windows and full backend/frontend/browser matrices;
durable approval/idempotency and recovery authority; pre-Flask interception and
body ownership; post-fork pool/configuration generation/replacement/backpressure;
preview/cache-only authority; full billing/recovery variants; bilingual waiting
UX/save/reload/errors; supported migrations/retained-backup recovery; dependency
currency/SBOM/CVE/license obligations; and product/operator acceptance remain
open. The full recovered44-component/13-foundation scope is unchanged. Hosted
CI billing restrictions and paused version maintenance are not bypassed.
