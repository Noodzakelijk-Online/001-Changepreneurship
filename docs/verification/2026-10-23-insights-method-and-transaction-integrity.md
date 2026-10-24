# Insights HTTP method and PostgreSQL transaction integrity

Date: 2026-10-23. Development checkpoint for draft PR136, targeting inspection.
Not production acceptance, registered HTTP activation or permission to promote.

## HTTP method regression and repair

The actual Flask route allowed GET/POST. Flask implicitly adds HEAD; the view
rejected only GET. Real authenticated HEAD requests therefore continued into
consent and, with active consent, the legacy service constructor. A constructor
trap stopped execution: this is not evidence of an actual paid call, financial
charge or production incident.

The frozen RED selection ran21 cases:8 HEAD failures,13 passing controls in
7.563s. Four consent-enabled HEAD cases reached the constructor trap; four
consent-disabled cases returned403 instead of405. The fixed view rejects every
non-POST method before consent/preparation/generation/billing. Authentication
still precedes that guard; implicit OPTIONS still uses Flask's normal path.

The unchanged RED tests then passed21/21 in7.929s. The surrounding frozen
selection passed197:21 method,3 quota/GET,120 provider/billing/publication,
40 shared HTTP policy and13 actual owned PostgreSQL/Redis controls. These
passed with zero failures/errors/skips; final fixture exit0/OOMfalse, graceful
PG shutdown. This first selection predates the transaction repair below and
is not presented as its verification.

The16 authenticated combinations cover GET/HEAD, Cookie/Bearer, active/inactive
AI and sensitive consent, and approved/unapproved request bodies. They assert
405/Allow:POST, zero preparation calls and zero ledger rows. Four missing or
invalid authentication controls retain401; HEAD responses have no body.
Automatic preflight has no generation. Synthetic approval text is not a real
signed-quote acceptance test. Legacy tests use isolated SQLite; actual owned
PG/Redis cases have their own explicitly separate storage scope.

## Publication guard regression and repair

The registered cache write/verify paths hold owner/execution/account/ledger
locks across fenced Redis I/O. Their previous final check retained only the
SQLAlchemy SessionTransaction identity before querying and taking row locks
again. A direct driver COMMIT/ROLLBACK can release PostgreSQL locks without
changing that Python object. A Connection-level commit/rebegin can retain it
while replacing its root transaction. Fresh authorization could then confirm
publication after a gap without the original authority.

The new real-PG RED test mutates the database transaction inside the existing
Redis evaluation seam for both publication and verification. Four raw-driver
variants cover commit/rollback while idle and commit/rollback followed by
explicit BEGIN and a newly assigned XID. The latter prove unchanged backend
PID, unchanged active SQLAlchemy objects and INTRANS status but a different
PostgreSQL transaction. Other controls replace the Connection root, replace the
Session transaction, or invalidate the connection.

RED:14 cases in2.651s. Ten incorrectly returned without AIExecutionUncertain;
the two invalidation cases raised uncertainty only after trying the second
authorization query. Two Session rollback/rebegin controls already passed.
This distinction is preserved: not all twelve failures were false success.

The guard now captures the original SessionTransaction, retained Connection,
root transaction, psycopg driver connection, backend PID and PostgreSQL XID
while initial locks are held. Before any post-I/O authorization query it checks
those exact local objects, open/noninvalidated state, INTRANS and a fresh PID/XID
query through that retained connection. The same checks surround the final
fresh authority read. It never requests a replacement connection after I/O,
reconnects, retries or reacquires an advisory fence after losing the guard.

PostgreSQL pg_current_xact_id deliberately assigns an XID when necessary. This
is a logically nonmutating transaction, not a promise of SQL READ ONLY mode.
Publication loss remains uncertain: Redis may contain the value, and the
settled CHARGED marker is preserved. No refund, marker resolution or claim
manufacture is added. The regression asserts rejection before a second
authorization query, no active session transaction after cleanup, and durable
charge/settled-marker retention.

## Final frozen-source verification

The intermediate frozen selection passed367 cases:76 publication,39 registered
service/SDK,98 financial-claim,120 provider/billing/publication,21 method and13
owned PG/Redis controls, zero failures/errors/skips. The fixture exited0/OOMfalse
and PG stopped gracefully. Four further post-authorization interruption cases,
full before/after ledger comparisons and a nonfunctional docstring clarification
were then added, so this intermediate pass is not final-source proof.

The final frozen source passes **371 focused cases**, zero failures/errors/skips:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| Registered publication, real PG / explicit Redis double | 80 | 11.719 |
| Registered service and actual offline SDK/PG controls | 39 | 88.913 |
| Exact financial/executor-claim PG controls | 98 | 14.888 |
| Existing legacy provider/billing/publication routes | 120 | 32.363 |
| Actual legacy HTTP method contract | 21 | 6.908 |
| Actual owned HTTP / PG / Redis controls | 13 | 43.312 |

The18 transaction-loss cases include the14 original scenarios and four new
raw-driver commit/rollback interruptions after the second successful authority
query, covering both actual write/verify callers. The14 original scenarios all
record exactly one authorization query. All18 compare the complete ledger
snapshot before/after, with fresh reads after cleanup. Existing exact-success,
ambiguous Redis acknowledgement, real backend termination and observed blocking
consent-revoker controls also remain green.

All six nodes run serially in one immutable nonroot/read-only/networknone
512MiB/one-CPU/96-PID fixture, no host ports, paid provider or retained data.
Python3.15.1, PG18.6, Redis8.10.2, psycopg3.3.6 and exact cached dependency
inputs remain unchanged. Startup10s, per-node120s,716800-KiB RAM and existing
operation/cleanup limits are unchanged. Final fixture exit0/OOMfalse; graceful
PG shutdown and no remaining running deadline fixture confirmed. Schema
create_all+stamp is not historical migration/retained-restore evidence.

All four changed Python blobs match the final frozen archive and parse; Git
whitespace and redacted incremental Gitleaks checks pass separately. Existing
datetime/xunit2 warnings remain. The Connection-rebegin fault cases also cause
SQLAlchemy's expected already-deassociated transaction warning during rollback;
the tests still require no active transaction and the complete unchanged ledger.
No warning, failure, assertion or timeout was suppressed to obtain a pass.

The external launcher's first final-run invocation rejected the host's default
PowerShell version before creating an archive or starting a fixture. Explicitly
invoking the verified portable7.6.8 executable started the recorded final run;
no system shell/global PATH was changed. This preflight rejection is not a
failed application test or an additional test execution.

Raw archives, logs and JUnit remain outside Git in the marked deadline-probe
folder. SHA-256 identifiers:

```text
HTTP RED archive: D36967A30EFEDD4AFFF58B749616D9DA56ECF543CE2D25D9F3A34CC3445B9218
HTTP RED log: ACBD038B27ACF3672B9B6888BB6C8046F40C525BB7C9A8529A450F1D79D25E8C
HTTP 197 archive: AAAFE6927F145BA86977FDA0BDCC010E9552AF3F7A967017116C3B5F3577B1EA
HTTP 197 log: EA6BD760FAED65EF9E7A9DC5E4B82B83A397E71BCF35EB6A95B601885F1C6AC5
transaction RED archive: 0D41CDE7F9555BB65F9B717564C3FFC83CF4CF3D708CBF0FDC076962E39E92B8
transaction RED log: EAA66BBC99EAEF1DE5A6371FE2F4BBCDE4DA42738B186D2044F6893A9114BF77
intermediate 367 archive: E134FFA4056EB9013E19D4975C698F4A7E5FF9D68C122F2A5DDFA2320B840FFD
intermediate 367 log: 69CCBA55F420CF59D4B166B1087E33D2325D629B81438D90440594C331E3624B
final 371 archive: 0CD49988B98B291254BB8F94F7536513B0EB2B39C3B688B180A5CB784BC71DFA
final 371 log: B0398205593D13202992EBD5E1A3D97DFDDE795E6A7CB9A259F519BF0AA585E7
HTTP method launcher: D3A03CCD770CD1B22E64582F9D7C20F650FFAFB789F36EB6609F4AC4515665F4
transaction launcher: EC07A9CF12190FE16C5EFA78D0209B4B5EE82CE067E375C26369C891304353F3
PG driver: 47F94B281A2091F7DDB28D7F4069943C8C040C08BF8392911EEA530A6A89BA55
fixture image: 619C003C5341B5B523F511DE059A7F64BE47AFB9BE40E4BFA6754AE976B3CF71
```

## Scope and remaining gates

The registered publication fixture seeds trusted local-exit metadata and uses
an explicit Redis protocol double. Its real PostgreSQL evidence is not a real
SDK run, all-store distributed transaction, final HTTP disclosure or owner-budget
acceptance. Existing real SDK/service and owned PG/Redis checks are reported
separately. No process can reconstruct locks lost during a transaction gap by
reconnecting or merely checking current consent.

The owned HTTP startup marker remains enabled: no public successful AI route
is activated by this change. Final response assurance still requires the exact
registered claim, executor/request incarnation, final wire response identity,
same retained database transaction through ready/ACK, fresh validation after
ACK, correct settlement-marker resolution/commit uncertainty, and confirmed
response/context/process cleanup. A retained Flask context alone is not proof.

Outer interception/body ownership, post-fork admission/pool lifecycle, complete
phase budgets, all financial paths, honest pending API/NL+EN UI, supported
migrations/retained restore, full release matrices and operator acceptance
remain open. Main/inspection and retained data remain untouched. No paid
provider, deployment, global/daemon upgrade or permission mutation. The daily
version heartbeat remains PAUSED.

Current primary documentation reports SQLAlchemy2.1.6; this cached fixture and
repository still pin2.1.5. No full dependency-currency claim is made. A coordinated
exact-version/hash, runtime, SBOM/license and regression refresh remains open;
the fixture's unchanged dependency inputs are checked byte-for-byte.

Diagnosis skill: actual RED requests/database mutations before focused fixes;
no acceptance assertion removed. Codebase-design skill: retain the existing
guard used by both actual registered write/verify callers, without an unrelated
receipt abstraction. Read-only review informs the design; it is not a test run.

Primary sources:

- [Flask3.1.3 automatic HEAD and OPTIONS](https://github.com/pallets/flask/blob/3.1.3/docs/quickstart.rst#http-methods).
- [SQLAlchemy2.1 connections and transaction invalidation](https://docs.sqlalchemy.org/en/21/core/connections.html#sqlalchemy.engine.Connection.invalidate).
- [PostgreSQL18 transaction identity functions](https://www.postgresql.org/docs/18/functions-info.html#FUNCTIONS-PG-SNAPSHOT).
- [Psycopg connection state and transaction methods](https://www.psycopg.org/psycopg3/docs/api/connections.html).
