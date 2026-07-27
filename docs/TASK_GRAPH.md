# Task Graph

Date: 2026-07-23
PDF phase: 086 — Task graph and dependency map

This is the current product dependency map, not the historical cleanup-only sequence it replaces. It uses the inspected code and evidence in `REQUIREMENTS_TRACEABILITY.md`; it does not claim a live deployment or provider verification.

```mermaid
flowchart TD
  Config["Production configuration and test-helper guards"] --> Auth["Founder registration and login"]
  Auth --> Assessment["Owner-scoped assessment save and resume"]
  Assessment --> Progress["Persisted progress and founder state"]
  Progress --> Guidance["Deterministic or consented, metered AI guidance"]
  Guidance --> Dashboard["Owner-scoped dashboard analytics and next action"]
  Auth --> Privacy["Export and deletion rights"]
  Config --> Privacy
  Config --> Readiness["Liveness, readiness, and operator diagnostics"]
  Config --> Deployment["Docker Compose and CI quality gates"]
  Deployment --> Readiness
  Assessment --> Browser["Non-production browser and Playwright smoke"]
  Dashboard --> Browser
  Privacy --> Browser
  Guidance --> Provider["Authorized provider credential, quota, and consent check"]
  Deployment --> Canary["Authorized migration, canary, and rollback evidence"]
  Readiness --> Canary
  Browser --> Release["Evidence-backed release decision"]
  Provider --> Release
  Canary --> Release
```

## Dependency Contract

| Node | Existing evidence | Required before its downstream release decision |
| --- | --- | --- |
| Configuration | Production startup guards, exact-origin checks, ignored runtime artifacts, and test-helper restrictions | Protected deployment configuration; no local `.env` was read for this review. |
| Authentication and assessment | Auth/assessment routes and focused backend journey coverage | A live non-production browser journey proving session and refresh behavior. |
| Guidance | Local fallback is explicitly labelled; the sole live-provider route is consented, priced, credit-reserved, rate-limited, and refundable | Approved non-production provider credentials, quota/account approval, and a metered verification request. |
| Dashboard and privacy | Owner-scoped dashboard/analytics plus privacy export/delete source and focused tests | Browser workflow verification and, for privacy, an authorized rights-request rehearsal. |
| Readiness and deployment | Separate liveness/readiness endpoints, Docker/CI configuration, runbooks, and release guards | Docker daemon/Compose proof, remote CI evidence, deployed dependency checks, and authorized canary/rollback records. |
| Release decision | `FINAL_VERIFICATION_REPORT.md`, `RELEASE_CANARY_ROLLBACK.md`, and the completion matrix | All upstream runtime gates; absent evidence is a release blocker, not a completed action. |

## Phase-086 Verification

Expected: the graph must include the whole founder critical path, identify safety/operational dependencies, and show that external-provider and deployment work cannot be inferred from static tests.

Actual: the graph connects authentication through assessment, persistence, guidance, dashboard, privacy, readiness, browser smoke, provider verification, and canary evidence. All referenced documents and the source/test paths in `REQUIREMENTS_TRACEABILITY.md` were checked; no product code change is needed for this dependency-map correction.
