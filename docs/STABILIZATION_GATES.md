# Progressive Stabilization Gates

Date: 2026-07-23
PDF phase: 089 — Progressive stabilization gates
Status: Implemented — the ordered fail-closed gate system exists. The four
approved external proofs remain unperformed and unclaimed. Phase 115 is
Implemented by the disposable production-mode operator rehearsal; Phase 068
alone is Partial pending administrator-enforced `main` protection.

Run these gates in order. A failed or unavailable gate stops promotion; it is not replaced by a later gate.

| Gate | Pass condition | Current evidence | Stop condition |
| --- | --- | --- | --- |
| 1. Production boundary | Production rejects test helpers, mock providers, unsafe sandbox behavior, disabled rate limits, placeholders, and unsafe origins. | `tests/test_production_config.py`, `tests/test_mvp_mock_guards.py`, `tests/test_unmetered_llm_guards.py`; acceptance matrix | Any test/demo or fake-provider path is reachable in production. |
| 2. Data and privacy | Founder data is owner-scoped, exportable, deletable, and secret-redacted; destructive work fails closed. | `tests/test_privacy.py`, `tests/test_action_authorization.py`, `PRIVACY_IMPACT_ASSESSMENT.md` | Cross-user access, secret leakage, or an incomplete deletion result. |
| 3. Automated quality | Backend focused/full suites, frontend tests/lint/build, dependency checks, and CI configuration pass. | `ACCEPTANCE_TESTS.md`, `.github/workflows/ci.yml`, `SUPPLY_CHAIN_REVIEW.md` | Any regression, advisory, or invalid workflow/configuration. |
| 4. Non-production runtime | Docker services become ready; Playwright completes the authenticated founder critical path. | The isolated CI wrapper passes Chromium `84/84` and compatibility `4/4`. A production-mode rehearsal made PostgreSQL, Redis, ClamAV, backend, both workers, and frontend healthy; migration, liveness, doctor, truthful safety-stopped readiness, three synchronized stop views, and cleanup passed; see `FINAL_OPERATOR_READINESS_TEST.md`. | Unavailable daemon, failed readiness, divergent worker safety state, leaked resources, or an incomplete browser flow. |
| 5. Provider boundary | An approved non-production account completes a consented, priced, credit-reserved request without a fake success. | Checklist only: `PROVIDER_CREDENTIAL_CHECKLIST.md` | Missing approval/quota/consent, ambiguous result, or billing mismatch. |
| 6. Release and canary | Immutable revision, backup/migration, readiness, canary, rollback, and incident evidence complete. | Procedure only: `RELEASE_CANARY_ROLLBACK.md` | Any security, privacy, billing, provider, readiness, or action-execution anomaly. |

## Phase-089 Verification

Expected: every production-affecting capability has a preceding safety/quality gate, and test/demo/provider fallbacks cannot be mistaken for production success.

Actual: gates 1–4 have current repository and non-production runtime evidence
and are cross-linked to their authoritative docs. Gates 5–6 have complete fail-
closed contracts and procedures. Exactly four approved proofs remain
unperformed and unclaimed: a real provider-account/call result, a real Stripe
event, a real deployed external environment, and an independent non-technical-
user result. Phase 081 is Not applicable solely under the independent-human
exclusion. Phase 068 alone remains Partial until a repository administrator
applies the declared `main` protection and the live verifier exits `0`.
Merge/tag/release/deployment/rollout authority remains separate workflow
authority, not additional exclusions or Blocked rows.
