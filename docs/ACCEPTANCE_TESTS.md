# Acceptance Tests

**Final-closeout PR:** [#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77)
is draft and unmerged.

**Latest pre-closeout pushed baseline:**
`3288b8070899e773ed79cf8386c494474bd3aa24`. Its exact-head backend `2,260 /
69`, frontend `197/197`, browser `84/84`, compatibility `4/4`, and named
aggregate/compliance/infrastructure checks were green. The final closeout delta
makes those results historical.

**Current candidate basis:** `3288b807` plus the final closeout delta. This
tracked ledger records named local evidence; it does not establish the
immutable containing SHA, hosted exact-head CI, final independent review,
clean-clone verification, or exact containing-commit graph. Those items are
intentionally out-of-band after push.

This file defines acceptance contracts and summarizes current local evidence. Exact
commands, environments, and detailed outputs belong in the
[Phase-116 verification ledger](../.planning/phases/116-reliability-closeout/116-VERIFICATION.md);
historical counts are not copied forward as current evidence.

## Required Commands

Run the smallest focused selection while implementing, then the complete
candidate gates:

```powershell
# Backend, from changepreneurship-backend
python -m pytest tests -q
python -m pip check
python -m pip_audit --strict --no-deps -r constraints-py315.txt

# Frontend, from changepreneurship-enhanced
pnpm run test
pnpm run lint
pnpm audit --prod
pnpm run build

# Browser, from repository root
.\run-e2e.ps1 -Suite ci
.\run-e2e.ps1 -Suite all
.\run-e2e.ps1 -Suite visual
.\run-e2e.ps1 -Suite compat
```

The PostgreSQL gates require a confirmed disposable PostgreSQL 16 database.
The recovery drill compares `pg_control_system().system_identifier` and always
requires target-database and target-cluster confirmations. Same-cluster use is
allowed only for literal-loopback disposable tests with additional source-
cluster and same-cluster confirmations. Commands must not implicitly load a
repository `.env` file.

## Acceptance Matrix

| Contract | Direct evidence | Expected result |
| --- | --- | --- |
| Production rejects test helpers, mock providers, placeholder secrets, provider keys/endpoints/models, unsafe proxy values, and malformed/non-finite/negative prices | `tests/test_production_config.py`; `tests/test_provider_readiness.py` | Startup/readiness fails closed without printing configuration values |
| Provider readiness is no-network and redacted | `provider_readiness.py`; `src/utils/provider_readiness.py`; focused tests | Nonzero exit for invalid/missing requirements; never claims account/model authorization |
| Canonical AI context is mandatory before any metered provider work | `tests/test_insights_provider_failure.py` | HTTP 503 `AI_CONTEXT_UNAVAILABLE`; no cache probe, provider call, charge, settlement, or ledger side effect |
| Legacy AI consensus/executive-summary aliases cannot bypass metering | `tests/test_external_error_privacy.py::test_legacy_consensus_routes_cannot_dispatch_or_bypass_credits`; `docs/API_RETENTION_MANIFEST.json` | Unauthenticated requests remain `401`; authenticated requests receive HTTP `410` `AI_CONSENSUS_ENDPOINT_RETIRED`, `credits_charged: false`, and no assessment/provider/credit side effect |
| AI work requires consent, configured pricing, sufficient credits, bounded usage, safe failure, and truthful no-result UI | provider, credit, consent, rate-limit, and browser tests | No fabricated provider success and no double charge/refund |
| Provider HTML is sanitized in the real browser implementation | `playwright/tests/insight-sanitizer.spec.js` | The CI selection reaches it through `@phase116`; scripts, SVG, images, handlers, styles, JavaScript links, and forbidden attributes are removed while the explicit formatting allowlist is preserved |
| Browser CI cannot omit the critical founder suites or silently accept failed prerequisites | `playwright/package.json`; `run-e2e.ps1`; `playwright/tests/critical-flows.spec.js`; static selection contracts | Both CI entry points select `@critical`; CF-A/B/C/C0/D/E/F/G/H remain selected and action, Value Zone, and export gates bring discovery to 38 critical tests; shared-state retry skips and unexpected prerequisites fail closed |
| Mutable browser workflows cannot contaminate the immutable draft source-of-truth fixture | `seed_draft_phase3.py`; `seed_action_lifecycle.py`; `playwright/global-setup.js`; `playwright/tests/action-lifecycle.spec.js`; deployment/dependency contracts | Compose seeds a separate `action_lifecycle` account and token; lifecycle tests never use `draft_phase3`; both E2E seeders stay outside the production runtime image |
| Every non-public API method authenticates and every registered method/path has runtime or retained-contract evidence | `tests/test_phase009_route_error_contract.py`; `tests/test_api_usage_audit.py`; `tests/test_api_retention_manifest.py`; `docs/API_RETENTION_MANIFEST.json` | Missing/invalid credentials denied; no unresolved orphan, invalid manifest row, or retired route; terse, padded route-name-only, and normalized duplicate retention decisions fail closed |
| Public errors/logs do not disclose exception details, secrets, founder content, or provider payloads | public-error, logging-redaction, provider, privacy, and support-bundle tests | Stable public code/message; internal type/code-only logging |
| Founder registration, login, onboarding, assessment save/resume, completion, recommendation, dashboard, and export remain owner-scoped and truthful | auth, assessment, onboarding, dashboard, privacy, deterministic E2E, and full browser suites | Critical path completes without stale cross-owner writes or fake recommendation success |
| Phase 2–4 completion is backend-authoritative | assessment completion and frontend mirror tests | Incomplete answers remain saved but do not complete/unlock/synthesize artifacts |
| Evidence and confidence cannot be self-validated | evidence/provenance/PostgreSQL/browser tests | Only fresh owned `DIRECT` or `BEHAVIORAL` evidence qualifies |
| Dashboard states distinguish loading, empty, partial, failed, retry, stale response, and success; export fails closed | dashboard unit/browser tests | No failure is converted into normal empty/success data |
| Action/review/external-delivery paths are owner/workspace scoped, queue-only, idempotent, recoverable, signed, and stoppable | action, review, worker, delivery-recovery, callback, and E2E tests | No synchronous fake delivery; duplicates/replays/ambiguous outcomes remain safe |
| Notification and reminder workers have independent liveness and synchronized safety stops | `tests/test_notification_reminders.py`; deployment-configuration checks; [`FINAL_OPERATOR_READINESS_TEST.md`](FINAL_OPERATOR_READINESS_TEST.md) | Expired/missing heartbeat fails worker health even when web is healthy; backend and both workers report the same configured safety-stop set |
| Account deletion is transactional, recoverable before dispatch, and stale-owner fenced | privacy, deletion recovery, PostgreSQL boundary, frontend, and browser tests | No partial deletion; owner-A completion cannot clear owner-B state |
| Resume uploads are authenticated, bounded, traversal-safe, in-memory, and fail closed on scanning/parser failure | resume/file-safety tests | Unsafe type/name/content rejected without writing attacker-selected paths |
| Core workflows are not subscription-gated | billing/route/browser contracts | Optional prepaid provider credits do not block non-metered founder work |
| Checkout uses hosted Stripe, one durable active obligation, and an instance-scoped client | `tests/test_stripe_checkout.py`; `tests/test_postgres_billing_action_boundaries.py` | Same-obligation ambiguous `CREATING` retries reuse the durable idempotency key; different amount, `OPEN`, duplicate-active, or `RECONCILIATION_REQUIRED` state returns sanitized HTTP 409 before provider contact; no mutable global SDK key |
| Stripe mode identity and runtime configuration are exact | Stripe/config tests | Test/live mismatch, non-Boolean `livemode`, inconsistent object identity, or whitespace-padded key/webhook/base URL fails closed |
| Credit conversion is deterministic | credit/Stripe tests | Decimal half-up conversion; any positive attributable cost consumes at least one credit |
| Webhook reconciliation is durable and idempotent | Stripe webhook inbox, checkout, reconciliation, and operator-stop tests | Duplicate/reordered events cannot double credit or reverse twice |
| Refund/dispute semantics preserve financial liability | Stripe/credit/privacy/PostgreSQL tests | Partial/full refunds, dispute withdrawal/reinstatement, overlap, already-spent negative balance, and erased-owner cases reconcile correctly |
| Legacy purchase identities gate service startup | `tests/test_stripe_identity_backfill.py`; deployment/release tests | Dry gate requires zero missing identities; apply requires exact confirmation, verified provider objects, and matching mode |
| Credit reversal schema is migration-safe | `20260808_01_credit_purchase_reversals.py`; migration/PostgreSQL tests | Upgrade creates constraints/indexes/FKs; before any DDL, downgrade refuses detached/erased-owner and active-owner identity, webhook, refund/dispute, reconciliation, adjustment, or reversal evidence |
| PostgreSQL runtime and migration URLs are explicitly disposable and cannot be rerouted | `tests/postgres_runtime.py`; `tests/test_postgres_runtime_guard.py` | Matching URL plus `*_CONFIRMED_DISPOSABLE=true` required; PostgreSQL scheme and delimited <code>test&#124;testing&#124;ci&#124;e2e</code> database-name token required; every query parameter and fragment rejected without echoing credentials |
| PostgreSQL recovery drill is truthful | `tests/test_backup_restore_runbook.py` | Reports `live_logical_stream`, never retained-backup proof; compares PG16 cluster identifiers and requires cluster confirmations; verified target claim; bounded drop/quarantine cleanup |
| Retained-backup proof remains separate | deployment evidence schema/runbook | Real retrieval, decryption, checksum, age/retention, ACL, restore, application-role, and cleanup evidence required |
| Release metadata is coherent | `scripts/check_release_metadata.py`; `tests/test_release_metadata.py` | Root `VERSION`, frontend version, changelog, and tag/release preconditions agree |
| Repository governance fails closed | `.github/repository-governance.json`; `scripts/verify_github_governance.py`; `tests/test_repository_governance.py` | Aggregate `Repository CI gate` cannot pass if a required job is absent/skipped/failed; live ruleset uncertainty exits nonzero. Current live required checks are absent and the protection PUT returned HTTP `404`, so Phase 068 remains Partial pending administrator action |
| Final local operator readiness is reproducible and truthful | [`FINAL_OPERATOR_READINESS_TEST.md`](FINAL_OPERATOR_READINESS_TEST.md); production Compose; `run-e2e.ps1 -Suite ci` | Seven production-mode services healthy; migration at head; liveness, safe degraded readiness, diagnostics, and three-runtime safety stops pass; browser `84/84` plus compatibility `4/4`; exact cleanup; no deployment claim |
| External evidence cannot fabricate proof or retain secrets | `tests/test_external_evidence.py`; four templates under `docs/evidence/` | `94/94` focused tests pass. Templates validate with `external_proof_performed: false`; provider/URL/Stripe-client credentials, GitHub token bodies from 36–255 characters, Slack tokens, compact JWTs, private-key PEMs, direct list-string secrets, placeholders, and false performed claims are rejected. Performed evidence requires an independently trusted exact commit SHA and bounded freshness, SHA-256 artifact/reference identifiers, the exact eight-service deployment inventory, provider quote/reservation/settlement integrity, structured canonical Stripe lifecycle proof tied to the checkout receipt, and Phase-081 commit binding. |
| Generated frontend assets are deterministic | two clean production builds plus tracked-`dist` comparison | Same file set/content; no unexplained tracked artifact drift |
| Runtime/secret artifacts are not tracked | filename/content scan and pinned secret scan | No `.env`, local DB, log, upload, browser report, key, or customer data committed |

## PostgreSQL Cleanup And Quarantine Contract

The supplemental recovery drill must bind a target claim to database name, OID,
and random token digest and reverify that claim before mutation. If a normal
drop fails, it may revoke `CONNECT`, disable connections, terminate only
sessions for the expected OID, quarantine the database, and retry a bounded
drop. An ambiguous claim yields `retained_ambiguous` and must not mutate the
target. Valid cleanup states are `dropped`, `quarantined`,
`retained_ambiguous`, and `not_created`. Host/admin loss and `SIGKILL`
still require an external TTL.

## External Proof Acceptance

The repository prepares deterministic boundaries for exactly four approved
external exclusions. None is claimed as performed:

- **Real provider-account/call result:** Phase 012 remains Implemented without
  a real authorized provider-call result; Phase 100 remains Implemented without
  real provider-account connection/proof. Both proofs are excluded,
  unperformed, and unclaimed.
- **Real deployed external environment:** hosting, DNS/TLS, infrastructure,
  retained-backup, and live-operator proof remain excluded, unperformed, and
  unclaimed.
- **Independent non-technical-user result:** this exclusion alone makes Phase
  081 Not applicable; automated or persona testing cannot claim independence.
- **Real Stripe event:** the authorized account, endpoint, keys, and financial
  event proof remain excluded, unperformed, and unclaimed.

These exclusions do not create a Blocked phase. Phase 068 alone remains Partial
until a repository administrator applies the declared `main` protection and
the verifier exits `0`. Exact containing-SHA/check evidence, merge, tag,
release, deployment approval, and rollout are separate workflow authority;
none is an additional external exclusion. PR #77 remains draft and unmerged.

Sanitized evidence must be stored outside source control and validated with
`validate_external_evidence.py`. No local simulation may set
`external_proof_performed: true`.

## Current Local Repository-Controlled Evidence

| Gate | Observed result |
| --- | --- |
| Backend runtime aggregate | **PASS locally** on Python 3.15.0 / official Alpine 3.24: `2,262 passed / 69 skipped / 0 failed` in `371.15s`; `pip check` clean. This run exposed and then verified the pypdf 6.21 text-extraction compatibility fix. Hosted Actions failed before starting steps (`steps: []`), so hosted CI and production acceptance remain pending. Historical Python 3.12 baseline: `2,260 passed / 70 skipped / 0 failed` in `342.41s`. |
| Python dependencies | **PASS**: `pip check` and strict `pip-audit` |
| Frontend | **PASS**: `197/197` tests, lint `0`, production audit clean |
| Deterministic host builds | **PASS**: two identical builds, `103` files and `9,362,755` bytes each; the existing `508.95 kB` chunk-size warning remains non-blocking |
| Compose | **PASS**: configuration resolves `9` services and the four-service application build completes |
| Release/workflow/runtime checks | **PASS**: release metadata `rc.2`, workflow parse `6` jobs, Node monitor `12` |
| API usage and retention decisions | **PASS**: `19/19`; `195` route-specific retained contracts; all inventory error sets `0`; generic/padded/duplicate decisions rejected |
| Production-mode operator readiness | **PASS**: PostgreSQL, Redis, ClamAV, backend, action worker, reminder worker, and frontend healthy; migration at head; liveness OK; readiness safely degraded; `doctor` clean; all three runtimes report the same stop set; cleanup complete |
| Browser fixture isolation | **PASS**: focused backend configuration/dependency selection `37 passed`; immutable `draft_phase3` and mutable `action_lifecycle` use separate seeded accounts and tokens |
| Code graph | **HISTORICAL PRE-FREEZE ONLY**: staged-index Graphify 0.9.5 recorded `815` manifest entries, `791` files selected for re-extraction, `8,752` nodes, `17,332` post-build undirected links, and `538` raw communities. The raw JSON had `0` absolute source paths, `0` missing, blank, or dangling endpoints, and `0` exact duplicate links. Two resolver self-loops remained: `input-otp` and `sonner`. Generated-report community and knowledge-gap summaries were excluded because they were internally inconsistent. Raw producer-edge collapse is not assessable from the persisted simple graph. Exact containing-commit Graphify is intentionally out-of-band after freeze/push |
| Browser/responsive | **PASS with truthful evidence boundary**: current isolated CI profile `84/84` plus compatibility `4/4`; historical full Playwright `670` total / `668` passed / `2` intentional conditional skips / `0` failures; historical standalone visual `11/11` and responsive `5/5`; refreshed privacy/deletion visible-browser QA has no product finding |
| Chrome DevTools Hercules | **PASS WITH TOOLING LIMITATION**: `21` tested / `0` product failures; immutable draft evidence/state, responsive layouts, controls, navigation/focus, sign-out, console, and network behavior passed. Exact-run screenshot files could not be persisted through the DevTools filesystem boundary; inline inspection completed and Playwright artifacts persist separately |
| Final review and clean clone | **OUT-OF-BAND**: prior scoped reviews and clean-clone evidence are historical only; final independent normal/high-risk reviews and clean-clone verification of the accumulated candidate must be recorded after freeze |
| Live governance | **PARTIAL**: required checks are absent and the exact branch-protection PUT returned HTTP `404` for the non-admin credential; administrator application plus live verifier exit `0` remains the sole Phase 068 requirement |

Supplemental live PostgreSQL 16 evidence also passed. The migration-path
selection completed `3` tests in `103.71s` on a fresh separate tmpfs database,
including the representative prior-schema upgrade/downgrade/re-upgrade path.
Runtime and concurrency boundaries passed `64` tests total (`49 + 15`) on a
fresh tmpfs PostgreSQL 16 runtime database. The live retention apply/legal-hold
gate passed `1` test in `6.14s`. This does not substitute for retained-backup
proof. The later live PG16 drill passed with
`backup_kind=live_logical_stream`, `cleanup_status=dropped`, and
`cluster_isolation=same_disposable_test_cluster`; the restored revision was
`credit_purchase_reversals` with `91` tables, `37` rows, and `88` sequences.
An independent query confirmed target count `0`. Retained artifact and restored
ownership/ACL remain false and require external operator evidence.

Browser detail: the current isolated Chromium CI profile passes `84/84`
(including all 38 `@critical` tests and the sanitizer) and compatibility passes
`4/4`. Historical standalone visual remains `11/11`, and the historical full
Playwright `670` total / `668` passed / `2` intentional conditional skips / `0`
failures. The full run executed mutable lifecycle evidence cases before strict
draft-state checks; separate seeded accounts kept `draft_phase3` immutable.
Manual responsive QA found one
375px Export-action clipping issue. Its fix passes frontend `197/197` tests and
lint with `0` findings. The focused post-fix responsive run passed `5/5` at
375, 390, 768, 1366, and 1920px with no horizontal overflow, clipped controls,
console/page errors, failed requests, or HTTP responses at or above 400. Scoped
Chrome DevTools Hercules QA added `21` tested / `0` product failures and
confirmed zero direct/behavioral draft evidence with
`MAPPED_UNVALIDATED` score `72`. DevTools could display but not persist the
exact-run screenshots because of its filesystem boundary; inline inspection
completed and persistent Playwright artifacts remain available.

The named local repository-controlled gates have the results above. The
immutable containing SHA and hosted checks remain out-of-band. The
authoritative matrix is `114 Implemented / 1 Partial / 0 Missing / 0 Blocked /
1 Not applicable`. Phase 068 alone awaits administrator-enforced branch
protection; Phase 081 is Not applicable solely under the independent
non-technical-user exclusion. Phases 012 and 100 remain Implemented while
their respective real provider-call and provider-account proofs remain
excluded and unclaimed. No performance claim is made for any of the four
exclusions: a real provider-account/call result, a real deployed external
environment, an independent non-technical-user result, or a real Stripe event.
