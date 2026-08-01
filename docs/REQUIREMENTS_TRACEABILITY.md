# Requirements Traceability

**Date:** 2026-07-29

**PDF phase:** 085 — Requirements traceability

**Status:** Partial pending exact-candidate closeout evidence

This document maps the current product contract to implementation and focused
evidence. It does not turn an existing file or an earlier passing test count
into proof about the final candidate.

## Candidate Snapshot

| Item | Observed state |
| --- | --- |
| Working branch | `codex/phase-116-final-closeout` |
| Current base commit | `dfde4971fc657bbb0f2ecf02b126ede9bd6163f7`; the final reviewed commit is pending |
| Final-closeout PR | `pending`; no PR number is assigned |
| Default branch | `origin/HEAD` reports `main` |
| Working tree | Deliberately dirty while Phase 116 is being integrated; source, tests, documentation, workflows, migrations, and generated frontend assets are not yet one frozen candidate |
| Build and test systems | Flask/Pytest; React 19/Vite 6/ESLint/node:test; Playwright; Docker Compose; GitHub Actions |
| Runtime artifacts | `.env*`, databases, logs, uploads, Playwright output, and `graphify-out/` are ignored; no `.env` file was read for this audit |
| Current closeout sources | `GOAL_COMPLETION_MATRIX.md`, `.planning/phases/116-reliability-closeout/116-VERIFICATION.md`, this trace, and `TASK_GRAPH.md` |

Generated `dist/` files are release artifacts, not implementation evidence.
Numeric results from older worklogs/reports remain historical until the final
commands are rerun against the frozen revision.

## Critical-Path Trace

| Product requirement | Implementation evidence | Focused verification evidence | Current status / remaining proof |
| --- | --- | --- | --- |
| Register, authenticate, and restore the correct founder session | `src/routes/auth.py`; `src/services/auth_service.py`; `changepreneurship-enhanced/src/contexts/AuthContext.jsx` | `tests/test_auth.py`; `tests/test_security_headers.py`; `src/contexts/auth-context.test.js`; API session/error contract tests | Implemented locally. Production register/login cookie attributes and missing-`Origin`/`Referer` cookie-auth denial have direct coverage (3 focused cases passed); final aggregate/browser and live-proxy results are pending. |
| Complete onboarding without inferring a safe state from an outage, stale user, or inconsistent regulatory vocabulary | `src/routes/onboarding_v1.py`; `src/services/first_snapshot_service.py`; `src/services/founder_operating_matrix_service.py`; `src/pages/OnboardingPage.jsx`; `src/pages/onboardingClassification.js`; `src/lib/onboardingState.js` | `tests/test_first_snapshot_contract.py`; backend/frontend `onboarding-regulatory-cases.json` fixtures; `scripts/check_onboarding_taxonomy_parity.py`; `src/pages/onboarding-classification.test.js`; first-run/localization/state-integrity tests | Implemented locally. The frontend consumes its Docker-context-local case mirror, CI rejects drift from the backend contract, and explicit `yes`/`unsure` fails closed to the cautious route. Final running-stack route/layout result is pending. |
| Start, save, and resume owner-scoped assessment work without cross-user, stale-save, or premature-completion races | `src/routes/assessment.py`; `src/components/assessment/assessmentResponseCompletion.js`; `src/contexts/AssessmentContext.jsx`; `src/contexts/assessmentSaveCoordinator.js`; phase routes and canonical-artifact sync | `tests/test_assessment.py`; collection/integrity tests; `src/components/assessment/assessment-response-completion.test.js`; assessment save/coordinator tests | Implemented locally. Exact Phase 2–4 required IDs and nested fields are backend-authoritative; incomplete answers stay saved without completing/unlocking/synthesizing. Latest focused evidence: 19 backend assessment/bridge cases and 5 frontend completion cases passed. Final aggregate/browser resume proof is pending. |
| Require authentication on every non-public API method and return non-leaking errors | `src/utils/api_auth_contract.py`; explicit public endpoint allowlist; `src/utils/public_error.py`; global type-only error logging | `tests/test_phase009_route_error_contract.py`; route-family security/error-privacy tests | Implemented locally: the live URL-map inventory probes both missing and invalid tokens. Resource-specific owner semantics still require direct tests when changed. |
| Keep dashboard empty, partial, failed, retry, race, and export states truthful | `src/hooks/dashboardDataLoader.js`; `src/hooks/useDashboardData.js`; `src/components/dashboard/UnifiedDashboard.jsx` | dashboard loader, stale-request, and full/partial failure/export-integrity tests | Implemented locally. Final browser fault-injection and visual evidence are pending. |
| Generate recommendations without fake AI success or unmetered provider calls | `src/routes/ai_routes.py`; `src/services/llm_client.py`; credit/rate-limit/consent boundary; `src/pages/AIInsightsPage.jsx` | provider-failure, pricing/credit, rate-limit, consent, metering, and confidence tests | Local fail-closed behavior is implemented. A real provider connection/call is explicitly excluded from this goal. |
| Replenish prepaid credits only through durable Stripe-hosted Checkout and signed, idempotent webhook reconciliation | `src/routes/credits.py`; `src/services/stripe_checkout_service.py`; `src/models/credits.py`; `migrations/versions/20260729_02_credit_checkout_lifecycle.py` | `tests/test_stripe_checkout.py`; `tests/test_operator_safety_stop.py`; `tests/test_credit_checkout_migration.py` | Implemented locally with deterministic signed-webhook simulations. A real Stripe verification event is excluded; the final exact-candidate rerun remains pending. |
| Reserve, settle, and refund credits without double spending or crossing owner/deletion boundaries | `src/services/credit_service.py`; immutable credit ledger/account models; owner/deletion fences | `tests/test_credit_service.py`; `tests/test_postgres_billing_action_boundaries.py` | Focused ledger and PostgreSQL boundary coverage exists. Final exact-candidate results remain pending. |
| Keep external actions owner-scoped, reviewed where required, queue-only, idempotent, recoverable, and stoppable | `src/routes/actions.py`; `src/routes/review_queue.py`; `src/services/user_action_service.py`; `src/services/action_queue_worker.py`; execution policy, receipt executors, callback signing, operator stop | action authorization/state/queue/recovery/review/sandbox/operator-stop tests, including `tests/test_delivery_recovery.py` literal-true, bounded-body, projection-failure, duplicate-retry, generic-bypass, legacy-ambiguous, and owner/idempotency cases | Implemented locally. Manual confirmation is literal-true, bounded, and replay-safe; legacy ambiguous delivery requires a separate owner resolution. A real external delivery and deployed worker result are not claimed; deployed external proof is excluded. |
| Keep workspaces, invitations, roles, and review decisions private and race-safe | workspace models/routes; `src/pages/WorkspaceTeamPage.jsx`; `src/pages/WorkspaceInvitationPage.jsx` | workspace RBAC, migration-head, invitation-flow/state, workspace-race, and accessibility tests | Implemented locally. Independent multi-user/non-technical-user validation is explicitly excluded. |
| Deliver durable, owner-scoped notifications and reminders without unbounded lists | notification models/routes/service/reminder worker; `src/pages/NotificationInboxPage.jsx` | notification/reminder pagination, ownership, worker, and accessibility tests | Implemented locally. No email-delivery claim is made for the in-app notification contract. |
| Export/delete founder data, honour consent, minimize support evidence, and apply only approved retention | privacy routes/service; consent routes; `data_retention_service.py`; `support_bundle_service.py` | privacy, logging-redaction, retention/legal-hold, and support-bundle tests | Implemented locally for the documented classes. Retention uses bounded page commits, explicit partial/rerun evidence, and an OID-verified UUID PostgreSQL test database; the expanded 28-case selection passed against isolated PostgreSQL 16. Production rights, backup-erasure, and legal/process approval remain operational release evidence. |
| Let an operator distinguish liveness/readiness, stop outbound capabilities, inspect safe metadata, and recover data | health/readiness and CLI commands in `src/main.py`; `operator_safety_stop.py`; operator/backup/retention/support runbooks | health, doctor, operator-stop, backup-runbook, retention, support-bundle, and production-config tests | Implemented locally. An isolated PostgreSQL restore recovered 87 application tables/86 sequences at `data_consent_append_only`, and isolated retention passed without changing the admin database. Compose/browser drills remain pending. |
| Migrate a fresh or representative PostgreSQL schema safely and enforce current-record concurrency invariants | Alembic migrations; `migrate_upgrade.py`; founder/current-record constraints | migration-head/bootstrap/prior-schema/rollback and founder-profile concurrency tests | Implemented. PostgreSQL 16 upgrade/downgrade/re-upgrade and founder concurrency passed (`8 passed`); `flask db check` reported no drift; the focused owned unit/migration selection passed (`40 passed, 3 skipped`). |
| Build and test the documented stack without implicit development overrides | canonical `docker-compose.yml`; Dockerfiles; `run-e2e.ps1`; CI/compliance workflows | deployment/config/release-guard tests; Compose and Playwright configurations | Implementation exists. Final all/compat E2E, clean-clone, pushed PR checks, and exact-revision artifact-diff proof are pending. |

Paths without a repository prefix in this table are relative to
`changepreneurship-backend/` or `changepreneurship-enhanced/` as appropriate.

## Scope Exceptions

The user explicitly removed four proofs from this goal. They remain unclaimed
and do not turn into repository gaps:

1. A real LLM/provider connection or call.
2. Proof against a real deployed external environment.
3. An independent non-technical-user result.
4. A real Stripe event where Stripe verification applies.

Local fail-closed behavior, deterministic provider/Stripe simulations, and
deployment configuration still require tests. The exceptions remove only the
real external event/result.

## Exact-Candidate Closeout Gates

These are still required before Phase 116 can be marked complete:

1. Freeze and normally review one commit without losing unrelated user work.
2. Run the final backend, frontend, lint, build, dependency, compliance, and
   source-contract gates against that revision.
3. Preserve the passing PostgreSQL migration/concurrency/backup/retention/
   pagination and isolated 200,000-row query-plan evidence.
4. Run the canonical Compose Playwright `all` and `compat` suites and the
   required 390×844, 768×1024, 1366×768, and 1920×1080 visual review.
5. Refresh the code graph and rehearse the exact revision from a clean clone.
6. Push the final-closeout PR (`pending`; no PR number is assigned) and monitor
   all required GitHub checks with the bounded repository wrapper:

   ```powershell
   node scripts/ci_monitor.cjs --repo OWNER/REPO --pr NUMBER --timeout-seconds 1800
   ```
7. Run the required Oracle consultation in the supplied ChatGPT conversation,
   link the PR, resolve every non-excluded finding, and record the final verdict.

Until these gates have authoritative results, use `pending`; do not paste an
older numeric test total into a current completion claim.

## Feature-Level Definition Of Done

| Feature class | Done when |
| --- | --- |
| Authenticated founder workflow | Session restoration, owner authorization, persistence, stale-request behavior, and denial paths have focused coverage; changed browser behavior is exercised. |
| Founder-data feature | Owner/non-owner behavior, redaction/export, deletion/rollback, logging, retention, and migration effects are covered. |
| UI feature | Loading, empty, partial, error/retry, success, stale-response, keyboard/focus, locale, and required viewport states match the API contract. |
| AI/provider feature | Consent, configured pricing, credit reservation/settlement, rate limit, provider failure, and truthful no-result behavior are covered. Real-provider proof stays excluded. |
| External action or billing feature | Ownership, approval, no self-review, queue/receipt idempotency, ambiguous delivery, callback signature, revocation, audit, retry, safe stop, and rollback/fail-closed behavior are covered. |
| Deployment/operations feature | Production configuration fails closed; migration, readiness, backup/restore, retention, support evidence, CI, and rollback procedures are verified for the exact candidate. Deployed external proof stays excluded. |

## Phase-085 Verification

Expected: each critical requirement names implementation, focused evidence, and
the exact remaining closeout proof.

Current result: the trace is refreshed against the working Phase-116 source and
uses no stale numeric totals. It remains **Partial** until the frozen revision,
final command results, PR checks, and Oracle outcome are recorded.
