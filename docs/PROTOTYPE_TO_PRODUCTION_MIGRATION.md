# Prototype To Production Migration

PDF phase: 103 — Migration from prototype to production

Promotion requires: resolve legacy `main_v2.py`; approved secrets/provider/Stripe accounts; a fresh committed candidate; PostgreSQL migration/backup rehearsal; Docker readiness and browser smoke; provider/Stripe verification; remote CI; and canary/rollback evidence.

Do not promote test helpers, mock providers, demo accounts, local SQLite state, generated `dist/`, or local runtime artifacts. This is an operational plan, not proof of promotion.
