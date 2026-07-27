# Bug Hunt Log

| Status | Finding | Resolution / evidence |
| --- | --- | --- |
| Fixed | Production CSRF origin comparison accepted prefix lookalikes. | Exact `Origin`/parsed `Referer` comparison and security-header regression coverage. |
| Fixed | Sandbox retry hash included random/time fields. | Stable action-content idempotency key and duplicate-delivery regression. |
| Fixed | Generic LLM calls could imply live usage without a billing boundary. | Generic live calls fail closed; consented/metered insights route owns live provider usage. |
| Fixed | Privacy deletion/export model coverage could drift. | Mapped owner/foreign-key traversal, redaction, transactional deletion, and privacy tests. |
| Fixed | External-connection crypto import failure could fall back to plaintext in production. | Production now raises; `test_external_connection_security.py` covers it. |
| Fixed | Production dependency set had 41 known advisories and an unavailable Psycopg artifact. | Direct requirement pins updated; production audit resolves with no known advisories. |
| Mitigated | Direct Alembic upgrade from an empty database does not create every canonical table. | The supported production bootstrap path in `changepreneurship-backend/migrate_upgrade.py` imports the complete model package, runs `db.create_all()` for a fresh database, and stamps the single current head. A fresh PostgreSQL rehearsal remains an environment-verification task, not an unhandled bootstrap path. |
| Open | Deployed Docker/browser/provider/Stripe checks are unrun. | Requires authorized environment and credentials; tracked in technical-debt register. |
| Open | Unused `src/main_v2.py` logs a bearer-token fragment and retains older security behavior. | Live WSGI/Docker/test paths import `src.main`; retire or bring `main_v2.py` to the same security standard before any future use. |

This log distinguishes observed defects from unverified deployment risks. New
findings require a reproduction/evidence link and a verification result before
being marked fixed.
