# API Route and Authentication Inventory

## Scope and Result

The audit inventories every registered `/api` **method/path pair** against
parsed first-party HTTP call sites or an explicit retained-contract decision.
It does not count arbitrary source-text occurrences, comments, sibling routes,
the wrong HTTP method, invalid converter literals, or negative tests as runtime
callers.

The default application route map contains `293` route groups and `296`
method/path pairs:

- `112` have parsed first-party frontend HTTP calls;
- `181` are explicit acceptance/compatibility contracts; and
- `3` are explicit external health/readiness/webhook boundaries.

The test-enabled route map adds `5` non-production contracts, for `298` route
groups and `301` method/path pairs. The checked-in retention manifest therefore
contains `189` entries in total.

There are `0` unresolved orphans, `0` invalid manifest entries, `0`
unregistered non-test manifest entries, `0` redundant manifest entries, and
`0` retired endpoints still registered.

## Evidence Model

Runtime caller evidence is extracted only from concrete HTTP calls:

- frontend `fetch`, `apiService.request`, and method-specific service calls;
- Python HTTP client calls in backend services or workers; and
- PowerShell `Invoke-RestMethod` or `Invoke-WebRequest` calls in operator
  scripts.

The extractor records the request method, normalized target path, source file,
and line. Route matching is anchored to the complete path, preserves Flask
converter semantics, and treats `/api`-relative frontend paths explicitly.
References are capped at three per caller category.

Backend and browser tests are not runtime callers. A method/path pair without a
parsed runtime caller must have a route-specific entry in
[`API_RETENTION_MANIFEST.json`](API_RETENTION_MANIFEST.json) containing:

- the owning surface and concrete compatibility/external/test consumer;
- the retention reason and retirement condition;
- a concrete path satisfying the Flask converters;
- an executable acceptance test; and
- the exact expected response status.

`tests/test_api_retention_manifest.py` executes every retained contract against
an isolated in-memory test database. A negative test alone never creates or
retains a contract.

## Core API Surfaces

- `/api/auth/*`: registration, login, logout, session/profile verification.
- `/api/assessment/*`: phase list, start/resume, response save, progress update,
  and response read.
- `/api/analytics/*`: dashboard analytics.
- `/api/v1/privacy/*`: user export, delete account, and connected accounts.
- `/api/v1/*`: phase-specific, venture-state, evidence, deliverables, actions,
  billing, and provider-control routes.
- `/api/health`: lightweight health endpoint.
- `/api/readiness`: database-backed readiness endpoint used by deployment
  health checks.

## Deterministic Commands

Operators can emit the registered API surface without starting a public
documentation endpoint:

```powershell
cd changepreneurship-backend
flask --app src.main api-contracts | Select-Object -Last 1
```

The method-aware route-to-caller/retention inventory is emitted separately:

```powershell
cd changepreneurship-backend
$env:FLASK_SKIP_DOTENV = '1'
flask --app src.main api-usage-audit | Select-Object -Last 1
```

The JSON output contains route-group and method-pair counts, usage-class
counts, manifest validation results, retired-route results, unresolved orphans,
and the evidence record for every method/path pair. The CLI/live-inventory
equality test makes the output deterministic.

## Authentication and Error Contracts

The inventory complements, rather than replaces, the live authentication and
error-contract gates. `tests/test_phase009_route_error_contract.py` walks the
same URL map and requires missing and invalid tokens to receive `401` from
every non-public API method. Public access is granted only by explicit endpoint
name for authentication, health/readiness, CORS preflight, and signed
webhook/callback boundaries.

Every JSON response under `/api` with a `4xx` or `5xx` status includes a
non-empty `success: false` and `error` contract. Successful, non-JSON, and binary
responses remain unchanged, and unhandled API exceptions expose only generic
client text.

## Verification

- `tests/test_api_usage_audit.py` proves method separation, parent/child path
  boundaries, comment exclusion, converter validity, true-orphan failure,
  explicit-manifest enforcement, retired-route rejection, bounded references,
  and CLI/live-inventory equality.
- `tests/test_api_retention_manifest.py` executes all `189` retained contracts
  and checks their recorded expected statuses.
- `tests/test_phase009_route_error_contract.py` proves the public endpoint
  allowlist and authentication boundary for the live route map.
- `tests/test_api_error_contract.py` covers deterministic route inventory,
  readiness preservation, error envelopes, and safe API `404`/`500` behavior.
- `tests/test_health_endpoints.py` keeps the operational probe contract
  explicit, including normalized not-ready behavior.
