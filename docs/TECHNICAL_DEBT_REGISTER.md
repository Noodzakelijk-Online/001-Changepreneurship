# Technical Debt Register

| Priority | Debt | Evidence | Exit condition |
| --- | --- | --- | --- |
| P0 | Deployed-stack proof is missing | Docker/Playwright/provider checks are intentionally unrun because they would read local environment files or require credentials. | Authorized non-production deployment, browser smoke, provider, Stripe, and PostgreSQL evidence. |
| P0 | License/service approval unresolved | One frontend dependency reports `Unknown`; Psycopg LGPL and processor terms need approval. | SBOM/notices plus legal/service-owner sign-off. |
| P1 | Cookie CSRF hardening is incomplete | Origin/Referer matching exists, but the threat model identifies missing-origin browser coverage and no dedicated CSRF-token/same-site proof. | Chosen cookie strategy and browser regression coverage. |
| P1 | Retention/backup policy is undefined | Privacy export/deletion is implemented, but backup and support-log retention have no approved schedule. | Retention policy, backup deletion process, and restore/deletion drill. |
| P1 | Fresh PostgreSQL bootstrap rehearsal is missing | The production bootstrap uses `migrate_upgrade.py` to import all models, create a fresh schema, and stamp the single Alembic head; this path has not been exercised against a real PostgreSQL container in this environment. | Authorized fresh PostgreSQL bootstrap rehearsal and evidence. |
| P1 | Route-level authorization coverage is incomplete | Critical owner-scoped flows have tests; legacy surface remains broad. | Generated route matrix and CI coverage for authenticated mutations/reads. |
| P2 | Frontend warnings and interaction coverage remain | Lint has no errors but Fast Refresh warnings; static tests are thin compared with live browser coverage. | Warning triage and authorized cross-browser/accessibility run. |
| P2 | Worker/runtime performance proof is missing | Queue helper behavior is tested, but no independently deployed worker or PostgreSQL volume/concurrency benchmark exists. | Worker deployment decision, load test, and production-volume query plan. |

Reassess this register before each release. Do not close an item from a source
review alone when its exit condition requires a deployed or legal evidence.
