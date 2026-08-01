# Acceptance Tests

## Automated

- Backend unit/API suite: `cd changepreneurship-backend && python -m pytest tests -q`
- Frontend build: `cd changepreneurship-enhanced && pnpm install --frozen-lockfile && pnpm run build`
- Frontend lint: `cd changepreneurship-enhanced && pnpm run lint`
- Playwright smoke suite, after starting a non-production seeded stack: `cd playwright && npm test -- --grep @smoke`

## Required Acceptance Criteria

- Production startup fails if `ENABLE_TEST_HELPERS=true`.
- Test helper routes are unavailable unless explicitly enabled outside production.
- MVP mock-execution and stub-connection routes are hidden unless explicit non-production test helpers are enabled.
- API responses set restrictive frame, MIME, CSP, and browser-permission headers.
- Runtime logs, local databases, uploaded user files, and secrets are not committed.
- Authenticated users can create and resume their own assessments.
- Cross-user assessment reads are rejected.
- Privacy export and delete endpoints require an authenticated session.
- Resume uploads reject oversized, malformed, binary-text, and unsupported PDF inputs before analysis.
- Production resume uploads reject files unless the configured malware scanner returns clean; non-production/test can explicitly label scanning as disabled.
- LLM provider failures do not create fake production success.

## Evidence Matrix (2026-07-23)

| Requirement | Evidence | Result |
| --- | --- | --- |
| Production rejects test helpers | Direct production import with `ENABLE_TEST_HELPERS=true` | Rejected before app startup |
| Mock routes stay test-only | `tests/test_mvp_mock_guards.py` | Passed |
| Mock LLMs cannot run in production | Direct production import with `LLM_PROVIDER=mock`; `tests/test_production_config.py` | Rejected; passed |
| Browser security headers reject origin-prefix bypasses | `tests/test_security_headers.py` | Passed |
| Owner-only action changes | `tests/test_action_authorization.py` | Passed |
| Privacy export/delete require session and fail safely | `tests/test_privacy.py` | Passed |
| Resume intake rejects unsafe inputs | `tests/test_resume_upload.py` | Passed |
| Unmetered/fake provider calls do not claim live success | `tests/test_unmetered_llm_guards.py` | Passed |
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
- action execution is queue-only, lease/fence/retry/receipt protected, review
  scoped, callback signed, and operator-stoppable;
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
