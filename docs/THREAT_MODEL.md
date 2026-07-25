# Threat Model And Security Design Review

**Review date:** 2026-07-23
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
| Cross-account reads or mutations | Authenticated routes derive the actor from [`verify_session_token`](../changepreneurship-backend/src/utils/auth.py). Canonical action access filters by both action and owner in [`UserActionService`](../changepreneurship-backend/src/services/user_action_service.py). Direct isolation and action-authorization tests cover this boundary. | The legacy route surface is broad; add route-by-route authorization coverage when changing an owner-scoped endpoint. |
| Session theft or cross-site state changes | Production requires a secret key and explicit HTTPS origins. State-changing requests reject a mismatched exact `Origin` or parsed `Referer`; API/Caddy responses deny framing and set restrictive browser headers. | Browser-cookie issuance and a live proxy deployment have not been tested. Before cookie-auth becomes the primary flow, add CSRF-token or same-site-cookie verification and browser coverage for requests with missing `Origin`/`Referer`. |
| Test helpers or simulated execution exposed in production | Startup validation rejects production test helpers, sandbox execution, mock LLMs, and disabled rate limits. Conditional blueprint registration keeps helpers out of ordinary production processes. | Deployment configuration must be verified in the actual secret store and container image. |
| Secret leakage | Production configuration rejects placeholder secrets; the repository ignores secret/runtime artifacts. Provider status is redacted configuration presence only. | Protected-store access policy, rotation, and revocation are operational controls; follow [`CREDENTIAL_ROTATION_RUNBOOK.md`](CREDENTIAL_ROTATION_RUNBOOK.md). |
| Unsafe upload / parser abuse | Resume upload requires authentication, permits only PDF/TXT, bounds request and file size, sanitizes the filename, and delegates signature/page/text checks before analysis. | No antivirus or asynchronous malware-scanning pipeline exists. Keep uploads out of public serving paths and add scanning before storing arbitrary new file types. |
| AI data disclosure, unmetered use, or fabricated output | Provider-backed insights require authenticated AI-processing consent, a rate limit, configured token prices, credit reservation/settlement, and truthful fallback/refund behaviour. Generic unmetered live calls are blocked. | Perform one authorized non-production request using a protected credential and inspect only redacted operational evidence. Provider output remains untrusted advisory content. |
| Billing/webhook forgery | Checkout uses Stripe-hosted Checkout. Webhooks require signature verification, paid payment mode, expected metadata/currency/amount, and idempotent credit grant. | A signed Stripe test event and account-level webhook configuration remain unverified. |
| Unauthorized outbound action | `UserActionService` requires an owner-scoped, approved, non-stale action. The policy service requires a healthy permitted connection; the safe default is a manual handoff. | Do not add a live executor without a threat review of its token storage, destination allowlist, idempotency, audit trail, and rollback behaviour. |
| Denial of service or dependency outage | Flask-Limiter protects sensitive routes and production rejects disabled rate limiting. Upload and AI endpoints have bounded limits; readiness separates process liveness from dependency health. | Redis behaviour, proxy limits, and rate-limit effectiveness need Docker/deployed-environment validation. |
| Transport/UI injection | Caddy exposes the API through the proxy; Compose binds the backend to loopback. API and proxy headers constrain framing, MIME sniffing, CSP, referrer data, and browser hardware permissions. | Confirm deployed TLS, HSTS, Caddy hostname, and frontend CSP against the actual public origin. |
| Database migration/data integrity failure | Migrations and current-record constraints are regression-tested; privacy deletion is designed to fail closed on a purge error. | Historical fresh-install migration coverage and PostgreSQL migration rehearsal remain incomplete. |

## Design Decisions

- The system is multi-tenant by founder `user_id`; all new persistence and
  routes must make ownership explicit.
- Only the consented, metered insights path may call a live LLM. A configured
  key is not evidence of reachability or authorization.
- External delivery is manual by default. A successful manual confirmation is
  a founder assertion, not proof of third-party delivery.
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
4. Run PostgreSQL migration and backup/restore rehearsals on an isolated
   environment.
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
  and [`action_execution_policy.py`](../changepreneurship-backend/src/services/action_execution_policy.py)
  — action authorization and execution boundary.
- Existing focused security, privacy, authorization, upload, provider, and
  production-configuration tests listed in [`ACCEPTANCE_TESTS.md`](ACCEPTANCE_TESTS.md).
