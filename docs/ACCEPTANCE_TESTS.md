# Acceptance Tests

## Automated

- Backend unit/API suite: `cd changepreneurship-backend && python -m pytest tests -q`
- Frontend install: `cd changepreneurship-enhanced && pnpm install --frozen-lockfile`
- Frontend unit suite: `cd changepreneurship-enhanced && pnpm run test`
- Frontend lint: `cd changepreneurship-enhanced && pnpm run lint`
- Frontend build: `cd changepreneurship-enhanced && pnpm run build`
- Tracked frontend bundle consistency, after the build: `cd changepreneurship-enhanced && git status --porcelain --untracked-files=all -- dist`; the command must print nothing.
- Isolated browser suites, from the repository root: `pwsh ./run-e2e.ps1 -Suite all` and `pwsh ./run-e2e.ps1 -Suite compat`.

## Required Acceptance Criteria

- Production startup fails if `ENABLE_TEST_HELPERS=true`.
- Test helper routes are unavailable unless explicitly enabled outside production.
- MVP mock-execution and stub-connection routes are hidden unless explicit non-production test helpers are enabled.
- API responses set restrictive frame, MIME, CSP, and browser-permission headers.
- Runtime logs, local databases, uploaded user files, and secrets are not committed.
- Authenticated users can create and resume their own assessments.
- Cross-user assessment reads are rejected.
- Phase 2–4 completion is backend-authoritative: every active required answer,
  including declared nested/structured fields, must be substantive before a
  phase can complete; incomplete responses remain saved without unlocking the
  next phase or synthesizing completion artifacts.
- Regulatory classification uses the same normalized token/text cases in the
  browser, first snapshot, and founder operating matrix; explicit `yes` and
  `unsure` answers take the cautious route.
- Privacy export and delete endpoints require an authenticated session.
- Resume uploads reject oversized, malformed, binary-text, and unsupported PDF inputs before analysis.
- Production resume uploads reject files unless the configured malware scanner returns clean; non-production/test can explicitly label scanning as disabled.
- LLM provider failures do not create fake production success.
- Prepaid credit replenishment persists a durable intent before opening Stripe-hosted, one-time Checkout.
- Stripe webhook handling verifies the signed entry boundary and credits a validated payment at most once across retries and out-of-order events.
- Credit reservations settle to bounded actual usage, return unused credits, and cannot be refunded twice.
- The checkout lifecycle migration is reversible, and PostgreSQL owner-deletion races fail closed before provider contact or disclosure.
- Manual-delivery confirmation is owner-scoped, accepts only a bounded JSON
  object with literal `true`, and is replay-safe across projection failures
  and duplicate retries. Legacy ambiguous delivery requires a separate,
  explicit owner resolution and cannot bypass that check through the generic
  confirmation path.
- Production register/login cookies are `HttpOnly`, `Secure`,
  `SameSite=Strict`, and scoped to `/`; cookie-authenticated state changes are
  rejected when both `Origin` and `Referer` are absent.

## Evidence Matrix

| Requirement | Evidence | Result |
| --- | --- | --- |
| Production rejects test helpers | Direct production import with `ENABLE_TEST_HELPERS=true` | Rejected before app startup |
| Mock routes stay test-only | `tests/test_mvp_mock_guards.py` | Passed |
| Mock LLMs cannot run in production | Direct production import with `LLM_PROVIDER=mock`; `tests/test_production_config.py` | Rejected; passed |
| Browser security headers reject origin-prefix bypasses | `tests/test_security_headers.py` | Passed |
| Production session-cookie and missing-origin CSRF contract | `tests/test_auth.py::test_production_auth_session_cookie_is_strict`; `tests/test_security_headers.py::test_production_csrf_check_rejects_cookie_auth_without_origin_or_referer` | 3 focused register/login/denial cases passed; live proxy/browser proof is not claimed |
| Owner-only action changes | `tests/test_action_authorization.py` | Passed |
| Phase 2–4 required-answer completion is backend-authoritative | `tests/test_assessment.py::test_progress_completion_rejects_incomplete_contract_and_keeps_partial_save`; `tests/test_assessment.py::test_submit_rejects_incomplete_structured_response`; `tests/test_assessment.py::test_submit_accepts_complete_current_questionnaire_contract`; `changepreneurship-enhanced/src/components/assessment/assessment-response-completion.test.js` | Latest focused assessment/bridge selection: 19 backend cases passed; frontend completion contract: 5 passed; final exact-candidate rerun pending |
| Regulatory classification is fail-closed and consistent across consumers | `tests/test_first_snapshot_contract.py`; backend/frontend `onboarding-regulatory-cases.json` fixtures; `scripts/check_onboarding_taxonomy_parity.py`; `changepreneurship-enhanced/src/pages/onboarding-classification.test.js` | The frontend exercises its Docker-context-local cases and CI rejects drift from the backend contract; final exact-candidate rerun pending |
| Privacy export/delete require session and fail safely | `tests/test_privacy.py` | Passed |
| Resume intake rejects unsafe inputs | `tests/test_resume_upload.py` | Passed |
| Unmetered/fake provider calls do not claim live success | `tests/test_unmetered_llm_guards.py` | Passed |
| Hosted one-time Checkout persists before provider contact | `tests/test_stripe_checkout.py::test_checkout_persists_before_hosted_one_time_session` | Focused coverage exists; final exact-candidate rerun pending |
| Signed webhook reconciliation is idempotent and credits once | `tests/test_operator_safety_stop.py::test_stripe_stop_blocks_new_checkout_but_not_signed_webhook_reconciliation`; `tests/test_stripe_checkout.py::test_verified_payment_credits_once_even_when_a_webhook_retries`; delayed, reordered, and retry cases in the checkout file | Deterministic signed-webhook simulations exist; real Stripe event excluded; final exact-candidate rerun pending |
| Credit settlement and refund preserve the ledger | `tests/test_credit_service.py::test_settle_quote_returns_unused_credits_and_records_actual_tokens`; `tests/test_credit_service.py::test_refund_is_not_double_spendable` | Focused coverage exists; final exact-candidate rerun pending |
| Billing migration and PostgreSQL owner/deletion boundary | `tests/test_credit_checkout_migration.py`; `tests/test_postgres_billing_action_boundaries.py::test_postgres_deletion_wins_before_checkout_reservation_or_email_disclosure` | Focused migration/PostgreSQL evidence exists; final exact-candidate rerun pending |
| Manual confirmation and legacy ambiguous-delivery resolution are bounded and replay-safe | `tests/test_delivery_recovery.py` literal-true, malformed/oversized-body, projection-failure, duplicate-retry, generic-bypass, legacy-ambiguous, and owner/idempotency cases | Focused recovery regressions passed; no real delivery result is claimed; final exact-candidate rerun pending |
| Runtime/secret artifact filenames are not tracked | `git ls-files` filename check (examples/templates excluded) | Passed |
| Browser workflow | Canonical `run-e2e.ps1` `all` and `compat` suites against an isolated non-production stack | Pending final exact-candidate result |

## Current Candidate Evidence Policy

Earlier numeric totals in the worklog and historical final report are
point-in-time evidence only. The current candidate totals are intentionally
`pending` until the worktree is frozen and the complete backend, frontend,
lint, build, dependency, compliance, Compose, Playwright, PostgreSQL, and
clean-clone gates are rerun against the same revision.

Focused current regressions exist for the following contracts:

- every non-allowlisted registered API method rejects both missing and invalid
  credentials, and public errors/logs do not expose raw exception details;
- dashboard HTTP/network/partial failures stay explicit, retryable, race-safe,
  and non-exportable until every source succeeds;
- Phase 2–4 completion rejects missing or malformed required/structured
  answers while preserving partial saves (19 backend assessment/bridge cases
  and 5 frontend completion cases passed in the latest focused handoff);
- mirrored regulatory-classification fixtures plus the repository parity gate
  keep browser, first-snapshot, and operating-matrix vocabulary aligned and
  cautious for `yes`/`unsure` without cross-tree frontend reads;
- action execution is queue-only, lease/fence/retry/receipt protected, review
  scoped, callback signed, and operator-stoppable; manual confirmation is
  literal-true, bounded, and replay-safe, while ambiguous delivery requires
  explicit owner resolution;
- register/login cookie attributes and missing-`Origin`/`Referer` rejection are
  directly asserted for the production cookie-auth flow;
- PostgreSQL migration/bootstrap and founder-profile concurrency paths;
- privacy deletion/export, dry-run retention/legal holds, and metadata-only
  support bundles;
- EN/NL preference, catalogue keys, date formatting, and dynamic document
  language.

These focused files prove the intended contracts, not the final aggregate
result.

- Dashboard test-data routes are hidden unless non-production test helpers are explicitly enabled.
- Privacy export includes every mapped user-owned record and foreign-key descendant while redacting authentication and provider-secret fields. Deletion discovers the same record set and fails closed when a local purge fails or a legacy active recurring subscription must be cancelled first.
- Legacy user-resource access is isolated: authenticated callers cannot retrieve another user's profile, and the duplicate `/api/users` account-creation endpoint is retired.
- Legacy recommendation endpoints are deterministic and visibly labelled as local processing; consented, priced provider insights use `/api/ai/insights-report`.
- Resume analysis accepts at most 5 MB, bounds file reads, verifies PDF signatures and page counts, and rejects binary text or parser failures without sending data to an analyzer.
- API responses have a restrictive content-security policy and disable camera, geolocation, and microphone permissions.
- Production builds hide the MVP mock-execution control, and its backend routes return 404 outside an explicit non-production test environment.

See `.planning/phases/116-reliability-closeout/116-VERIFICATION.md` for current
candidate gate state. See `docs/REQUIREMENTS_TRACEABILITY.md` for the
requirement-to-code, focused-test, and remaining-proof mapping.
