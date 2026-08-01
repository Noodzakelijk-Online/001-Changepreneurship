# API Route and Authentication Inventory

## Scope and Limitations

This document inventories registered route groups, authentication boundaries,
and the shared API error contract. It does **not** map every backend endpoint to
frontend, service, worker, or external callers. It also does not prove runtime
usage or establish that every duplicate or dead path has been retired. Those
claims require a separate endpoint-to-caller trace on the frozen release
candidate.

## Core API Surfaces

- `/api/auth/*`: registration, login, logout, session/profile verification.
- `/api/assessment/*`: phase list, start/resume, response save, progress update, response read.
- `/api/analytics/*`: dashboard analytics.
- `/api/v1/privacy/*`: user export, delete account, connected accounts.
- `/api/v1/*`: phase-specific, venture-state, evidence, deliverables, actions, billing, and LLM status routes.
- `/api/health`: lightweight health endpoint.
- `/api/readiness`: database-backed readiness endpoint used by deployment health checks.

## Route Contract Inventory

Operators can emit the registered API surface as deterministic JSON without
starting a public documentation endpoint:

```powershell
cd changepreneurship-backend
flask --app src.main api-contracts | Select-Object -Last 1
```

The inventory contains each `/api/**` route and its application methods, plus
the required error-envelope fields and anonymous-boundary inventory. The only
anonymous methods are explicit endpoint-name exceptions for authentication,
health/readiness, CORS preflight, and signed webhook/callback boundaries.
`tests/test_phase009_route_error_contract.py` walks the same live route map and
requires both missing and invalid tokens to receive `401` from every other API
method. A new sibling route cannot inherit public access from a path prefix.

The final-line filter excludes existing startup diagnostics from the JSON
stream. A public OpenAPI surface is intentionally deferred until the platform
has a public integration or SDK that needs one.

## Error Contract

Every JSON response under `/api` with a `4xx` or `5xx` status includes:

```json
{
  "success": false,
  "error": "A non-empty string"
}
```

Existing response fields remain in place for backwards compatibility.
Successful responses, including the liveness and ready states, are unchanged.
Non-JSON and binary responses are not rewritten. Unhandled API exceptions
return a generic `500` message in development and production; exception
details remain server-side in logs.

## Safety Controls

- Production requires `SECRET_KEY` and `ALLOWED_ORIGINS`.
- Production rejects unexpected state-changing request origins.
- Production now rejects `ENABLE_TEST_HELPERS=true`.
- Every non-allowlisted API method authenticates before route logic; retained
  owner-scoped assessment, venture, action, privacy, MVP, and workspace routes
  also have focused owner/non-owner coverage.
- The unused public Principles catalogue is no longer registered.
- Provider-backed insights require AI-processing consent, pricing, credits, and
  rate limits; Stripe credit grants require a signed webhook.

## Verification

- `tests/test_api_error_contract.py` covers legacy and v1 authentication
  failures, API `404` and `500` behavior, readiness field preservation,
  success/binary pass-through, and deterministic route inventory output.
- `tests/test_phase009_route_error_contract.py` covers the public endpoint
  allowlist, missing/invalid-token route inventory, raw exception/source
  scans, finite public domain errors, and type-only global error logging.
- `tests/test_health_endpoints.py` keeps the operational probe contract
  explicit, including the normalized not-ready response.
