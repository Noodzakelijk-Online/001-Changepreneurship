# Claim-bound registered insights publication

Date: 2026-10-23. Internal publication prerequisite, not HTTP/native-route
activation, a distributed transaction or complete release acceptance.

## Why this increment precedes route activation

The registered service already retains exact private execution authority across
output rejection. The legacy cache publisher and cache reader do not accept that
authority. Directly using them after a registered execution would let cache
visibility stand in for current publication authority. Two controlled real-PG
baseline tests reproduced the gap through those existing methods: missing claim
at publication and a rekeyed claim at verification both returned confirmation.
These are future-integration counterexamples, not evidence that the unactivated
registered HTTP route exposed data in production. Legacy unregistered cache
behavior remains unchanged; the registered route must use the new entrypoints.

## Implemented boundary

`InsightsReportService.publish_registered_cached_report` and
`verify_registered_cached_report` require owner/reservation, prepared prompt,
exact report and private execution claim. They never fall back to legacy cache
authorization, charge, settle, refund, resolve a marker or create another SDK
request. Their private immutable observation has explicit `confirmed`, `denied`
or `unconfirmed` status. Boolean coercion raises rather than turning a denied
observation into truthy success. Default Flask JSON serialization is unsupported.

`credit_service.registered_publication_boundary` rejects any pre-existing parent
transaction before touching it, including read-only, dirty and already-flushed
transactions. The caller must explicitly finish its known transaction first.
The new API owns only its subsequent transaction and releases it with rollback;
it never silently commits, rolls back or removes a caller's transaction.

The API-owned transaction acquires the advisory erasure fence, canonical User,
exact execution, account and exact ledger locks. Fresh checks require:

- Active owner, current sensitive-data and AI-processing consent, admitted and
  not stopped execution, confirmed local exit and known provider success.
- Exact private execution ID/token and request fingerprint, owner/account/
  reservation match, correct action/category and attributable-v2 calculation.
- CHARGED, unrefunded settled marker binding the exact request and report digest
  to a still-live publication lease. Raw, resolved, expired and lease-less
  markers do not authorize this publication path.

All those locks remain held across the existing atomic Redis erasure-fenced
write and readback. A missing SET acknowledgement is not classified as "not
written". Readback must establish the exact cache payload under the same guard;
visibility alone confers no financial authority. A second fresh SQL check and
transaction-identity/lease check must succeed after I/O. A changed transaction,
backend disconnect, expired authority or failed rollback raises the shared
`AIExecutionUncertain`, preserving the existing financial marker.

The SQLAlchemy [invalidated-transaction rule](https://docs.sqlalchemy.org/en/20/core/connections.html#sqlalchemy.engine.Connection.invalidate)
is relevant: an invalidated in-progress transaction cannot silently reconnect
and continue as though its earlier locks were still held. The tests terminate
the actual PostgreSQL backend, rather than only injecting an ORM exception.

## Exact payload identity

`insights_report_identity.snapshot_insights_report` supplies one canonical,
detached JSON cache payload and SHA-256 digest shared with the existing route's
settlement digest. The existing internal metering/cache flags remain excluded.
Nested caller aliases are detached before cache I/O; claims never enter report
JSON or Redis values. Valid old report digest semantics are preserved.

An independent read-only review and an additional controlled test identified
that Python structural equality is not exact JSON identity: `False == 0` and
integer/float values can compare equal while their canonical digests differ.
Final readback now validates the observed cached schema and compares its canonical
digest, not Python equality. All three counterexamples failed with the earlier
comparison and pass in the final selection below. No assertion was weakened.

## Evidence and scope

Tests use real disposable PostgreSQL and actual production authorization,
settlement and cache-boundary functions. Redis is an explicit protocol double;
these tests do not establish native Redis/Lua/server acceptance. Known local
exit metadata is seeded for authorization controls and is not presented as new
native SDK/process proof. The separately rerun registered-service suite supplies
actual guarded offline SDK/PG evidence.

The tests cover absent/wrong/foreign/rekeyed claims, mismatched request/report,
raw/refunded/expired/lease-less/wrong-action/category/calculation records,
revocation, tombstones, unknown provider status and stop flags; exact valid
publication/verification; transaction preservation; lost write acknowledgements,
unavailable/fenced/changed cache; actual backend termination; and an observed
`pg_blocking_pids` publisher/revoker dependency. Controlled wall-clock advance
also checks lease expiry during Redis I/O without increasing any timeout.

The final frozen-source selection passed **327 focused cases**, with zero
failures, errors or skips:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| New registered publication / real PostgreSQL | 62 | 10.586 |
| Existing exact financial claims / real PostgreSQL | 98 | 14.055 |
| Actual registered service / guarded offline SDK + PostgreSQL | 39 | 97.634 |
| Existing route provider-failure regression | 120 | 32.560 |
| Typed execution uncertainty / real PostgreSQL | 8 | 1.625 |

The first functional snapshot passed its earlier 45 publication controls plus
the other 265 checks before the three JSON-identity counterexamples were added.
That earlier green result is retained, not substituted for the final source.
The final 62 publication cases include the original controls, twelve further
request/report/ledger binding cases, three exact JSON counterexamples, lease
expiry during I/O and private explicit-status behavior.

All workloads ran serially in one network-disabled, read-only/non-root disposable
fixture using Python 3.15.1, PostgreSQL 18.6, Psycopg 3.3.6 and the cached exact
dependency inputs. Resource limits stayed at 512 MiB, one CPU and 96 PIDs;
the per-node 120-second test budget was unchanged. The final container exited 0,
was not OOM-killed and shut PostgreSQL down gracefully. Existing deprecation
warnings remain; this is not a warning-clean or full backend-matrix claim.

All five changed Python sources are byte-compared with the final frozen source
archive. Only the documented three unchanged dependency inputs are normalized
from CRLF to LF. Incremental secrets, syntax and whitespace checks are separate
from the runtime selection. An independent source-only specialist review found
the JSON equality defect and confirmed its repair; no specialist test run is
counted as additional evidence.

Raw logs, JUnit reports and source snapshots remain outside Git in
`cp-ai-deadline-probes-20261020-qa01`. SHA-256 identifiers:

```text
backend-route-claims-publication-red-20261023-qa01-lf.tar
606FCFCD10739E4AF641C94BF308FD11071121956BC1A0B7817691BE4FC4CFA3
pg-route-claims-publication-red-20261023-qa01.log (2 baseline failures)
34E4BFFB24B02E56ACD47F0DAB4C2C932D16087CC8125EFEE54C6CD2B3C62FDA
backend-route-claims-publication-equality-red-20261023-qa01-lf.tar
2F7C204B1C61A6CBBCFBC480B7F2F64B80EB0628657124BE922B730F24AC865C
pg-route-claims-publication-equality-red-20261023-qa01.log (3 equality failures)
B1E186B83751CCBFD87AF6E3382494C4131B88E4F41346B49BAA7825FD3633C1
backend-route-claims-publication-final-20261023-qa01-lf.tar
B8D092082794AFCE4AAF503139FA2637487D95FA315D159C525F5CEEE2A89CEA
pg-route-claims-publication-final-20261023-qa01.log (327 passed)
8B540A2239FC97A76EBD63B24CED643A5024A6CF1278EC8C77F6FDE5214C623D
pg-fixture3151/run_one_pg_test.py
A15020C97FDCBFCF9D7F3C19750A0CB7DD2688AC19C043F48653A8526EC3DCA3
```

PowerShell 7.6.8, Git for Windows 2.56.0.windows.3, GitHub CLI 2.103.0,
Gitleaks 8.30.1 and uv 0.13.5 were rechecked against their official latest stable
release endpoints in this turn. No new dependency or global tool installation
was made, and this does not establish currency of the whole application graph.

## Remaining gates and precise limits

Holding PostgreSQL locks across Redis is **not** atomic PostgreSQL/Redis commit.
If the backend dies during Redis I/O, a Redis value may remain; the new API must
not confirm it or turn it into permission to clear/refund/retry. This does not
promise that no cross-store write can occur after database-only fence loss.
The final authenticated disclosure fence, erasure's Redis fence and durable
financial uncertainty remain necessary.

No sticky historical revoke/regrant invalidation after already-confirmed local
exit is introduced: the existing stop hook targets unfinished local executions.
Current consent and explicitly recorded stop state are checked; an operator
takeover/rekey, retention or remote-cancellation policy is not invented.

Whole-request deadlines remain open: parent auth/context/credit/settlement SQL,
pool/connect/DNS/socket waits, Redis lock acquisition and I/O, publication and
final disclosure still need one request-owned absolute budget with cleanup
reserves. Existing fixed Redis transport limits and a PostgreSQL lock alone do
not establish that property. No HTTP activation is performed by this increment.

The complete backend/PG/frontend/browser, supported migration/retained-backup,
SBOM/CVE/license, business-plan alignment and legal/operator/live-provider
acceptance gates remain open. The full 44-component/13-foundation scope remains
in force. No main/inspection promotion, paid provider, production data,
deployment, retained-data deletion, global/daemon upgrade or change to the
explicitly paused daily version heartbeat occurred.
