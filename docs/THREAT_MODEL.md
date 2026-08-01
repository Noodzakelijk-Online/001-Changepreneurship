# Threat Model And Security Design Review

**Review date:** 2026-08-01
**Scope:** the current React browser client, Caddy reverse proxy, Flask API,
PostgreSQL/Redis dependencies, and optional Stripe and LLM integrations.

This is an implementation review, not a penetration-test result. It records
the controls visible in this checkout and the operational evidence still
needed before a production launch.

## Assets And Trust Boundaries

| Asset | Boundary | Security property |
| --- | --- | --- |
| Session credentials | Browser to Flask | An attacker cannot impersonate a founder. |
| Founder data | Browser/API/database/optional AI provider | A founder can access and erase only their own data; external transfer needs consent. |
| Credits and payment events | API to Stripe | Credits are granted only after a signed, paid, correctly priced event. |
| Provider credentials | Deployment secret store to API | Credentials are never exposed in responses, logs, source control, or this review. |
| External actions | Founder approval to executor | An action is owner-scoped, approved, non-stale, and connection-authorized before a real external side effect. |

The browser, reverse proxy, API, database/cache, deployment operator, Stripe,
and each AI provider are separate trust boundaries. The API must not trust a
browser-supplied user ID, action state, billing result, origin, uploaded file,
or provider output.

## Threat Review

| Threat | Current design and evidence | Residual risk / release requirement |
| --- | --- | --- |
| Cross-account reads or mutations | A central API boundary permits anonymous access only to named auth/health/preflight and signed-callback endpoints. A live URL-map regression sends both missing and invalid tokens to every other registered API method. Retained owner-scoped services and workspace/review routes have direct isolation tests. | The route inventory proves authentication, not every authenticated resource predicate. Require owner/non-owner coverage whenever an owner-scoped route or query changes. |
| Session theft or cross-site state changes | Production requires a secret key and explicit HTTPS origins. Register/login issue `HttpOnly`, `Secure`, `SameSite=Strict`, `Path=/` session cookies. State-changing requests reject a mismatched exact `Origin` or parsed `Referer`, and cookie-authenticated mutations are rejected when both headers are absent. Focused regressions cover issuance and denial; API/Caddy responses deny framing and set restrictive browser headers. | A live proxy/browser deployment remains unverified and is one of the excluded external-environment proofs. Confirm TLS, cookie, CORS, and source-header behavior against the exact public origin before launch. |
| Premature assessment completion or fabricated phase artifacts | The API owns the exact Phase 2–4 required-question and structured-field contracts. Missing or malformed required answers remain durably saved but cannot mark the phase complete, unlock the next phase, or synthesize completion artifacts; the frontend mirrors the same gate. | The focused backend/frontend contracts pass. Repeat the running-stack assessment journey against the frozen candidate; browser proof is not inferred from unit/API tests. |
| Unsafe regulatory classification | Browser onboarding, the deterministic first snapshot, and the founder operating matrix share normalized regulatory text cases. Explicit `yes` and `unsure` answers, plus matched regulated-domain vocabulary, take the cautious route. | Classification is advisory and fail-closed, not legal or regulatory advice. Preserve shared-case parity whenever the vocabulary or intake options change. |
| Test helpers or simulated execution exposed in production | Startup validation rejects production test helpers, sandbox execution, mock LLMs, and disabled rate limits. Conditional blueprint registration keeps helpers out of ordinary production processes. | Deployment configuration must be verified in the actual secret store and container image. |
| Secret leakage | Production configuration rejects placeholder secrets; the repository ignores secret/runtime artifacts. Provider status is redacted configuration presence only. | Protected-store access policy, rotation, and revocation are operational controls; follow [`CREDENTIAL_ROTATION_RUNBOOK.md`](CREDENTIAL_ROTATION_RUNBOOK.md). |
| Unsafe upload / parser abuse | Resume upload requires authentication, permits only PDF/TXT, bounds request and file size, sanitizes the filename, validates signature/page/text structure, and scans the bounded in-memory stream through a dependency-free ClamAV protocol client. Production fails closed when scanning is disabled, unavailable, or malformed. | A real scanner/deployment result is one of the excluded external-environment proofs. Keep uploads out of public serving paths and repeat the same fail-closed review before accepting or storing another file class. |
| AI data disclosure, unmetered use, or fabricated output | Provider-backed insights require authenticated AI-processing consent, a rate limit, configured token prices, credit reservation/settlement, and truthful fallback/refund behaviour. Generic unmetered live calls are blocked. | Perform one authorized non-production request using a protected credential and inspect only redacted operational evidence. Provider output remains untrusted advisory content. |
| Billing/webhook forgery | Checkout uses Stripe-hosted Checkout. Webhooks require signature verification, paid payment mode, expected metadata/currency/amount, and idempotent credit grant. | A signed Stripe test event and account-level webhook configuration remain unverified. |
| Unauthorized or duplicate outbound action | `UserActionService` requires an owner-scoped, approved, non-stale action. Workspace review forbids self-review and records reviewer identity/reason. Live execution is queue-only; the worker rechecks policy, uses leases/claim fencing, bounded retries, stable idempotency keys, durable receipts, ambiguous-delivery reconciliation, and an operator safety stop. Manual-delivery confirmation accepts only a bounded JSON object with literal `true`; legacy ambiguous delivery requires an explicit owner-scoped delivered/not-delivered resolution, and retries do not duplicate the durable projection. Signed sandbox callbacks bind the action/owner and fail closed. | Do not add another executor without the same destination, credential, idempotency, receipt, revocation, audit, retry, and stop controls. A real delivery result remains excluded external proof. |
| Denial of service or dependency outage | Flask-Limiter protects sensitive routes and production rejects disabled rate limiting. Upload, AI, collection, notification, and review endpoints have bounded limits/pagination. Redis clients use bounded connection/socket timeouts; liveness is separate from dependency readiness; both action and reminder workers have bounded polling/recovery behavior. | Proxy and production-volume effectiveness remain deployed-runtime evidence and are not inferred from local tests. |
| Transport/UI injection | Caddy exposes the API through the proxy; Compose binds the backend to loopback. API and proxy headers constrain framing, MIME sniffing, CSP, referrer data, and browser hardware permissions. | Confirm deployed TLS, HSTS, Caddy hostname, and frontend CSP against the actual public origin. |
| Database migration/data integrity failure | The migration graph is single-headed at `data_consent_append_only`; current-record and founder-profile uniqueness constraints reconcile older rows before enforcing uniqueness. PostgreSQL 16.14 upgrade/downgrade/re-upgrade and founder concurrency passed, `flask db check` reported no drift, an isolated restore recovered 87 application tables/86 sequences, OID-verified retention passed, and 200,000-row-per-collection query plans had no temp spill. | Repeat affected database gates if migrations/database code changes after candidate freeze. Local query-plan evidence is not deployed-production capacity proof. |
| Support or retention tooling leaks founder data | The support-bundle command accepts only a consent reference, hashes it, allowlists metadata/status/error-code fields, rejects repository/symlink output paths, writes atomically with owner-only permissions, and suppresses raw failures. Retention cleanup is dry-run first, legal-hold aware, limited to approved transient classes, and commits bounded pages with explicit partial/rerun evidence. Its PostgreSQL test creates a UUID database through an explicit admin URL/confirmation and verifies the database OID before forced drop. | Keep founder content and identifiers outside support bundles, and do not add a retention class without an approved schedule, legal-hold rule, backup-erasure path, and focused regression. |

## Design Decisions

- The system is multi-tenant by founder `user_id`; all new persistence and
  routes must make ownership explicit.
- Only the consented, metered insights path may call a live LLM. A configured
  key is not evidence of reachability or authorization.
- External delivery is manual by default. A successful manual confirmation is
  a founder assertion, not proof of third-party delivery.
- Live external delivery is accepted only through the durable queue/receipt
  boundary; an HTTP `202` means pending work, never completed delivery.
- Operational credentials belong in a protected deployment store, never in
  source, test output, logs, or user-facing status endpoints.
- Security-sensitive production configuration fails startup instead of falling
  back to a permissive mode.

## Review Gates

Before production release, an authorized operator must record redacted evidence
for the following gates:

1. Deploy with production validation passing and test helpers/sandbox execution
   disabled.
2. Confirm public TLS/proxy headers and exact allowed origins from a browser.
3. Run the non-production Stripe and provider checks described in their
   respective runbooks, recording no secrets or founder content.
4. Preserve the passing isolated PostgreSQL migration, concurrency,
   backup/restore, retention, and pagination evidence; rerun affected gates if
   the release candidate changes.
5. Run dependency, license, and external penetration-test review appropriate
   to the deployed surface.

## Evidence Reviewed

- [`src/main.py`](../changepreneurship-backend/src/main.py) — production
  validation, proxy trust, CORS/CSRF, headers, and conditional test routes.
- [`production_config.py`](../changepreneurship-backend/src/utils/production_config.py)
  — fail-closed production configuration.
- [`privacy.py`](../changepreneurship-backend/src/routes/privacy.py) and
  [`data_import.py`](../changepreneurship-backend/src/routes/data_import.py) —
  authenticated privacy and file-intake boundaries.
- [`ai_routes.py`](../changepreneurship-backend/src/routes/ai_routes.py),
  [`llm_client.py`](../changepreneurship-backend/src/services/llm_client.py),
  and [`billing.py`](../changepreneurship-backend/src/routes/billing.py) —
  consent, metering, provider, and payment paths.
- [`user_action_service.py`](../changepreneurship-backend/src/services/user_action_service.py)
  [`action_execution_policy.py`](../changepreneurship-backend/src/services/action_execution_policy.py),
  [`action_queue_worker.py`](../changepreneurship-backend/src/services/action_queue_worker.py),
  and [`review_queue.py`](../changepreneurship-backend/src/routes/review_queue.py)
  — action authorization, human review, queueing, receipt reconciliation, and
  execution boundary.
- [`api_auth_contract.py`](../changepreneurship-backend/src/utils/api_auth_contract.py)
  and [`test_phase009_route_error_contract.py`](../changepreneurship-backend/tests/test_phase009_route_error_contract.py)
  — explicit anonymous-route allowlist and registered-route authentication/error
  inventory.
- [`data_retention_service.py`](../changepreneurship-backend/src/services/data_retention_service.py),
  [`support_bundle_service.py`](../changepreneurship-backend/src/services/support_bundle_service.py),
  and [`operator_safety_stop.py`](../changepreneurship-backend/src/utils/operator_safety_stop.py)
  — bounded cleanup, metadata-only support evidence, and fail-closed emergency
  controls.
- Existing focused security, privacy, authorization, upload, provider, and
  production-configuration tests listed in [`ACCEPTANCE_TESTS.md`](ACCEPTANCE_TESTS.md).
