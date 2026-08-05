# Acceptance Tests

**Final-closeout PR:** [#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77)

**Last pushed revision:** `339cfb6c975dd0459d1144b607b204646dfe00da`; its
[CI run](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30716193732)
failed. The final candidate and later remediation results remain `pending`.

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
- Action-outcome requests validate all nested fields and evidence types before
  mutating the action. A successful validated outcome persists the action,
  evidence entry, and Venture Operating System (VOS) projection atomically; any
  evidence or projection failure rolls them all back.
- A failed assessment-state recomputation invalidates the previous snapshot so
  later reads cannot treat stale phase gates as fresh.
- Founder-supplied evidence or assumptions cannot self-assert external
  validation or evidence-derived confidence.
- Only fresh, owner-scoped `DIRECT` or `BEHAVIORAL` evidence can qualify an
  assumption or unlock a phase; stale, indirect, status-only, or unresolved
  evidence cannot.
- Evidence collection dates in the future or outside the supported datetime
  range are rejected before persistence or phase projection.
- Phase-generated assumptions are venture-scoped and projected under locking
  so retries and concurrent submissions cannot deduplicate across ventures or
  create competing canonical rows.
- Account deletion is not sent unless its recoverable operation ID and owner/
  session binding were successfully stored first.
- A delayed deletion response for owner A cannot clear owner B's state,
  invalidate owner B's session, or store owner A's receipt after a session
  replacement.
- Destructive migration downgrades acquire the required database locks and
  refuse before DDL when owner-audit or assumption-provenance evidence would be
  lost; timeout/refusal paths preserve that evidence and schema.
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
| Action outcomes validate before mutation and commit action/evidence/VOS atomically | `tests/test_action_authorization.py` invalid-evidence, malformed-follow-up, evidence-failure, projection-failure, and atomic-success cases | Verified in the reconciled Linux/Python suite (`1,771 passed, 66 skipped`); immutable frozen-revision proof remains pending |
| Failed assessment recomputation invalidates the old snapshot | `tests/test_assessment.py::test_submit_invalidates_old_snapshot_when_refresh_fails` | Verified in the reconciled Linux/Python suite; immutable frozen-revision proof remains pending |
| Founder input cannot self-validate evidence or confidence | `tests/test_evidence_pagination.py` self-validation rejection/table/endpoint cases; `tests/test_assumption_provenance_contract.py` reserved-type, confidence, status-only, and unresolved-ID cases | Verified in the reconciled Linux/Python suite; immutable frozen-revision proof remains pending |
| Only fresh owned `DIRECT`/`BEHAVIORAL` evidence qualifies or unlocks phase state | `tests/test_evidence_pagination.py` stale/first-fresh projection cases; `tests/test_assumption_provenance_contract.py` fresh behavioral and nonqualifying-signal cases; `playwright/tests/platform-source-of-truth.spec.js` | Verified in the reconciled backend suite and final exact E2E run (`49 + 4`); immutable frozen-revision proof remains pending |
| Future and overflowing evidence dates fail before persistence | `tests/test_evidence_pagination.py::test_evidence_create_rejects_future_or_overflowing_collected_at` | Verified in the reconciled Linux/Python suite; immutable frozen-revision proof remains pending |
| Assumption projection is venture-scoped and race-safe | `tests/test_phase_assumption_provenance.py`; `tests/test_postgres_phase_assumption_concurrency.py` | Verified by the reconciled backend suite and exact PostgreSQL selection (`62 passed`); immutable frozen-revision proof remains pending |
| Deletion refuses to start without durable recovery state | `changepreneurship-enhanced/src/lib/account-deletion-state.test.js`; `changepreneurship-enhanced/src/pages/privacy-deletion-recovery.test.js`; `playwright/tests/account-deletion-session-race.spec.js`; `playwright/tests/phase116-ui.spec.js` | Verified by frontend tests and final exact E2E (`49 + 4`); immutable frozen-revision proof remains pending |
| Delayed owner-A deletion completion cannot invalidate owner B | `changepreneurship-enhanced/src/lib/account-deletion-state.test.js`; `changepreneurship-enhanced/src/pages/privacy-deletion-recovery.test.js`; `playwright/tests/account-deletion-session-race.spec.js`; `playwright/tests/phase116-ui.spec.js` | Verified by frontend tests and final exact E2E (`49 + 4`); immutable frozen-revision proof remains pending |
| Downgrade locking preserves owner-audit/provenance evidence | `tests/test_postgres_owner_audit_append_only.py`; `tests/test_assumption_provenance_migration.py`; `tests/test_postgres_assumption_provenance_migration.py` | Verified by the reconciled exact PostgreSQL selection (`62 passed`); immutable frozen-revision proof remains pending |
| Runtime/secret artifact filenames are not tracked | `git ls-files` filename check (examples/templates excluded) | Passed |
| Browser workflow | Canonical `run-e2e.ps1` `all` and `compat` suites against an isolated non-production stack | Pending final exact-candidate result |

## Current Candidate Evidence Policy

Earlier numeric totals in the worklog and historical final report remain
point-in-time evidence. A candidate reconciled from the current PR tip and the
reviewed local changes now passes backend `1,771/66`, exact PostgreSQL `62`,
migration path `1`, frontend `184` plus lint/audits/deterministic build, and
exact E2E `49 + 4`. These are strong uncommitted-candidate results, not immutable
revision evidence. Clean-clone, pushed PR checks, and Oracle remain `pending`.

The last pushed baseline is `339cfb6` on PR #77. Its CI passed dependency,
migration-path, frontend test/lint/build, compose-config, secret, License/SBOM,
backend-import, and frontend-build steps, but failed the broader PostgreSQL
boundary selection (`39 passed, 1 failed`), tracked `dist`
consistency, and five E2E cases (`39 passed, 5 failed, 1 flaky`). Those outcomes are remediation evidence,
not final-candidate acceptance.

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
  explicit owner resolution; outcome payloads are validated before mutation,
  and action/evidence/VOS writes share one rollback boundary;
- failed assessment recomputation invalidates stale snapshots rather than
  leaving an old phase gate fresh;
- founder input cannot self-validate evidence/confidence; only fresh owned
  `DIRECT`/`BEHAVIORAL` evidence qualifies, and future/overflow dates fail
  before persistence;
- phase assumption projection is venture-scoped and row-lock protected;
- account deletion requires stored recovery state before dispatch and fences
  delayed owner-A completion from replacement owner B;
- destructive downgrades lock and refuse before losing owner-audit or
  assumption-provenance evidence;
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
