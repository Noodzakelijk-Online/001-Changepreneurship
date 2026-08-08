# Technical Debt Register

| Priority | Debt | Evidence | Exit condition |
| --- | --- | --- | --- |
| P2 | External service authorization is operational, not inferred from code | Exact-head dependency and License/SBOM gates pass, but repository evidence cannot establish provider, Stripe, SMTP, or deployment service terms/account ownership. Real provider/Stripe/deployed-environment proof is explicitly excluded from this scoped closeout. | Before enabling each real service, record the responsible owner, terms, region, retention, billing, and incident contact; do not infer external authorization from code or CI. |
| P1 | Retention automation intentionally covers only approved transient classes | Dry-run/apply cleanup, legal holds, bounded pages, row locking, and expired-invitation secret redaction exist for notifications, reminders, and invitations. Founder records, immutable receipts, backups, and support bundles remain outside unattended cleanup. | Approve each additional class, backup-erasure behavior, and schedule before expanding the service; prove it with a restore/deletion drill. |
| P2 | E2E-only image CVE exception remains time-bounded | Exact-head dependency, secret, License/SBOM, backend, frontend, and E2E gates are green for `3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b`. The non-production Playwright image still carries the documented public-repository one-High CVE exception with a 2026-08-30 review deadline. | Re-review or eliminate the isolated E2E image exception before 2026-08-30; do not treat it as a production application-runtime vulnerability. |
| P2 | Local query-plan evidence is not deployed capacity proof | Isolated PostgreSQL 16.14 tests used 200,000 rows per collection and recorded `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` plans without temp spill; page and count queries stayed below one second locally. | Set production latency/capacity targets only after traffic shape and deployed infrastructure are known; deployed-environment proof remains excluded. |
| P1 | New owner-scoped behavior still needs semantic isolation tests | A central missing/invalid-token inventory now protects every non-allowlisted API method, and retained high-risk routes have direct owner-isolation coverage. That inventory cannot prove that every authenticated route applies the correct resource-owner predicate. | Require an owner/non-owner regression whenever an owner-scoped route or query changes. |
| P2 | Worker throughput ceilings are not production benchmarks | The separately executable action/reminder workers have leases, recovery, bounded retries, receipt reconciliation, and focused tests. No excluded deployed-runtime proof or production-volume worker benchmark is claimed. | Add worker load/latency targets only when expected production volume is known. |

Reassess this register before each release. Do not close an item from a source
review alone when its exit condition requires a deployed or legal evidence.

## Resolved Closeout Items

- Exact-candidate closeout evidence is no longer pending: implementation head
  `3b09d49d881202f0ce5d2ddd891d9d6c1895ac8b` passed all eight required jobs in
  CI `31232727902`, License/SBOM `31232727899`, and MVP infrastructure
  `31232727903`, then received a mandatory GPT-5.6 Pro Oracle `PASS`.
- Final frontend artifact/interaction evidence is no longer pending: tracked
  artifact consistency, exact E2E, responsive/accessibility/visual evidence,
  and exact-head frontend/build jobs are green.
