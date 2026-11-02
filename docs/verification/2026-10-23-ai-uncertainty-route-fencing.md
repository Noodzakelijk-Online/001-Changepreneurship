# AI uncertainty through the metered route — 2026-10-23

Status: **71 focused checks pass; native controller activation still pending**.
This repairs uncertainty propagation in the actual report service and route.
It does not switch the synchronous SDK call to the registered controller, prove
a whole-request deadline, or complete the founder-facing waiting workflow.

## Defect reproduced before repair

The new native controller's `AIExecutionUncertain` could reach the existing
service's broad provider-exception handler. That handler converted it to
`{'_fallback': true}`, which invoked the ordinary route refund path. If the
exception instead reached the route directly, its generic exception handler
also attempted refund. Neither is appropriate authority to clear an uncertain
execution/reservation; a missing registration ACK may leave only the committed
raw receipt, so the absence of a registry row cannot justify that refund.

The first frozen run had **six failures**:

- `_call_groq` and `generate_report` both swallowed the same controlled typed
  uncertainty instead of propagating the identical exception instance.
- Four real-PG route cases (service-fallback/direct-exception, raw-only/registered
  UNKNOWN) invoked refund; registered cases also consulted refund confirmation.

These are controlled exception-propagation probes, not an observed production
incident or native cancellation proof. Quotes/signatures, consent reads, actual
raw reservations and ledger/account arithmetic execute production code against
fresh disposable PostgreSQL. Authentication is explicitly supplied by the test;
this does not re-prove the authentication middleware.

## Implemented contract

The shared exception lives in lightweight `ai_execution_errors.py`; the
controller keeps its existing import binding, preserving class identity.
`_call_groq` re-raises it before JSON/generic fallback handlers. The existing
generation helpers already propagate exceptions unchanged. No provider JSON
field, flag or sentinel is used to convey financial control authority.

The actual route catches it **before** generic refund/settled compensation and
returns HTTP503 with this constant payload:

```json
{
  "success": false,
  "error": "AI execution could not be confirmed. The reservation requires reconciliation before retrying.",
  "error_code": "AI_EXECUTION_UNCONFIRMED",
  "execution_status": "pending",
  "retryable": false,
  "reconciliation_required": true
}
```

There is no report, usage receipt, cost/balance, zero-charge/refund assertion,
local-stop/remote-cancellation claim or completed-erasure receipt. Logs and
responses do not interpolate exception payloads. The handler does not refresh
an expired ORM owner or query a failed database session. Any already-started
publication heartbeat is stopped best-effort without clearing financial markers;
ordinary request teardown releases the session. Native cleanup and durable
execution evidence remain the controller's responsibility, not this catch.

The tests verify zero refund/refund-confirmation/settlement/resolve/relinquish
calls, the retained raw CHARGED receipt and exact account debit/spend after a
fresh session/connection, closed controlled SDK clients, no cache publication,
and no sensitive test exception text in response/logs. An explicit second HTTP
attempt with the original signed quote cannot dispatch again or create a second
receipt. Two further cases abort a real PG transaction with division-by-zero
after expiring the authenticated ORM owner; the safe503 response still returns.
They were added after the six-case RED and pass in the final eight-case suite.

## Final serial verification

| Suite | Passed | Failures/errors/skips | Time |
| --- | ---: | --- | ---: |
| New typed service/real-PG route uncertainty | 8 | 0/0/0 | 1.607s |
| Actual registered PG/native-SDK controller | 13 | 0/0/0 | 30.126s |
| Registry/financial fencing | 40 | 0/0/0 | 4.984s |
| Existing real-SDK offline transport/route controls | 10 | 0/0/0 | 2.349s |

The last suite uses the genuine SDK with substituted HTTP transport and isolated
SQLite route fixtures. It preserves the existing ordinary legacy failure/refund
and success/settlement/cache behavior. That compatibility is **not** acceptance
of ambiguous legacy timeout billing. The13 controller cases use real SDK
loopback sockets and PostgreSQL, separate from controlled propagation failures.
No external network request, paid provider or production data is used.

One fresh network-disabled, nonroot/read-only fixture ran the suites serially
with Python3.15.1, PostgreSQL18.6, Psycopg3.3.6, Groq1.7.0 and HTTPX0.28.1.
Bounds:512MiB RAM/swap,1 CPU,96PIDs, dropped capabilities/no-new-privileges.
Final inspection: exit0, OOM=false; PostgreSQL gracefully stopped. The green
run was deferred while host free RAM was below716800KiB and started only after
that preflight recovered. No user application, retained DB/volume/archive or
system tool installation was changed.

Frozen full-backend/diagnostic archive:
`78ca32b3c1a41b061ce10d162e84dda222bbe4d93bd566170531bc2c6a45b7d0`.
Only the three content-identical dependency inputs were line-ending normalized;
all other archived bytes were unchanged. Driver SHA256:
`b899c837b4ede1459c7c091a378356efe49eec619b22717e79f1127256d14590`.
RED archive:
`21f0f4ea2eb00ceb4a1c3876ebe68a9981df1798f652658e4054d7705371784e`.
RED log:
`104729af83860986249c7f46d3f1ba8e30546e43e42cdac98b3f8f31f9305b9d`.
Final green log:
`fbcdbd2af82bc5714ce77999013a5623806d5a0d441ab47def0b77ef9b822fa5`.
Raw logs, JUnit and synthetic DB artifacts stay outside Git. Read-only specialist
review found no blocking issue in the scoped change; it did not execute tests.

## Remaining activation/release work

This removes two unsafe propagation paths **before** activation; it does not
activate the registered runtime. Next: trusted immutable owner/reservation/
request/deadline context, explicit release of the old parent owner transaction
before broker preparation, claim-bound financial/publication mutations, bounded
DB/Redis/settlement phases, final privacy disclosure checks and actual full route
success/stop/uncertainty tests. Then connect and verify waiting/status/reload UI.

Keep the broader release requirements intact: full backend/frontend/browser
matrices, supported migrations/retained-backup restoration, image/SBOM/license
checks, coordinated app Python3.15.1 pins and dependency currency, remaining
venture components and private-resource/plan/provider/operator acceptance.
Existing datetime deprecation warnings remain, not silent warning-free proof.
No main/inspection promotion or deployment; version heartbeat remains paused.
