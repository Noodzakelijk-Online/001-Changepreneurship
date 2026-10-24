# Registered AI financial transitions require the exact executor claim

Date: 2026-10-23. Development checkpoint only; no production or promotion approval.

## Change and authorization boundary

Registered AI ledger entries no longer accept financial transition authority
merely because execution has reached an otherwise eligible state. The credit
service reads fresh scalar registry columns for the exact reservation and owner,
then requires the actual private `ExecutionClaim` value, exact execution ID and
matching hashed token. Marker-mutating operations also check the immutable
request fingerprint. Malformed tokens fail closed. No raw token is published.

This applies to settlement, refund, refund confirmation, attempt resolution,
publication-lease renewal/relinquishment and reconciliation hints. State and
provider-outcome checks remain additional requirements. Supplying a claim for
a missing registration cannot silently downgrade to the legacy path; genuinely
unregistered, claimless legacy operations retain their previous behavior.

The predicate does not import a committing registry transaction helper or reverse
the existing owner/account/ledger lock order. Fresh scalar reads avoid trusting
an ORM entity retained before an owner-lock wait. Hash comparison uses Python's
[`hmac.compare_digest`](https://docs.python.org/3.15/library/hmac.html#hmac.compare_digest);
this is not a claim that the entire authorization operation is constant-time.
The identity-map distinction follows SQLAlchemy's
[session state documentation](https://docs.sqlalchemy.org/en/20/orm/session_state_management.html).

Automatic reconciliation has no executor claim. An owner-wide joined check now
rejects unresolved registered execution, including known local exit with a still
charged AI-attempt marker, before any earlier ledger mutation can occur. The
private automatic-refund helper independently rejects registered entries and
owner/account mismatches. Fully resolved/refunded records with known provider
outcomes do not indefinitely block new work; provider uncertainty remains a
block even if an external fixture has changed the financial status.

No operator claim takeover, rekey, remote cancellation or retention policy was
added. Controlled SQL rekeying in the concurrency tests is a test fixture, not
a supported production API.

## Actual RED and GREEN evidence

The first frozen-source PostgreSQL run reproduced **11 failures** on the old
financial/recovery APIs: refund, settlement, resolution, renewal, relinquishment,
refund confirmation, recovery hint, automatic reconciliation, keyed charge,
unkeyed charge and the private automatic-refund bypass. These were actual unsafe
transitions, not missing-keyword `TypeError` failures.

The final frozen-source run passed **137 checks**, with no failures, errors or
skips:

| Selection | Checks | JUnit seconds |
| --- | ---: | ---: |
| New registered financial-claim cases | 66 | 8.915 |
| Existing registry and financial regression cases | 40 | 5.087 |
| Typed uncertainty and real-PG route propagation | 8 | 1.664 |
| Actual PostgreSQL/native-SDK controller | 13 | 30.266 |
| Genuine SDK/offline transport and isolated route controls | 10 | 2.648 |

The 66 new cases include the original 11 regressions, 42 wrong/missing-type/
foreign/stale/malformed-authority combinations across seven operations, two
no-legacy-downgrade cases, four resolved-history positive controls, five request
fingerprint controls and two actual PostgreSQL owner-lock waits. The latter
observe `pg_blocking_pids`, retain the old ORM row and prove that a committed
claim-hash change is read after the wait. Existing lock budgets were not relaxed.

Existing registry state probes now explicitly supply a valid claim, ensuring
PREPARED/RUNNING/UNKNOWN rejection still tests state rather than merely missing
authorization. Positive known-exit and stale-account tests likewise use the
appropriate claim. Assertions were not weakened.

Trusted known-exit SQL fixtures in financial tests are labeled as such: they do
not establish real SDK dispatch, complete report publication or remote stopping.
The separate 13 controller tests exercise real local SDK/PG boundaries. The ten
legacy transport controls are compatibility evidence, not blanket certification
of ambiguous remote failures. Existing timestamp deprecation warnings remain.

## Reproducibility and bounded execution

Artifacts are retained outside Git under the local disposable probe directory
`cp-ai-deadline-probes-20261020-qa01`. SHA-256 identities:

```text
RED archive backend-financial-claims-red-20261023-qa01-lf.tar
03b3398671932a515c9414fe740d8cdc41254bda700f33f40130ec3d9d595266
RED log pg-financial-claims-red-20261023-qa01.log
45864ae1d869e07835083337ce839dd707d32690d0dee765f43fdb7c5e09407b
GREEN archive backend-financial-claims-green-20261023-qa01-lf.tar
75a9ed52ee428cfc3daa3ba2af937f9cc766a6e5a1118d358b4d4535089d04d8
GREEN log pg-financial-claims-green-20261023-qa01.log
cac8e180f71044db4ed17503a58359ec6d411a1829b16d39ea2745157a84836f
Driver pg-fixture3151/run_one_pg_test.py
fa32e60449e4cda8de8ba2f07e4459636c05003e39771c9f49416b1ff04daecc
```

The immutable fixture image is
`sha256:430c828d053acf79d32b2cbe4d491367246ea68c5f05b84c0e4f5659ce8a29a5`:
Python 3.15.1, PostgreSQL 18.6, Psycopg 3.3.6, Groq 1.7 and HTTPX 0.28.1.
Five explicitly named related suites ran serially in one network-disabled,
read-only, non-root container with 512 MiB memory/swap limits, one CPU, 96 PIDs,
dropped capabilities and no production mounts. The driver permits five serial
selections rather than four; the per-node 120-second ceiling was unchanged.
No application deadline or concurrency timeout was increased.

The GREEN container `cp-deadline-pg-financial-claims-green-20261023-qa01`
exited 0, `OOMKilled=false`, and gracefully stopped PostgreSQL. No test service
from this run remains active. Empty-fixture create/stamp is not proof of the
entire supported historical migration chain. Three unchanged dependency inputs
were normalized CRLF-to-LF only before frozen-source verification.

Official release metadata and portable executable versions were checked for
PowerShell 7.6.8, Git 2.56.0.windows.3, GitHub CLI 2.103.0, Gitleaks 8.30.1 and
uv 0.13.5. The command runner's shell override still exposed PowerShell 7.6.5;
an explicit child invocation verified portable PowerShell 7.6.8 at its exact
path and is used for final checks/publication. Previous wrapper commands are
not retrospectively claimed to have run under 7.6.8. No global tool, daemon or
application dependency installation was changed. This is not a claim that the
whole application dependency graph is current; its Python pins still need a
coordinated refresh. The daily version heartbeat remains paused.

## Remaining activation and release gates

The standalone registered native controller is **not activated by the actual
route**. Trusted owner/reservation/request/deadline context and release of the
legacy parent owner transaction are still required before broker admission.
Actual settlement, heartbeat, compensation and report/cache publication must
carry the correct claim; this checkpoint fences financial publication markers,
not the whole actual report publication path. Final privacy/disclosure checks,
whole-phase DB/Redis/lock/settlement/cleanup budgets, honest waiting status and
NL/EN UI, full backend/PG/frontend/browser tests, supported migrations,
SBOM/license/CVE checks and retained-data/operator acceptance remain open.

No paid provider, deployment, main/inspection promotion, retained-data deletion,
claim-takeover policy or heartbeat activation occurred. The complete product
scope in the release plan remains in force.
