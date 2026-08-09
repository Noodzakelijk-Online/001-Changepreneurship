# Technical Debt Register

The accumulated pre-freeze verification evidence is tracked in
[`ROADMAP_AND_BLOCKERS.md`](ROADMAP_AND_BLOCKERS.md). Repository-controlled
preparation is recorded, but exact-candidate closure remains out-of-band;
external phase exits are not hidden here as long-term technical debt.

| Priority | Debt or durable limit | Evidence | Exit condition |
| --- | --- | --- | --- |
| P0 | External service authorization is operational, not inferred from source or CI | Repository checks cannot establish provider, Stripe, SMTP, hosting, image-registry, or deployment account ownership/terms | Before enabling each service, record owner, terms, region, retention, billing, incident contact, and authorized proof |
| P0 | A live logical stream is not a retained backup | The current live drill passed, but truthfully reports `retained_artifact_verified: false` and `ownership_and_acl_verified: false` | Perform authorized artifact retrieval, decryption, checksum, age/retention, ACL, restore, application-role, and cleanup rehearsal |
| P1 | Abrupt PostgreSQL drill loss needs external TTL cleanup | Claim-bound normal cleanup cannot run after `SIGKILL`, host loss, or administrator loss | Configure and exercise an external TTL/reaper with the same name/OID/token claim and sanitized audit output |
| P1 | Retention automation intentionally covers only approved transient classes | Dry-run/apply, legal holds, bounded pages, locks, and expired-invitation secret redaction cover approved classes; founder records, immutable financial receipts, backups, and support bundles remain outside unattended cleanup | Approve each additional class, backup-erasure behavior, schedule, and restore/deletion drill before expansion |
| P1 | Legacy Stripe identity repair may need operational batching at large scale | The backfill is fail-closed, confirmed, resumable, and provider-verified, but provider rate limits and a very large historical population are deployment-specific | Define batch/window/rate policy from the real population and provider limits before running apply mode |
| P1 | Historical Stripe test/live rows require explicit operator policy | Mode mismatch correctly blocks repair/startup; source cannot decide whether a historical row belongs to an authorized live account | Inventory the real account modes, quarantine unsupported rows, and approve a reviewed repair/disposition |
| P1 | Owner-scoped API inventory does not prove every semantic ownership predicate | Central route authentication and retained high-risk isolation tests cover current paths | Require an owner/non-owner test whenever an owner-scoped query or route changes |
| P2 | E2E-only image CVE exception is time-bounded | The isolated non-production Playwright image carries the documented one-High exception with a 2026-08-30 review deadline | Re-review, replace, or eliminate the image before the deadline |
| P2 | Local query-plan evidence is not deployed capacity proof | Prior isolated PostgreSQL evidence used 200,000 rows and sub-second sampled page/count queries without temp spill | Set production SLO/capacity only after traffic and infrastructure are known |
| P2 | Worker throughput ceilings are not production benchmarks | Action/reminder workers have leases, recovery, retries, receipts, and focused tests | Add throughput/latency targets after production volume is known |
| P2 | Static API-caller proof is intentionally bounded to current source patterns | The live inventory is clean and no current caller is misclassified, but the extractor is not a complete JavaScript/Python/PowerShell or browser/HTTP-client interpreter. Report-only gaps include base-less Axios dot-segment normalization, Requests/HTTPX control-whitespace edge cases, overflowing non-decimal JavaScript `Number` literals, Werkzeug precedence, deeper wrapper/module reachability, shadowed base configuration, and additional constant-evaluation forms | Add a regression and the smallest runtime-faithful rule whenever one of these patterns appears in a real caller; replace static inference with instrumented build/runtime evidence if the supported caller language expands materially |

## Accumulated Pre-Freeze Verification Boundary

- The corrected final-worktree Python 3.12 backend result is `2,259 passed / 70
  skipped / 0 failed` in `599.97s`; the `70` skips are explicit
  conditional/environment cases, including unavailable disposable-PostgreSQL coverage.
  Focused AI/auth/retention/credit reports `168 passed`; `pip check` and strict
  `pip-audit` pass. Frontend reports `197/197`, lint `0`, and a clean production
  audit; historical pre-late-race browser reports `668 passed / 2 conditional skips / 0 failed` plus
  responsive `5/5`.
- Artifact and release plumbing is **PASS**: tracked `dist` contains `103` files
  / `9,362,809` bytes and matched an independent Vite build path-for-path,
  SHA-256-for-SHA-256, and byte-for-byte, with the existing `508.97 kB` warning. Compose resolves `9` services and
  the four-service build passes; release metadata `rc.2`, workflow parse `6`
  jobs, and Node monitor `12` pass.
- The current external-evidence focused selection passes `94/94`.
- A historical pre-freeze staged-index Graphify 0.9.5 run exists, but its output
  path and graph/inventory counts are non-durable and do not describe the
  corrected candidate. Exact-commit Graphify is pending after push.
- The PostgreSQL `live_logical_stream` drill passed with
  `cleanup_status=dropped` and independent target count `0`; retained artifact
  and restored ownership/ACL remain external.
- Exact containing SHA, final whole-candidate normal/high-risk reviews,
  clean-clone verification, exact-head CI, Oracle, and exact-commit Graphify
  evidence must be recorded out-of-band after freeze/push, without
  embedding a self-referential candidate SHA. An accepted final Oracle result
  clears the repository closeout gate for Phases 095, 096, 097, and 115 but
  does not perform any excluded external proof. The live governance query
  exited `2` and did not establish protection locally; owner/platform action is
  separate workflow authority.

No technical-debt placeholder hides a closeout boundary in this register. The
authoritative pre-exact-head/pre-final-Oracle matrix is **110 Implemented, 5
Partial, 0 Missing, 0 Blocked, and 1 Not applicable**. Phase 074 is Partial
until the corrected exact pushed head is green; Phases 095, 096, 097, and 115
are Partial until the final Oracle result for that head is accepted. Phase 081
alone is Not applicable under the independent-human exclusion. Exactly four
approved external proofs remain unperformed and unclaimed: a real provider-
account/call result, a real Stripe event, a real deployed external environment,
and an independent non-technical-user result. Branch governance and merge/tag/
release/deployment/rollout authority are separate workflow authority, not
additional exclusions or Blocked rows. Freeze-dependent exact-candidate
evidence is separately out-of-band.
