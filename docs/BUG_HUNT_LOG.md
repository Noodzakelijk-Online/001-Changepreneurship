# Bug Hunt Log

**Current pushed baseline:** `339cfb6` on
[#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77).
[CI run 30716193732](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30716193732)
failed; later remediation is unfrozen and the final candidate remains
`pending`.

| Status | Finding | Resolution / evidence |
| --- | --- | --- |
| Fixed | Production CSRF origin comparison accepted prefix lookalikes. | Exact `Origin`/parsed `Referer` comparison and security-header regression coverage. |
| Fixed | Production cookie issuance and a missing-`Origin`/`Referer` cookie-auth request lacked direct regression proof. | Register/login tests assert `HttpOnly`, production `Secure`, `SameSite=Strict`, and `Path=/`; a production cookie-authenticated mutation without either source header is rejected with `403`. |
| Fixed | Phase 2–4 could infer completion from response counts or partially populated structured answers. | The backend now owns the exact required IDs and nested-field contracts, preserves incomplete saves, and refuses completion/artifact synthesis with stable missing/invalid IDs. Prior focused evidence includes 19 backend assessment/bridge cases and 5 frontend mirror cases; the final candidate rerun is pending. |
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
| Fixed; immutable proof pending | An invalid nested action outcome could mutate the action before the request was fully validated. | Evidence type and nested follow-up fields are validated before mutation. The reconciled Linux/Python suite passes (`1,771/66`); frozen-revision proof remains pending. |
| Fixed; immutable proof pending | Evidence or Venture Operating System (VOS) projection failure could leave the action outcome partially committed. | Action, evidence ledger, and VOS/provenance projection share one transaction; evidence-failure, projection-failure, and atomic-success cases pass in the reconciled backend suite. |
| Fixed; immutable proof pending | A failed assessment recomputation could leave an older venture-state snapshot looking fresh. | The prior snapshot is invalidated when refresh fails; the regression passes in the reconciled backend suite. |
| Fixed; immutable proof pending | Founder input could self-assert evidence validation/confidence or unlock state with nonqualifying evidence. | Caller-supplied validation/confidence is rejected and only fresh owned `DIRECT`/`BEHAVIORAL` evidence qualifies; backend and final E2E verification pass. |
| Fixed; immutable proof pending | Future or overflowing evidence dates could distort freshness and phase projection. | Dates are rejected before persistence; freshness/projection regressions pass in the reconciled backend suite. |
| Fixed; immutable proof pending | Concurrent phase submissions could deduplicate or overwrite generated assumptions across ventures. | Assumption identities are venture-scoped and owner/assumption rows are locked; exact PostgreSQL selection passes (`62`). |
| Fixed; immutable proof pending | Account deletion could start even when the browser failed to persist recovery state. | Dispatch is refused without recovery state; frontend tests and final exact E2E pass (`49 + 4`). |
| Fixed; immutable proof pending | A delayed owner-A deletion response could invalidate replacement owner B or clear owner B's state. | Completion is owner/session-generation bound and stale responses are inert; frontend and final exact E2E race tests pass. |
| Fixed; immutable proof pending | A destructive downgrade could race with writes and erase owner-audit or assumption-provenance evidence before refusing. | Locking and pre-DDL refusal paths pass in the exact PostgreSQL selection (`62`). |
| Fixed; immutable proof pending | The action cancellation handler existed but was no longer registered as an API route after a merge overlap. | Restored `POST /api/v1/actions/<id>/cancel` with rate limiting and direct authentication, owner-isolation, valid-cancel, audit, and terminal-state rejection coverage. |
| Fixed; immutable proof pending | Excessively nested professional-review JSON could be swallowed by Flask's silent parser and misclassified as a missing text field on Linux. | Added a bounded pre-parse depth scanner that ignores quoted braces and rejects excessive nesting before JSON decoding; six focused body/depth cases and the final Linux suite pass. |

This log distinguishes observed defects from unverified deployment risks. New
findings require a reproduction/evidence link and a verification result before
being marked fixed.
