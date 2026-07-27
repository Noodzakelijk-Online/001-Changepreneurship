# Requirements Traceability

Date: 2026-07-23
PDF phase: 085 — Requirements traceability
Status: Partial — source and automated evidence are mapped below; the required live, authenticated deployment evidence has not been produced.

## Snapshot

| Item | Observed state |
| --- | --- |
| Branch / commit | `main` at `6b08e394f36876843b3ccb2ec33ce96a3f3b7321` |
| Default branch | `origin/HEAD` reports `main` |
| Working tree | Deliberately dirty: product, migration, test, documentation, generated `changepreneurship-enhanced/dist/`, and untracked agent/test files are present and preserved. |
| Build and test systems | Flask/Pytest backend; React/Vite/ESLint/node:test frontend; Playwright smoke tests; Docker Compose; GitHub Actions in `.github/workflows/ci.yml`. |
| Hidden/runtime artifacts | `.env*`, local databases, logs, uploads, Playwright results, and `graphify-out/` are excluded by `.gitignore`. No `.env` file was read for this review. |
| Current evidence docs | `CRITICAL_PATH.md`, `ACCEPTANCE_TESTS.md`, `FINAL_VERIFICATION_REPORT.md`, `GOAL_COMPLETION_MATRIX.md`, `TECHNICAL_AUDIT.md`, and the security/operations reviews cited below. |

The dirty tree means this document records the inspected state, not a release commit. Generated `dist/` changes are user-owned and were not used as source-of-truth evidence.

## Critical-Path Trace

| Product requirement | Implementation evidence | Test / verification evidence | Documentation evidence | Status and remaining proof |
| --- | --- | --- | --- | --- |
| Register and authenticate a founder | `changepreneurship-backend/src/routes/auth.py`; `changepreneurship-enhanced/src/contexts/AuthContext.jsx` | `changepreneurship-backend/tests/test_auth.py`; `tests/test_e2e.py` | `CRITICAL_PATH.md`, `USER_GUIDE.md` | Source and automated coverage exist. Live browser/session verification remains pending. |
| Start an assessment; save answers under the owner; resume progress | `changepreneurship-backend/src/routes/assessment.py`; `changepreneurship-enhanced/src/contexts/AssessmentContext.jsx` | `tests/test_assessment.py`; `tests/test_e2e.py` | `CRITICAL_PATH.md`, `ACCEPTANCE_TESTS.md` | Source and automated coverage exist. A non-production browser journey remains pending. |
| Keep tenant data private and reject cross-user access | Owner-scoped queries in `src/routes/assessment.py`, `src/routes/actions.py`, and `src/routes/privacy.py` | `tests/test_action_authorization.py`; `tests/test_privacy.py`; `tests/test_e2e.py` | `SECURITY.md`, `PRIVACY_IMPACT_ASSESSMENT.md`, `THREAT_MODEL.md` | Focused isolation coverage exists; a complete endpoint-by-endpoint authorization matrix remains partial. |
| Generate recommendations without falsely claiming AI success | `src/routes/ai_routes.py`; `src/services/llm_client.py`; `changepreneurship-enhanced/src/pages/AIInsightsPage.jsx` | `tests/test_unmetered_llm_guards.py`; `tests/test_insights_provider_failure.py`; `tests/test_ai_rate_limit.py` | `PROVIDER_CREDENTIAL_CHECKLIST.md`, `VALUE_AND_REALISM_REVIEW.md` | The local/fallback boundary is covered. A real credential, quota, consent, and provider request remain operational proof. |
| Show founder-owned dashboard analytics and next actions | `src/routes/dashboard.py`; `src/routes/metrics.py`; `changepreneurship-enhanced/src/components/dashboard/UnifiedDashboard.jsx` | `tests/test_e2e.py`; `tests/test_analytics_local_first.py` | `CRITICAL_PATH.md`, `ANALYTICS_PRIVACY.md` | Source and backend evidence exist. Live dashboard rendering remains pending. |
| Export and delete personal data safely | `src/routes/privacy.py`; `src/services/data_privacy_service.py`; `changepreneurship-enhanced/src/pages/ConsentSettingsPage.jsx` | `tests/test_privacy.py`; `tests/test_release_guards.py` | `PRIVACY_IMPACT_ASSESSMENT.md`, `USER_GUIDE.md`, `TROUBLESHOOTING.md` | Focused authentication, redaction, confirmation, rollback, billing-blocker, purge, and session-invalidation coverage exists. A production rights-request rehearsal remains pending. |
| Let an operator distinguish liveness from readiness | `src/main.py` (`/api/health`, `/api/readiness`, `flask doctor`) | `tests/test_health_endpoints.py`; `tests/test_doctor.py` | `OPERATOR_RUNBOOK.md`, `LIVE_LAUNCH_RUNBOOK.md` | Static and focused checks exist. Deployed dependency health remains unverified. |
| Deploy safely without test/demo behavior | `docker-compose.yml`; `changepreneurship-backend/Dockerfile`; `src/utils/production_config.py`; `.github/workflows/ci.yml` | `tests/test_production_config.py`; `tests/test_deployment_config.py`; local YAML parse and frontend CI checks recorded in the worklog | `FEATURE_FLAG_ROLLOUT.md`, `RELEASE_CANARY_ROLLBACK.md`, `CREDENTIAL_ROTATION_RUNBOOK.md` | Safety configuration is checked locally. Docker startup, remote CI execution, canary, and rollback remain unverified. |

## Explicit Completion Gaps

These are release gates, not missing labels in this matrix:

1. Run an authorized non-production Docker/Playwright smoke journey without reading an unapproved local `.env` file.
2. Verify a real, consented, pre-funded provider request using an approved non-production credential; record provider/account/quota results without exposing secrets.
3. Obtain remote GitHub Actions evidence and an authorized deployment, migration, readiness, canary, and rollback record.
4. Resolve the license/service approval gates recorded in `LICENSE_AND_SERVICE_REVIEW.md` before a production launch.

## Feature-Level Definition Of Done

| Feature class | Done when |
| --- | --- |
| Authenticated founder workflow | Registration/login, owner authorization, assessment persistence, and session-resume behavior have focused coverage; a live browser flow is recorded before release. |
| Founder-data feature | The owner boundary, authorization denial, export scope/redaction, deletion/rollback behavior, and migration implications are covered. |
| UI feature | The visible state matches the API contract; loading, error/retry, manual/external boundaries, keyboard/accessibility basics, and narrow-screen behavior are checked where changed. |
| AI/provider feature | Consent, pricing, credit reservation/settlement, rate limit, provider failure, and truthful non-AI fallback are covered. Real provider success needs approved account evidence. |
| External action or billing feature | Approval, idempotency, destination/connection authorization, manual fallback, audit trail, provider/Stripe boundary, and rollback or safe stop are covered. |
| Deployment/operations feature | Production configuration fails closed; tests/CI configuration pass; runbook, readiness, migration, backup, canary, and rollback evidence is complete for the target environment. |

No feature is complete merely because a route or screen exists. Any row with a live-provider, browser, Docker, CI, legal, or deployment condition stays Partial until that exact evidence exists.

## Phase-085 Verification

Expected: every row above names a current implementation path, a test or bounded verification method, and a user/operator-facing evidence document; unproven runtime facts stay explicit.

Actual: all listed source and test paths were checked in the current workspace. `git diff --check` passed for this document and its phase-report, completion-matrix, audit, critical-path, acceptance-test, final-verification, worklog, and checkpoint updates. No product code change was needed for this documentation-and-evidence phase.
