# API Usage Audit

## Core API Surfaces

- `/api/auth/*`: registration, login, logout, session/profile verification.
- `/api/assessment/*`: phase list, start/resume, response save, progress update, response read.
- `/api/analytics/*`: dashboard analytics.
- `/api/v1/privacy/*`: user export, delete account, connected accounts.
- `/api/v1/*`: phase-specific, venture-state, evidence, deliverables, actions, billing, and LLM status routes.
- `/api/health`: lightweight health endpoint.
- `/api/readiness`: database-backed readiness endpoint used by deployment health checks.

## Safety Controls

- Production requires `SECRET_KEY` and `ALLOWED_ORIGINS`.
- Production rejects unexpected state-changing request origins.
- Production now rejects `ENABLE_TEST_HELPERS=true`.
- Assessment routes verify authenticated ownership for user-owned records.
- Provider-backed insights require AI-processing consent, pricing, credits, and
  rate limits; Stripe credit grants require a signed webhook.

## Remaining Work

- Add OpenAPI or machine-readable route contract generation.
- Normalize error envelopes across legacy and v1 routes.
- Add a machine-readable endpoint coverage report to the existing CI workflow.
