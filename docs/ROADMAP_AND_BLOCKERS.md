# Roadmap And Blocked Items

PDF phase: 099 — Roadmap and blocked items

| Order | Work | Status / unblocker |
| --- | --- | --- |
| 1 | Retire or harden unused `src/main_v2.py` | Open: it contains token-fragment logging and older security behavior. |
| 2 | Authorize a non-production environment file and Docker daemon | Blocked: required for Compose/readiness/Playwright evidence. |
| 3 | Run the authenticated browser critical path and manual recovery checks | Blocked by item 2. |
| 4 | Verify an approved, consented, metered provider request and provider-account limits | Blocked by real account credentials/approval. |
| 5 | Verify Stripe/webhook and PostgreSQL migration/backup/restore behavior in an approved environment | Blocked by account/infrastructure access. |
| 6 | Collect remote CI, deployed readiness, canary, rollback, and incident evidence | Blocked by deployment authority. |
| 7 | Resolve legal/license, retention, authorization-matrix, performance, and worker exit conditions | Open: see `TECHNICAL_DEBT_REGISTER.md`. |

No item is complete from a source review alone when its unblocker requires real-world evidence.
