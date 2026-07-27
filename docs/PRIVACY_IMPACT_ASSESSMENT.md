# Privacy Impact Assessment

**Assessment date:** 2026-07-23
**System:** Changepreneurship founder-assessment platform
**Decision:** Conditional — the reviewed code has important privacy controls,
but launch needs the operational gates below. This document is an engineering
assessment, not legal advice or a substitute for a jurisdiction-specific DPIA.

## Purpose And Scope

The platform helps a founder assess and operate a venture. It stores account
data, assessment answers, derived venture records, evidence, actions, optional
resume analysis, consent records, external-account metadata, and optional
payment/provider activity. The assessment covers the browser, API, database,
logs, and optional external processors.

## Processing Inventory

| Data category | Purpose and current basis | Storage/recipient | Control |
| --- | --- | --- | --- |
| Account identity, password hash, session token | Account access and the requested service; contract | API/database | Authenticated session validation; export redacts authentication fields; deletion anonymizes the account and invalidates owned session rows. |
| Assessment, venture, action, evidence, and outcome data | Founder-facing assessment and operating guidance; contract | API/database | Owner-scoped queries, export, and transactional deletion. |
| Sensitive self-reported information (financial stress, health/personal signals) | Only when a founder provides it during assessment; explicit consent where the category requires it | API/database; optional AI provider only after separate consent | Current consent state is append-only and revocable; AI routes check `AI_PROCESSING` before transfer. |
| Resume text and derived profile | Optional resume enrichment requested by the founder | API/database | Authenticated PDF/TXT intake, 5 MB bound, parser validation, and no public file serving path. |
| Consent history, IP, and user-agent metadata | Prove and manage consent decisions | API/database | A consent grant/revocation appends a record; the founder can inspect status/log and revoke optional categories. |
| Connected-account tokens and account metadata | Optional external connection and approved action execution | API/database | Tokens use Fernet encryption; production now rejects the missing-crypto plaintext fallback. Normal API serialization and export redact token/secret fields. |
| LLM prompt-derived inputs and usage metadata | Optional founder-requested insights | Approved AI provider only after consent; local operational log | Generic unmetered calls are blocked. The sole live path is consented, rate-limited, metered, and logs only metadata/lengths, not prompts or responses. |
| Billing email, checkout metadata, and credit receipts | One-time prepaid credit replenishment | Stripe/API/database | Stripe-hosted Checkout; signed webhook plus amount/currency/metadata validation before idempotent credit grant. |

## Data Flows And Disclosure Conditions

1. A founder uses the browser over the configured public origin; the API derives
   their identity from the session, never a request body user ID.
2. The API persists founder data in its configured database. It may maintain
   non-identifying aggregate benchmark statistics after account deletion.
3. Assessment data leaves the platform for an LLM only from the insights path,
   only with current `AI_PROCESSING` consent, configured pricing, and a credit
   reservation. A provider failure returns a truthful no-result fallback.
4. Payment data uses Stripe-hosted Checkout; the application processes signed
   event data rather than collecting card data itself.
5. An external account is usable only after account-connection consent and an
   action approval/connection-policy check. Manual execution is the default.

No browser analytics vendor SDK or platform-wide founder analytics endpoint was
identified in this review. Existing dashboard analytics are local, owner-scoped
derivations of stored records.

## Rights And Controls

| Right/control | Evidence | Limitation |
| --- | --- | --- |
| Access/export | Authenticated `GET /api/v1/privacy/export` returns user-owned records and lists redacted fields. | The export is a JSON download; portability format and support process need product/legal review. |
| Erasure | Confirmed authenticated deletion purges discovered owner/child rows, rolls back on a purge error, anonymizes the account, and returns a receipt. | Aggregate benchmark statistics may remain only without identifiers. Active legacy recurring billing blocks deletion until cancellation. |
| Consent and withdrawal | `/api/v1/consent/status`, grant, revoke, and log expose the current state and history; optional AI, outreach, benchmark, and account-connection categories can be revoked. | Assessment storage is necessary for the service; the founder must delete the account to stop it. Legacy `/api/mvp/consent` is compatibility-only and must not be treated as the canonical AI-consent path. |
| Confidentiality | Exact-origin production checks, security headers, owner-scoped service patterns, secret redaction, encrypted connection tokens, and rate limits are implemented. | Live TLS/proxy behavior and cookie attributes need deployed-browser proof. |

## Highest Privacy Risks And Required Mitigations

| Risk | Current mitigation | Required follow-up |
| --- | --- | --- |
| Sensitive assessment data is sent to an external processor without meaningful consent. | The live insights route checks canonical `AI_PROCESSING` consent before provider use; other generic live-client calls fail closed. | Verify the consent wording, provider contract, geography, model policy, and an authorized non-production request before enabling a provider. |
| Connected-account credentials leak or are persisted plaintext. | Token fields are redacted from responses/exports and encrypted using Fernet; production refuses a missing crypto dependency. | Validate the actual deployment key source, rotation procedure, and recovery path. |
| A deletion request leaves orphaned personal data. | Model-discovery deletion traverses owner/foreign-key descendants, is transactional, and has focused regression coverage. | Rehearse against PostgreSQL and routinely re-run coverage when models/migrations change. |
| Logs, backups, or operational support retain personal content too long. | LLM audit logs retain metadata rather than prompt/response content and runtime artifacts are ignored. | Define retention schedules, backup retention/deletion, access controls, and support-export procedure in Phase 102. |
| Founder data is exposed across tenants. | Authorization/owner-isolation tests cover key privacy/action flows. | Expand route-by-route authorization coverage and validate with a deployed browser stack. |

## Launch Gates And Owners

| Gate | Accountable role | Evidence required |
| --- | --- | --- |
| Confirm data-controller/processor roles, applicable jurisdictions, notices, and lawful basis | Product/legal owner | Signed privacy notice and processor inventory; no code-only inference. |
| Approve each live LLM/Stripe/external-account processor | Privacy/security owner | Contract, location/retention terms, protected credential verification, and test result without founder data. |
| Configure production secret and encryption-key management | Deployment owner | Redacted startup/rotation evidence and access-control review. |
| Prove proxy/TLS and privacy UI journeys | Release owner | Browser test against non-production deployment, including consent revocation, export, and deletion. |
| Define retention and backup deletion | Privacy/operations owner | Approved schedule and a restore/deletion drill. |

## Evidence Reviewed

- [`data_privacy_service.py`](../changepreneurship-backend/src/services/data_privacy_service.py)
  and [`privacy.py`](../changepreneurship-backend/src/routes/privacy.py) —
  export/deletion scope, redaction, and fail-closed purge behavior.
- [`data_consent_log.py`](../changepreneurship-backend/src/models/data_consent_log.py),
  [`safety.py`](../changepreneurship-backend/src/routes/safety.py), and
  [`ConsentSettingsPage.jsx`](../changepreneurship-enhanced/src/pages/ConsentSettingsPage.jsx)
  — canonical consent state, grant/revoke API, and UI.
- [`external_connection.py`](../changepreneurship-backend/src/models/external_connection.py)
  — token encryption, redaction, and production crypto-dependency guard.
- [`ai_routes.py`](../changepreneurship-backend/src/routes/ai_routes.py),
  [`llm_client.py`](../changepreneurship-backend/src/services/llm_client.py), and
  [`llm_audit_logger.py`](../changepreneurship-backend/src/utils/llm_audit_logger.py)
  — consented provider boundary and metadata-only audit logs.
- [`tests/test_privacy.py`](../changepreneurship-backend/tests/test_privacy.py)
  and [`tests/test_external_connection_security.py`](../changepreneurship-backend/tests/test_external_connection_security.py)
  — direct regression evidence.
