# Security

## Implemented Controls

- Password/session handling is centralized in backend auth utilities and auth routes.
- Production refuses to start without `SECRET_KEY`.
- Production refuses to start without explicit CORS origins.
- Production rejects enabled test helpers.
- Security headers are set for frame, MIME sniffing, XSS mode, referrer policy, and HSTS in production.
- Privacy export/delete endpoints require authentication and deletion confirmation text.
- Runtime logs and local database artifacts are ignored.

## Operational Requirements

- Never set `ENABLE_TEST_HELPERS=true` with `FLASK_ENV=production`.
- Never commit `.env`, provider keys, local databases, uploads, Playwright reports, or runtime logs.
- Use real `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `SECRET_KEY`, and provider API keys only through deployment secrets.
- Run provider checks in a non-production environment before enabling real LLM calls for users.

## Known Gaps

- No CI workflow was present in the inspected checkout.
- Full dependency vulnerability and license review is still required.
- Full threat model and penetration test are not completed in this pass.
