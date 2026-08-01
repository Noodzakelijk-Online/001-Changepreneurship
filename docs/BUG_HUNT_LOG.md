# Bug Hunt Log

| Status | Finding | Resolution / evidence |
| --- | --- | --- |
| Fixed | Production CSRF origin comparison accepted prefix lookalikes. | Exact `Origin`/parsed `Referer` comparison and security-header regression coverage. |
| Fixed | Production cookie issuance and a missing-`Origin`/`Referer` cookie-auth request lacked direct regression proof. | Register/login tests assert `HttpOnly`, production `Secure`, `SameSite=Strict`, and `Path=/`; a production cookie-authenticated mutation without either source header is rejected with `403`. |
| Fixed | Phase 2–4 could infer completion from response counts or partially populated structured answers. | The backend now owns the exact required IDs and nested-field contracts, preserves incomplete saves, and refuses completion/artifact synthesis with stable missing/invalid IDs. The latest focused assessment/bridge selection passed 19 backend cases and the frontend mirror passed 5. |
| Fixed | Regulatory vocabulary could classify differently in onboarding, the first snapshot, and the founder operating matrix. | Shared normalized fixtures now exercise all consumers; explicit `yes`/`unsure` and matched regulated-domain vocabulary take the cautious route. |
| Fixed | Sandbox retry hash included random/time fields. | Stable action-content idempotency key and duplicate-delivery regression. |
| Fixed | Generic manual confirmation had an underspecified boundary, and legacy ambiguous delivery needed a separate recovery path that could not be bypassed or duplicate downstream projection. | Manual confirmation now requires owner scope, a bounded JSON object, literal boolean `true`, and idempotent projection across failures/retries. Legacy ambiguous delivery requires explicit owner-scoped resolution; generic-confirmation bypass, legacy-state, and duplicate-resolution regressions pass. |
| Fixed | Generic LLM calls could imply live usage without a billing boundary. | Generic live calls fail closed; consented/metered insights route owns live provider usage. |
| Fixed | Privacy deletion/export model coverage could drift. | Mapped owner/foreign-key traversal, redaction, transactional deletion, and privacy tests. |
| Fixed | External-connection crypto import failure could fall back to plaintext in production. | Production now raises; `test_external_connection_security.py` covers it. |
| Fixed | Production dependency set had 41 known advisories and an unavailable Psycopg artifact. | Direct requirement pins updated; production audit resolves with no known advisories. |
| Mitigated | Direct Alembic upgrade from an empty database does not create every canonical table. | The supported production bootstrap path in `changepreneurship-backend/migrate_upgrade.py` imports the complete model package, creates a fresh schema, and stamps the single current head. Final PostgreSQL rehearsal evidence is tracked separately. |
| Scope exception | Real deployed/provider/Stripe/user checks are not produced by local source review. | The four user-excluded external proofs remain explicitly unclaimed; local fail-closed simulations and configuration still require the final candidate gates. |
| Fixed | The unused `src/main_v2.py` alternative entry point retained older security behavior. | The file is removed. The Flask/WSGI/Docker/test entry point is `src.main`, and repository searches find no remaining source caller or tracked alternative module. |

This log distinguishes observed defects from unverified deployment risks. New
findings require a reproduction/evidence link and a verification result before
being marked fixed.
