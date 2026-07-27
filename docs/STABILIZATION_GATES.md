# Progressive Stabilization Gates

Date: 2026-07-23
PDF phase: 089 — Progressive stabilization gates
Status: Partial — local/static gates have evidence; runtime and deployment gates are intentionally not represented as passed.

Run these gates in order. A failed or unavailable gate stops promotion; it is not replaced by a later gate.

| Gate | Pass condition | Current evidence | Stop condition |
| --- | --- | --- | --- |
| 1. Production boundary | Production rejects test helpers, mock providers, unsafe sandbox behavior, disabled rate limits, placeholders, and unsafe origins. | `tests/test_production_config.py`, `tests/test_mvp_mock_guards.py`, `tests/test_unmetered_llm_guards.py`; acceptance matrix | Any test/demo or fake-provider path is reachable in production. |
| 2. Data and privacy | Founder data is owner-scoped, exportable, deletable, and secret-redacted; destructive work fails closed. | `tests/test_privacy.py`, `tests/test_action_authorization.py`, `PRIVACY_IMPACT_ASSESSMENT.md` | Cross-user access, secret leakage, or an incomplete deletion result. |
| 3. Automated quality | Backend focused/full suites, frontend tests/lint/build, dependency checks, and CI configuration pass. | `ACCEPTANCE_TESTS.md`, `.github/workflows/ci.yml`, `SUPPLY_CHAIN_REVIEW.md` | Any regression, advisory, or invalid workflow/configuration. |
| 4. Non-production runtime | Docker services become ready; Playwright completes the authenticated founder critical path. | Not yet run: Docker/Compose may load an unapproved local `.env`. | Unavailable daemon, failed readiness, or an incomplete browser flow. |
| 5. Provider boundary | An approved non-production account completes a consented, priced, credit-reserved request without a fake success. | Checklist only: `PROVIDER_CREDENTIAL_CHECKLIST.md` | Missing approval/quota/consent, ambiguous result, or billing mismatch. |
| 6. Release and canary | Immutable revision, backup/migration, readiness, canary, rollback, and incident evidence complete. | Procedure only: `RELEASE_CANARY_ROLLBACK.md` | Any security, privacy, billing, provider, readiness, or action-execution anomaly. |

## Phase-089 Verification

Expected: every production-affecting capability has a preceding safety/quality gate, and test/demo/provider fallbacks cannot be mistaken for production success.

Actual: the first three gates have current local/static evidence and are cross-linked to their authoritative docs. Gates 4–6 remain open, preserving the existing no-fake-production boundary.
