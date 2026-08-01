# Prototype To Production Migration

PDF phase: 103 — Migration from prototype to production

Repository promotion requires a fresh reviewed commit; PostgreSQL migration,
concurrency, retention, and backup/restore evidence; canonical Compose/browser
verification; reproducible build artifacts; green required CI; and documented
rollback controls. The obsolete `main_v2.py` entry point is already removed.

Real provider, deployed external-environment, independent non-technical-user,
and real Stripe-event results are explicit scope exceptions for this goal. A
production launch still requires the responsible service/deployment owners to
approve accounts, credentials, terms, data handling, canary, and rollback.

Do not promote enabled test helpers, mock providers, demo accounts, local
SQLite state, stale generated `dist/`, or local runtime artifacts. This is an
operational plan, not proof of promotion.
