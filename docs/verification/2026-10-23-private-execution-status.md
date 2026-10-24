# Private execution status and honest consent/deletion waiting — 2026-10-23

Development checkpoint after `ce8f60695601047a717d46b884a6addf57911d24`.
Not full release acceptance, rendered UI proof, public owned-HTTP activation,
deployment or approval to promote to main. The recovered product scope remains.

## Implemented

- `GET /api/v1/privacy/execution-status` returns versioned owner-only aggregate
  evidence, never execution/reservation/claim IDs, bearer tokens, prompts,
  provider responses or another owner's status. `GET /api/v1/consent/status`
  retains its existing consent metadata and includes the same projection.
- Authentication scalars are copied before releasing the auth read transaction.
  A fresh service transaction takes the canonical erasure fence, locks the
  scalar owner and exact session identity/token, checks activity/expiry and
  rechecks expiry after the reads. SQL waits use the remaining two-second work
  budget, at most750ms statement/300ms lock timeout per query. Successful rollback
  and a final budget check precede disclosure. A driver/OS/pool call is not
  claimed universally interruptible by these SQL limits.
- Projection distinguishes unconfirmed local execution, actual stop intent,
  and unresolved SDK provider/credit outcome. `local_stop_pending` requires
  both an unconfirmed exit and a recorded stop request. Consent-only withdrawal
  is not described as an account-deletion request. No-blocker is explicitly NOT
  erasure completion, financial clearance, provider cancellation or retry/refund
  authority. Status failures are unavailable/unauthorized, never a clear state;
  successful and tested error responses are `private, no-store`.
- The consent screen validates all known category booleans and the versioned
  execution schema. Initial/failed reads show unknown, not nine invented revoked
  choices. One mutation at a time; the committed acknowledgement is followed by
  a fresh GET, not a local Boolean inversion. Saved-but-readback-unavailable and
  unconfirmed-write states are distinct. A manual status refresh only reads;
  there is no automatic POST retry. Fresh server choices also determine the
  saved notice if another choice raced. Owner/session replacement and unmount
  quarantine late responses; page keys reset state across owner/generation changes.
- AI-pending deletion responses retain the original protected operation UUID.
  A validated optional v5 `execution_pending` display hint survives reload under
  the existing owner/session generation and existing24h recovery expiry. It
  clears, and cannot coexist with, a mutation-retry classification. The hint
  never authorizes a retry or deletion, and does not extend retention. On reload
  it is explicitly an earlier observation, not current execution proof.
- New waiting/status copy is NL/EN. The deletion screen links to authenticated
  execution status; receipt recovery stays credential-free and completed-receipt
  only, with existing rate-limit cooldowns. Even a cleared execution observation
  does not auto-resubmit deletion: operator/support review of the same protected
  operation remains necessary. Surrounding legacy privacy-page copy is still
  partly English; a complete localization/browser gate remains open.

No model/schema, financial reconciliation/refund/retry authority, runtime TTL,
paid provider, retained dataset, global tool installation, permissions, deployment,
main/inspection ref or paused-maintenance setting was changed.

## Verification and precise limits

Final backend selections pass82 distinct scoped checks, not82 new tests and not
a complete backend matrix:

| Selection | Passing checks | Scope |
| --- | ---: | --- |
| `privacy3` | 80 | 32 new PG projection/API/real consent commit-and-readback;38 existing privacy regressions;7 PG append-only;1 ORM append-only;2 AI-context consent |
| `privacycontracts` | 34, of which2 additional | Repeats the32 new checks;2 actual registered retention/retired-route checks, including unauthenticated status denial |

The new32 cases cover outer/SDK active versus stopping, stopped-but-uncertain
outcomes, retained charges, no writes, strict redaction, other-owner isolation,
exact session identity/activity/expiry, expiry during a delayed query, an actual
PostgreSQL owner-row lock timeout, fresh-transaction refusal, query/rollback/
absolute-budget failures, real GET authorization/no-store errors, and actual
revoke/regrant POSTs followed by GET without erasing durable stop intent.
Manual SQL exit transitions in projection fixtures are explicitly NOT native
exit/cancellation evidence; earlier native probes remain separate dated proof.

Both final containers exited0, no skips/errors/failures/OOM, and gracefully
stopped their disposable PostgreSQL server. One workload at a time, serial nodes,
network-disabled/read-only/nonroot, one CPU,512MiB, original120s node cap and
716800KiB host free-RAM floor. Empty disposable schema bootstrap is not retained
database migration/restore acceptance. Dependency versions were not substituted;
only the three unchanged dependency inputs receive checked LF normalization.

Frozen SHA256 archives:

- `privacy3`: `7ffbd2e72b91d13319d8639b51e5ac9e594de0f0e209e4bc4d3de71befcb1526`
- `privacycontracts`: `5a885b5fcc67c70cc18a379c762825d988e4eedca52f66a2c668c55e38ebe1b1`

Image: `sha256:619c003c5341b5b523f511de059a7f64be47afb9be40e4bfa6754ae976b3cf71`;
Python3.15.1, PG18.6, Redis8.10.2, Groq1.7, psycopg3.3.6, pytest9.1.1.
The initial11-case RED run failed for the then-missing module; the implemented
11-case and expanded30-case runs passed before the final32-case selection.

Frontend native Node26.12.0 serial run: **919 tests,918 passed,1 failed**, no skips
or cancellations. The remaining test is `dependency-security.test.js` / actual
Vite→PostCSS→Nano ID resolution: `Cannot find module 'vite/package.json'` because
the prior local dependency cleanup removed that graph. This remains RED, not
waived, stubbed, skipped or relabeled a complete pass. An older source-shape
assertion was updated to follow the extracted consent categories and preserve
the explicit insolvency text version; that regression now passes.

Only the previously approved offline Zod4.6.7 package is resolved through an
external Node loader; no install scripts, new download, lockfile change, source
substitution or global module/PATH change. Ten changed JS/JSX files are hashed
before/after the final run and unchanged. A separate network-disabled existing
Python image parses those same ten files with tree-sitter JavaScript/JSX, exit0.
This is syntax evidence only. The first preload attempt rejected a Windows
`C:/` specifier; the corrected runner uses `file:///`, with failed logs retained.

ESLint could not start because its local module is absent. No build or rendered
browser validation occurred. Browser plugin not available; the regular Playwright
fallback/test environment has not been started under the retained light-check
restriction while Robert's scoped UI-environment question is unanswered. No new
browser installation or other app/process shutdown was attempted. Helper/state
tests and syntax parsing do not establish actual layout, assistive technology,
React remount/effect behavior or rendered reload/owner-switch interactions.

Evidence remains outside Git in `cp-ai-deadline-probes-20261020-qa01` and
`cp-privacy-status-ui-light-20261023-qa01`; no runtime logs, browser recovery
bearers, databases, credentials or generated assets are committed. The latter
contains `node-tests-3.json`/`.log` and exact final source hashes.

## Next gates

Restore/verify the exact frontend graph within the approved resource scope;
run lint/build, the dependency-graph test, then real NL/EN desktop/mobile browser
interaction checks (load/error, revoke/save, stale owner, reload, pending deletion,
receipt-only completion). Complete localization, supported-runtime/full product
verification, runtime ingress/pool lifecycle and durable approval/idempotency,
provider/payment, migration/restore, latest-stable/SBOM/license, CI and operator
gates remain open. Do not infer a cleared financial/deletion gate from this
read-only endpoint, or promote a partially verified draft to main.
