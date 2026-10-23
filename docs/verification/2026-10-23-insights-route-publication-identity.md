# Actual insights-route publication identity

Date: 2026-10-23. Wired legacy-route correctness repair; not activation of the
registered native/owned HTTP execution path or a complete release gate.

## Observed failure and repair

The actual metered route attempted readback after a lost cache-write
acknowledgement, but compared `cached_after_publication == report`. Python
considers `0.0`, `0` and `-0.0` equal. The cached report's `consensus.confidence`
allows finite integer/float values in range, while the canonical settled-report
digest distinguishes these representations. Two real-route controls reproduced
HTTP200 and clearance of the original settled attempt despite a different
schema-valid cached digest.

The route now fingerprints observed cache content with the existing shared
canonical report-identity function and compares it to the **original digest
recorded before settlement**, not a mutable report object. Readback/digest
exceptions remain inside the existing safe error path and log error type only.
A different/unconfirmed publication follows the existing locked compensation
policy: no report or usage receipt is disclosed, no successful resolution is
invented, and successful refund restores the exact balance/monthly spend while
retaining the settled identity in the refunded audit row. This does not authorize
refund of registered UNKNOWN work or change any financial authorization policy.

Exact readback remains valid after lost acknowledgement, including reordered
JSON object keys, because the canonical digest ignores key ordering. Current
schema rejection of floating-point scores is preserved rather than weakened.
No new provider dispatch/retry, cache authority, marker format or charge/refund
calculation is introduced.

## Evidence quality and test setup corrections

The new tests execute the actual Flask blueprint through its test client,
stored-session authentication, consent checks, canonical context, real signed
428 preview/approval, genuine Groq SDK with offline HTTP transport, production
parser/service/cache-boundary functions and real disposable PostgreSQL
charge/settlement/compensation. Redis is an explicit protocol double which
changes one serialized cache field and loses the write acknowledgement. Rate
limiting is disabled in this isolated blueprint fixture: this is **not** complete
main-app middleware, native Redis, owned-process or live provider acceptance.

The first trial used score integers converted to floats. Its schema precondition
failed before the cache observation: strict integer score validation already
rejects those values. Those three failures are test-setup evidence, **not** bug
reproduction. The revised RED retained one such input as a rejection control and
used the two valid confidence mutations. Both confidence cases failed on the
required HTTP503 assertion because the actual route returned200. Its third
failure exposed an incorrect test assumption that refunded audit markers should
be cleared; that assertion was corrected to require the original settled digest
to remain. Production retention was not changed to satisfy that assertion.

The subsequent five-case run passed, including both exact/key-order positive
controls. The final frozen-source run passed **205 focused checks**, no failures,
errors or skips:

| Selection | Passed | Seconds |
| --- | ---: | ---: |
| New actual blueprint/auth/offline SDK + PostgreSQL | 5 | 4.061 |
| Existing full provider-failure route module | 120 | 35.342 |
| Existing registered publication / PostgreSQL | 62 | 8.986 |
| Genuine SDK/offline transport regressions | 10 | 2.697 |
| Existing typed uncertainty / PostgreSQL | 8 | 1.747 |

Only the new route controls, registered publication and uncertainty selections
use actual PG in these nodes; the existing route/SDK modules use their own
SQLite/double-based fixtures. The driver bootstraps an empty disposable schema
and stamps it: this is not historical migration proof. All workloads ran
serially with the unchanged 512-MiB/one-CPU/96-PID network-disabled, read-only,
non-root fixture. Python3.15.1, PostgreSQL18.6, Psycopg3.3.6 and Groq1.7.0 use
cached exact dependency inputs; only the three documented unchanged dependency
line endings are normalized. The per-node120-second and RAM716800-KiB minimum
remain unchanged. The final container exited0, OOMfalse, PG gracefully stopped.
Existing datetime deprecation warnings remain. These results do not close the
historical full backend/PG/frontend/browser or migration/restore failures.

Logs, JUnit and frozen source archives are retained outside Git in
`cp-ai-deadline-probes-20261020-qa01`. Both changed Python blobs match the final
archive exactly and parse successfully; incremental redacted secret scanning and
Git whitespace checks pass separately. No raw runtime data or private credentials
belong in Git. SHA-256 identifiers:

```text
backend-route-claims-route-publication-red2-20261023-qa01-lf.tar
4ABF3DA826203C971E594110C3FD3457C217DB11DCAADEFEAD8CEB5EC3EB4F9A
pg-route-claims-route-publication-red2-20261023-qa01.log
6495BCC038A7875DC6780B1180741F18A4AF11D074462C8AC916BB673895FCEF
backend-route-claims-route-publication-final-20261023-qa01-lf.tar
64C15A82767C82A5EC4E6F542F8B1E3FDFE3784735A06E8F2E46A7BF3EC5B242
pg-route-claims-route-publication-final-20261023-qa01.log
081EEE68906F5234F08D5E0874D93C918C752ACC2AE3D9105FE105543628239C
pg-fixture3151/run_one_pg_test.py
A03F5C0C548852F6D3C9329116D8AFA6EB4C4A1B9D986086F4C93B450DA0D0A5
```

Portable PowerShell7.6.8, Git for Windows2.56.0.windows.3, GitHub CLI2.103.0,
Gitleaks8.30.1 and uv0.13.5 were rechecked against their official latest-stable
release endpoints. No install/global update was performed.

## Remaining full lifetime integration

Independent read-only review found no blocking defect in the repair and
identified the required genuine integration seam **before Flask dispatch**.
The route's limiter key function itself queries the session table, and limiter
storage uses Redis. Moving only the view's authentication into a process would
leave those waits outside its budget. The preparation helper's manual context
does not execute hooks or preserve cookie-origin policy by itself.

The [execution-lifetime ADR](../adr/ADR-20261023-ai-execution-lifetime.md#full-http-integration-constraints--2026-10-23)
now records the next shared-policy/real-dispatch seam, persistent quotas,
Cookie/Bearer and Origin parity, post-fork warm-owner lifecycle, exact claim
plumbing across financial/publication paths, and final privacy-fenced
response-ready/acceptance acknowledgement. These are remaining requirements,
not an implementation or acceptance claim. Optional extra regression coverage
includes in-process publisher alias mutation and a digest failure after visible
cache write; the current fix's exception boundary and immutable settled anchor
were source-reviewed, not newly fault-tested for those two injections.

The complete 44-component/13-foundation scope and recovered instructions remain
active. Main/inspection promotion, deployment, paid providers, production or
retained data, global/daemon updates and the paused daily version heartbeat are
unchanged. Application-wide latest-stable dependency acceptance remains open;
portable tools alone do not prove it.
