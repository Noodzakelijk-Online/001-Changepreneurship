# Requirements Traceability

**Date:** 2026-08-05

**PDF phase:** 085 — Requirements traceability
**Status:** Implemented; authorized exact-head CI and the mandatory final Oracle
verdict remain goal-level closeout gates, with owner review retained as the
final merge gate

## Candidate Snapshot

| Item | Observed state |
| --- | --- |
| Working branch | `codex/phase-116-final-closeout` |
| Verified implementation baseline | `9637aeaa1cb068bec9b170ef9667855d48b1c5db` |
| Current candidate | Remote [PR #77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77) pre-candidate head `81c2ec9b9b556c3b1360732f45d146ed7a5cb01d` is green. The exact authorized candidate is a local API-provenance delta on top of that head. The user has explicitly authorized committing/pushing it now; owner review remains the final merge gate. |
| Green implementation-baseline CI | [CI 30972875687](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30972875687), [License/SBOM 30972875716](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30972875716), and [MVP infrastructure 30972875685](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30972875685) passed; the PR body records exact current-head checks |
| Build/test systems | Flask/Pytest; React 19/Vite 6/ESLint/node:test; Playwright; PostgreSQL 16; Docker Compose; GitHub Actions. Pre-candidate remote-head backend CI is `1,771 passed, 66 skipped`. Before the latest continuation/loop-control fixes, the local provenance candidate passed `1,780 passed, 67 skipped, 14,439 warnings` in `388.03s`; the latest affected extractor/retention selection passes `6 passed`, with exact-head CI required after push. |
| Runtime artifacts | `.env*`, databases, logs, uploads, Playwright output, and `graphify-out/` are ignored; no `.env` file was read for this audit |
| Authoritative closeout sources | `GOAL_COMPLETION_MATRIX.md`, `.planning/phases/116-reliability-closeout/116-VERIFICATION.md`, this trace, and `TASK_GRAPH.md` |

Generated `dist/` files are release artifacts. Their correctness is proved by
the exact Ubuntu/Node build plus the unchanged-`dist` assertion, not merely by
their presence.

## Critical-Path Trace

| Product requirement | Implementation evidence | Verification evidence | Current status |
| --- | --- | --- | --- |
| Register, authenticate, and restore the correct founder session | `src/routes/auth.py`; `src/services/auth_service.py`; `changepreneurship-enhanced/src/contexts/AuthContext.jsx` | auth/security/API session tests; final backend/frontend/E2E jobs | Implemented. Strict production cookies and missing-origin cookie-auth denial have direct coverage. |
| Complete onboarding without inferring safety from outages, stale users, or inconsistent regulatory vocabulary | onboarding routes/services; shared regulatory fixtures; `OnboardingPage.jsx`; onboarding state/classification helpers | first-snapshot, parity, classification, first-run, localization, and final E2E tests | Implemented. Explicit `yes`/`unsure` takes the cautious route. |
| Start, save, and resume owner-scoped assessment work without stale-save, premature-completion, or stale-snapshot races | assessment routes/services; canonical artifact sync; response-completion and save-coordinator helpers | assessment/collection/integrity tests; 184 frontend tests; final E2E | Implemented. Required IDs/nested fields are backend-authoritative and failed recomputation invalidates the prior snapshot. |
| Keep evidence, confidence, assumptions, and phase gates provenance-based | evidence/assumption/phase-gate services; provenance migrations | evidence, assumption-provenance, PostgreSQL concurrency, and platform-source-of-truth tests | Implemented. Founder input cannot self-validate; only fresh owned `DIRECT`/`BEHAVIORAL` evidence qualifies. |
| Authenticate every non-public API method, isolate owners, and avoid leaking internals | central API auth/error contracts; owner-scoped routes/services | live URL-map missing/invalid-token probes, owner/non-owner tests, error privacy tests | Implemented. `api-usage-audit` inventories all `296` default method/path pairs with parsed runtime calls or explicit retained-contract evidence and zero unresolved orphans. |
| Keep dashboard empty/partial/failed/retry/race/export states truthful | dashboard loader/hooks/UI | loader, stale-request, full/partial failure, export-integrity, frontend and E2E tests | Implemented. |
| Generate recommendations without fake or unmetered live AI success | AI routes, consent/pricing/credit boundary, LLM client, AI Insights UI | provider failure, pricing/credit, metering, rate-limit, consent, and confidence tests | Implemented locally. Real provider connection/call is excluded. |
| Use durable hosted Checkout and signed idempotent webhook reconciliation | credit routes/service/models and checkout migration | Stripe simulation, operator-stop, migration, ledger, and PostgreSQL owner/deletion tests | Implemented locally. Real Stripe event is excluded. |
| Keep external actions reviewed, owner/workspace scoped, queue-only, idempotent, recoverable, atomic, and stoppable | action/review routes; action service/worker; callbacks; receipts; operator stop | action authorization, worker, delivery recovery, review, sandbox, and final E2E tests | Implemented. No real external delivery is claimed. |
| Keep workspaces, invitations, roles, and review decisions private and race-safe | workspace models/routes/pages | RBAC, invitation, workspace-race, review, and accessibility tests | Implemented. Independent non-technical-user result is excluded. |
| Deliver durable owner-scoped notifications/reminders with bounded pagination | notification routes/service/worker/UI | ownership, pagination, recurring delivery, cancellation, retention, frontend and E2E tests | Implemented. No email-delivery claim is implied. |
| Export/delete founder data, honour consent, minimize support evidence, and apply approved retention | privacy/consent/retention/support services and deletion recovery helpers | privacy, redaction, retention/legal hold, support bundle, deletion race, frontend and E2E tests | Implemented for repository-controlled behavior. Real deployed rights/process proof is excluded with deployed-environment proof. |
| Provide liveness/readiness, safe diagnostics, outbound capability stops, backup/restore, and recovery | health/readiness and operator CLI/services/runbooks | health, doctor, safety-stop, retention, backup/restore, support-bundle, Compose and CI tests | Implemented. |
| Safely migrate PostgreSQL and preserve current-record, owner-audit, and assumption-provenance invariants | Alembic migrations, `migrate_upgrade.py`, constraints and locking | migration path `1`, PostgreSQL boundary/concurrency `62`, full backend, retention, and restore gates | Implemented on the pushed candidate. |
| Build/test the documented stack without implicit development overrides | Compose/Dockerfiles, `run-e2e.ps1`, CI/compliance workflows | backend `1,771/66`, frontend `184`, exact E2E, Compose, secret, License/SBOM, import/build checks | Implemented. Real deployed external-environment proof is excluded. |

Paths without a repository prefix are relative to
`changepreneurship-backend/` or `changepreneurship-enhanced/` as appropriate.

## Scope Exceptions

The following real-world proofs remain explicitly unclaimed:

1. a real LLM/provider connection or call;
2. proof against a real deployed external environment;
3. an independent non-technical-user result;
4. a real Stripe event where Stripe verification applies.

Their local safety, consent, pricing, failure, signature, configuration, and UI
contracts remain implemented and tested.

## Remaining Goal-Level Gate

Repository implementation, clean-checkout, database, browser, security,
compliance, artifact, and current pre-candidate remote-head PR checks are
complete. The local API-provenance delta is explicitly authorized for push and
still requires green exact-head checks, followed by the mandatory GPT-5.6 Sol Pro audit in
the supplied existing ChatGPT conversation followed by remediation of every
substantiated non-excluded finding.

Required-check monitoring uses the repository's bounded wrapper:

```powershell
node scripts/ci_monitor.cjs --repo OWNER/REPO --pr NUMBER --timeout-seconds 1800
```

## Feature-Level Definition Of Done

| Feature class | Done when |
| --- | --- |
| Authenticated founder workflow | Session restoration, owner authorization, persistence, stale-request behavior, and denial paths are covered; changed browser behavior passes E2E. |
| Founder-data feature | Owner/non-owner behavior, redaction/export, deletion/rollback/recovery, stale-owner fencing, logging, retention, and migration effects are covered. |
| UI feature | Loading, empty, partial, error/retry, success, stale-response, keyboard/focus, locale, and responsive states match the API contract. |
| AI/provider feature | Consent, configured pricing, credit reservation/settlement, rate limit, provider failure, and truthful no-result behavior are covered; real-provider proof stays excluded. |
| External action or billing feature | Ownership, approval, atomic rollback, queue/receipt idempotency, ambiguity, callback signature, revocation, audit, retry, safe stop, and fail-closed behavior are covered. |
| Deployment/operations feature | Production configuration fails closed; migration, readiness, backup/restore, retention, support evidence, CI, and rollback procedures pass for the candidate; real deployment proof stays excluded. |

## Phase-085 Verification

Every critical requirement names implementation, executable evidence, current
status, and any preserved scope exception. The trace contains no obsolete red
run or unfrozen-candidate claim.
