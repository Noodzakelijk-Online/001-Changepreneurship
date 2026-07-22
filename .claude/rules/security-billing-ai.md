# Security, Billing, And AI Rules

Treat these as high-risk changes:

- auth, sessions, account settings, privacy export/delete, consent
- credits, billing, Stripe checkout, webhooks, usage metering
- LLM provider calls, provider status, token pricing, AI recommendations
- production config, CORS, test helpers, secrets, deployment

For high-risk work:

- Explore first and plan before editing.
- Verify current SDK/API behavior with Context7 or official docs.
- Add or update regression tests.
- Never fabricate provider success, token counts, usage receipts, or costs.
- Never enable test helpers in production.
- Never commit secrets, `.env`, local databases, runtime logs, uploads, or user
  data.
