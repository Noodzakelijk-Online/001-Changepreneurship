# Roadmap And Blocked Items

**PDF phase:** 099 — Roadmap and blocked items

**Status:** Implemented; Phase-116 closeout is in progress

| Order | Work | Current state |
| --- | --- | --- |
| 1 | Freeze one reviewed candidate | Pending: concurrent Phase-116 implementation/review changes must settle without losing user work. |
| 2 | Run exact-candidate automated and database gates | In progress: PostgreSQL migration/concurrency, schema-drift, backup/restore, retention, pagination, and local production-shaped query-plan evidence pass; production/full-development frontend, Playwright, and backend dependency audits are clean. Full backend/frontend/lint/build/security/compliance reruns remain. |
| 3 | Run local browser and visual gates | Pending: canonical Playwright `all`/`compat` and required 390×844, 768×1024, 1366×768, and 1920×1080 review. |
| 4 | Reconcile all completion evidence | Pending: matrix, trace, verification, no-excuses search, test totals, clean-clone proof, and code graph must name the frozen revision. |
| 5 | Push the final-closeout PR (number pending) and obtain green required checks | Pending until the reviewed candidate is committed and pushed. |
| 6 | Run the mandatory Oracle audit and remediate | Pending until after the PR push; the supplied conversation must receive the PR link and final goal question. |

The obsolete `src/main_v2.py` entry point, the unknown frontend license, the
missing retention/support implementations, and the queue-helper-only worker
description are resolved and are no longer blockers.

The real LLM/provider connection, real deployed external-environment proof,
independent non-technical-user result, and real Stripe event are user-excluded
scope exceptions. They remain unclaimed, not blocked roadmap items.
