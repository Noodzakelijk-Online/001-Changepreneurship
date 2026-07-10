# Acceptance Tests

## Automated

- Backend unit/API suite: `cd changepreneurship-backend && python -m pytest tests -q`
- Frontend build: `cd changepreneurship-enhanced && pnpm install --frozen-lockfile && pnpm run build`
- Frontend lint: `cd changepreneurship-enhanced && pnpm run lint`
- Playwright smoke suite, after starting a non-production seeded stack: `cd playwright && npm test -- --grep @smoke`

## Required Acceptance Criteria

- Production startup fails if `ENABLE_TEST_HELPERS=true`.
- Test helper routes are unavailable unless explicitly enabled outside production.
- Runtime logs, local databases, uploaded user files, and secrets are not committed.
- Authenticated users can create and resume their own assessments.
- Cross-user assessment reads are rejected.
- Privacy export and delete endpoints require an authenticated session.
- LLM provider failures do not create fake production success.

## Latest Local Evidence

- Backend suite: 104 passed, 1 skipped.
- Frontend build: passed with large-chunk warning.
- Frontend lint: passed with warnings.
- Docker and Playwright stack verification are blocked until Docker is available.

See `docs/FINAL_VERIFICATION_REPORT.md` for command details.
