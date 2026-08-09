# Requirements Traceability

**Date:** 2026-08-08

**PDF phase:** 085 — Requirements traceability

**Status:** Repository-controlled `0.1.0-rc.2` implementation and accumulated
pre-freeze verification evidence are recorded. The authoritative
pre-exact-head/pre-final-Oracle distribution is **110 Implemented, 5 Partial,
0 Missing, 0 Blocked, and 1 Not applicable**. Phase 074 awaits corrected
exact-head green; Phases 095, 096, 097, and 115 await an accepted final Oracle
result for that exact pushed head. Phase 081 alone is Not applicable.

## Candidate Snapshot

| Item | State |
| --- | --- |
| Branch | `codex/phase-116-final-closeout` |
| PR state | [#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77) is draft and unmerged |
| Historical pushed branch tip | `c73e7dd99cbc637279903b442c6bc0fcfbefaad2`; its published checks are historical context, not current exact-head evidence |
| Accumulated candidate before ledger freeze | `0.1.0-rc.2` source, migrations, generated frontend artifacts, tests, workflows, and documentation; not yet an exact frozen candidate |
| Current verification | Observed pre-freeze PASS — Python 3.12 `2,259 passed / 70 skipped / 0 failed` in `599.97s`; focused AI/auth/retention/credit `168 passed`; frontend `197/197`, lint `0`, audit clean; path/hash/byte-identical `103`-file / `9,362,755`-byte host builds; historical full browser `668/2/0`; current focused deletion race `5/0/0`; responsive `5/5` |
| Release/workflow/tooling | Observed pre-freeze PASS — release `0.1.0-rc.2`; workflow parse `6` jobs; Node monitor `12`; `pip check` and strict audit. Historical pre-freeze staged-index Graphify 0.9.5 records `815` manifest entries, `791` files selected for re-extraction, `8,752` nodes, `17,332` post-build undirected links, and `538` raw communities; raw JSON has `0` absolute source paths, `0` missing/blank/dangling endpoints, and `0` exact duplicate links, plus resolver self-loops `input-otp` and `sonner`. Generated-report community and knowledge-gap summaries are excluded as internally inconsistent; raw producer-edge collapse is not assessable from the persisted simple graph |
| Exact-candidate gates | Exact containing SHA, final whole-candidate normal/high-risk reviews, clean-clone verification, exact-head CI, final Oracle, and exact containing-commit Graphify are out-of-band after freeze/push; never infer them from historical `c73e7dd` evidence or embed a self-referential claim. Historical Oracle evidence cannot clear the current gate; an accepted final Oracle result for the corrected exact pushed head clears Phases 095, 096, 097, and 115 |
| Runtime artifacts | `.env*`, databases, logs, uploads, browser output, and `graphify-out/` remain ignored; no `.env` file was read |

## Critical-Path Trace

| Requirement | Implementation | Direct evidence | Current state |
| --- | --- | --- | --- |
| Register, authenticate, and restore the correct founder session | auth routes/service, session/token contracts, `AuthContext.jsx` | auth, cookie, CSRF, route-map, and browser tests | Implemented; hardened backend and observed browser aggregates pass |
| Complete onboarding without treating outage/uncertainty as safe | onboarding routes/services, shared regulatory cases, classification/state helpers | taxonomy parity, first snapshot, first-run, localization, browser tests | Implemented; hardened backend and observed frontend/browser aggregates pass |
| Save/resume owner-scoped assessment work and complete only exact required answers | assessment routes/services, save coordinator, backend completion contract | assessment, collection, stale-save, response-completion, E2E tests | Implemented; deterministic real-route critical-path test added |
| Keep recommendation behavior truthful | AI route, canonical context, provider readiness, consent/pricing/credit boundary, deterministic fallback | provider/config/context/failure/rate-limit/credit/browser tests | Placeholder configuration rejected; canonical-context failure returns 503 before cache/billing/provider work. Phases 012 and 100 are Implemented; their respective real provider-call and provider-account proofs are approved exclusions that remain unperformed and unclaimed |
| Sanitize provider-authored insight output | real frontend sanitizer | `playwright/tests/insight-sanitizer.spec.js` | Module-path loading works from repository/container Playwright directories; sanitizer passes inside the historical pre-late-race local Chromium CI-profile run `83/83` and full browser `668 passed / 2 conditional skips / 0 failed`; exact-head PR CI remains out-of-band |
| Keep every critical founder browser suite in the CI selection and fail on unexpected prerequisites | `playwright/package.json`, `run-e2e.ps1`, `playwright/tests/critical-flows.spec.js` | static selection contracts and Playwright runtime | Both CI entry points include `@critical`; all 9 CF-A/B/C/C0/D/E/F/G/H suites and strengthened action/Value Zone/export invariants run among the historical pre-late-race local Chromium CI-profile `83/83`; retry-time skips and unexpected prerequisites fail closed; compatibility `4/4` and full browser `668 passed / 2 conditional skips / 0 failed`; current focused account-deletion race `5/5`; exact-head PR CI remains out-of-band |
| Keep evidence/confidence/progression provenance-based | evidence/assumption/phase-gate services and migrations | evidence, provenance, PostgreSQL concurrency, source-of-truth browser tests | Only fresh owned qualifying evidence may affect state; current live PostgreSQL runtime/concurrency boundary total is `64 passed` |
| Authenticate every non-public API method and inventory route use | API auth/error contracts, API usage audit service, retention manifest | route-map probes, usage-audit and executable-manifest tests | Implemented; hardened Python 3.12 aggregate and focused/static checks pass |
| Keep dashboard failure/retry/stale/export states truthful | dashboard loader, hook, UI | loader, stale-request, partial/full failure, export, browser tests | 375px Export-action clipping fix implemented; frontend `197/197`, lint `0`; focused responsive browser run `5/5` at 375–1920px with no clipping or horizontal overflow |
| Keep actions reviewed, queue-only, owner/workspace scoped, idempotent, recoverable, atomic, and stoppable | action/review routes, workers, receipts, callback signing, operator stop | authorization, worker, recovery, review, callback, E2E tests | Implemented; no real delivery claimed |
| Deliver durable notifications/reminders with independent worker health | notification service/routes/UI and reminder worker heartbeat | notification/reminder/health/Compose tests | Implemented; no email-delivery claim |
| Export/delete founder data and enforce consent, retention, and recovery | privacy/consent/retention/support services and deletion recovery helpers | privacy, legal-hold, support, deletion-race, frontend/browser tests | Implemented; hardened backend and observed frontend/browser aggregates pass |
| Keep uploads bounded and fail closed | resume parser/upload route, scanner boundary | resume/file-safety/scanner tests | Implemented; no deployed scanner claim |
| Preserve optional prepaid billing without forced subscription | credits routes/service/models and founder-facing pricing/billing UI | credit, billing, route, frontend/browser tests | Core workflow remains available without subscription |
| Create durable hosted Checkout before provider contact | `stripe_checkout_service.py`, checkout intent | Stripe checkout tests | Per-request client; no global SDK key |
| Reconcile payment/refund/dispute exactly once | Stripe webhook event inbox, checkout identities, adjustments, credit ledger | Stripe, reconciliation, credit, privacy, operator, PostgreSQL tests | Mode-aware semantic reversal is idempotent; a compatible ambiguous creation retry reuses the same durable obligation/key; incompatible, open, duplicate, or reconciliation-required obligations return sanitized HTTP `409` before provider contact; focused Stripe/owner-audit `75` plus PostgreSQL `5` pass |
| Preserve liability after already-spent reversal | credit account/ledger and purchase adjustments | credit/Stripe tests | Negative balance is recorded rather than fabricated away |
| Support erased owners safely | detached financial identities and privacy receipts | privacy/Stripe tests | Reconciliation remains possible without restoring personal ownership |
| Gate legacy purchase identity before service startup | `backfill-stripe-purchase-identities`, Docker/Render/release wiring | identity-backfill, deployment, release tests | Dry gate fail-closed; apply requires exact confirmation and provider verification |
| Migrate the billing schema safely | `20260808_01_credit_purchase_reversals.py` | unit and PostgreSQL migration tests | Downgrade refuses before DDL for active- or erased-owner identity, webhook, refund/dispute, reconciliation, adjustment, or reversal evidence. Focused unit `3`, live PostgreSQL 16 migration path `3` in `103.71s`, runtime/concurrency `64`, and hardened backend aggregate pass |
| Reject ambiguous PostgreSQL test routing | `require_disposable_postgres_runtime_url()`, `require_disposable_postgres_migration_url()` | URL guard and CI static tests | Exact disposable flag and delimited test-name token required; every query/fragment override rejected without credential disclosure; focused guard result `29 passed` |
| Diagnose production readiness without exposing secrets | doctor/readiness/provider readiness/operator CLIs | config/readiness/doctor/evidence tests | Values never printed; padded Stripe key/webhook/base-URL values fail closed; real account authorization is not inferred |
| Recover a disposable PostgreSQL copy truthfully | live-logical-stream drill | `tests/test_backup_restore_runbook.py` | Live PG16 result passed with `cleanup_status=dropped`, same-disposable-test-cluster isolation, revision/count/fingerprint/sentinel verification, and independent target count `0`; retained artifact/ownership/ACL stay false and external |
| Prove a retained backup | external deployment procedure/evidence record | real artifact evidence only | Part of the approved real deployed-environment exclusion; retrieval/decryption/checksum/age/ACL/restore/role/cleanup proof remains unperformed and unclaimed |
| Build and test the documented stack | Compose/Dockerfiles, `run-e2e.ps1`, CI workflows | backend/frontend/PostgreSQL/browser/dependency/compliance gates | Python 3.12 `2,259 passed / 70 skipped / 0 failed` in `599.97s`; focused AI/auth/retention/credit `168 passed`; frontend `197`, lint `0`, audit clean, identical host builds; Compose config `9` and four-service build; PostgreSQL, historical full browser `668/2/0`, current focused deletion race `5/0/0`, and responsive `5/5` pass |
| Prevent incomplete required CI from appearing green | aggregate `Repository CI gate`, governance policy/verifier, bounded monitor | workflow parse and governance tests | Workflow parse finds `6` jobs and Node monitor passes `12`. Bounded monitor: `node scripts/ci_monitor.cjs --repo OWNER/REPO --pr NUMBER --timeout-seconds 1800`. Live governance verifier exit `2` truthfully leaves repository-owner branch rules unproven; governance authority is separate from the four exclusions and from PDF phase classification |
| Version and release one coherent candidate | root `VERSION`, frontend package version, changelog, release checker/runbook | release metadata/release guard tests | `0.1.0-rc.2` metadata and local release guards pass; exact containing SHA, final reviews, clean clone, push/CI/Oracle/exact graph, tag, and release must be recorded out-of-band after freeze/push |
| Keep external proof truthful | four runbooks/templates and `external_evidence.py` | external-evidence tests | Templates remain `external_proof_performed: false`; `94` focused tests cover independently trusted exact commit SHA and bounded freshness, exact SHA-256 artifacts/references, the eight-service deployment inventory, provider quote/reservation/settlement receipts, structured canonical Stripe lifecycle proof, Phase-081 commit binding, Stripe client secrets, GitHub `gh[pousr]_`/`github_pat_` 36–255, Slack `xox*`/`xapp-*`, JWT, PEM, list strings, credential-bearing URL, and provider-key patterns |
| Complete the PDF response contract | matrix, reports, roadmap, task graph, worklog, `FINAL_HANDOFF.md` | link/marker/staleness scans | Implemented; accumulated documentation reconciliation and diff checks pass, while final exact-candidate review remains out-of-band |

Paths without a repository prefix are relative to
`changepreneurship-backend/` or `changepreneurship-enhanced/`.

## PostgreSQL Live Stream And Cleanup Trace

| Truth | Required behavior |
| --- | --- |
| Evidence kind | `backup_kind: live_logical_stream` |
| Retained artifact | `retained_artifact_verified: false` |
| Ownership/ACL | `ownership_and_acl_verified: false` |
| Integrity fields | `dump_sha256` hashes dump bytes only; sentinel proof is independent |
| Target claim | Database name + OID + random token digest; reverify before mutation |
| Normal cleanup | Drop only the verified target |
| Recovery cleanup | Revoke `CONNECT`, disable new connections, terminate only verified target-OID sessions, quarantine, bounded drop retries |
| Ambiguous ownership | Report `retained_ambiguous`; do not mutate |
| Result vocabulary | `dropped`, `quarantined`, `retained_ambiguous`, `not_created` |
| Process safety | Minimal endpoint-only child environment, absolute tool paths, shared deadline |
| Uncatchable loss | External TTL mandatory for `SIGKILL`, host loss, or administrator loss |
| Operator output | Sanitized structured action; no credentials or dump content |

## External Proof Trace

The exactly four approved external exclusions are orthogonal to PDF phase
status. Repository preparation and local deterministic verification do not mean
that an excluded external event happened.

| Approved external exclusion | Repository preparation | Real proof |
| --- | --- | --- |
| Real provider-account/call result | Consent, pricing, credits, canonical context, failure controls, readiness, runbook, and sanitized schema | Excluded, unperformed, and unclaimed. Phase 012 remains Implemented without a real authorized provider-call result; Phase 100 remains Implemented without real provider-account connection/proof |
| Real deployed external environment | Production config, migration, health, workers, rollback, recovery procedures, retained-backup procedure, and evidence schema | Excluded, unperformed, and unclaimed; no hosting, DNS/TLS, infrastructure, retained-backup, or live-operator proof is inferred |
| Independent non-technical-user result | Neutral exact 16-task protocol and result schema | Excluded, unperformed, and unclaimed; this exclusion alone makes Phase 081 Not applicable |
| Real Stripe event | Hosted Checkout, signed simulations, identity gate, runbook, and evidence schema | Excluded, unperformed, and unclaimed; authorized account, endpoint, keys, and financial event are still required for real proof |

Exact containing SHA, final whole-candidate reviews, clean-clone verification,
exact-head CI, final Oracle, and exact containing-commit Graphify are candidate
gates, not external exclusions. Merge, branch-governance, tag, release,
deployment approval, and rollout decisions are workflow authority, not extra
exclusions and not Blocked phase statuses. PR #77 remains draft and unmerged.

## Feature Definition Of Done

| Feature class | Done when |
| --- | --- |
| Authenticated founder flow | Session, ownership, persistence, stale-response, denial, and changed browser behavior are covered |
| Founder data | Isolation, redaction/export, transactional deletion/recovery, retention, migration, and logging are covered |
| UI | Loading/empty/partial/error/retry/success/stale, keyboard/focus, locale, and responsive states match API truth |
| AI/provider | Consent, pricing, credit, quota, context, provider failure, sanitizer, and truthful fallback are covered |
| Billing/external action | Ownership, approval, atomicity, idempotency, ambiguity, signatures, reversals, liability, audit, retry, stop, and recovery are covered |
| Deployment/operations | Production guards, schema, readiness, workers, recovery, compliance, exact CI, and rollback pass for one immutable candidate |

## Phase-085 Result

This trace maps every critical requirement to implementation, accumulated
pre-freeze evidence, exact-candidate out-of-band gates, and truthful excluded
external proof. The authoritative pre-exact-head/pre-final-Oracle distribution
is **110 Implemented, 5 Partial, 0 Missing, 0 Blocked, and 1 Not applicable**.
Phase 074 remains Partial until the corrected exact pushed head is green.
Phases 095, 096, 097, and 115 remain Partial until the final Oracle result for
that head is accepted. Phase 081 is Not applicable solely because the
independent non-technical-user result is excluded. Phases 012 and 100 remain
Implemented; their respective real provider-call and provider-account proofs
remain excluded, unperformed, and unclaimed.
