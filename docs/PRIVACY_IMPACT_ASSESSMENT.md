# Privacy Impact Assessment

**Assessment date:** 2026-07-29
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
| Phase 1 skills, experience, and support answers | Founder-reported core-work confidence, related experience, completed project history, mentor/technical support, and initial manual/no-code route | Raw answers are evaluated during the request; resulting overall readiness, blockers, and conditional compensation claims are stored in the owner-scoped profile | Explicit bounded inputs; claims remain unverified until evidence is reviewed; stored profile data follows the existing export and transactional account-deletion controls. Do not collect mentor/partner names or contact details in this assessment. |
| Opportunity pipeline details and stage history | Founder-managed potential customer, pilot, grant, mentor, co-founder, funder, partner, or sale records | API/database | Owner/venture-scoped reads and writes; included in owner export and transactional account deletion. Avoid adding sensitive prospect details or external contact enrichment without a separate purpose and review. |
| Sensitive self-reported information (financial stress, health/personal signals) | Only when a founder provides it during assessment; explicit consent where the category requires it | API/database; optional AI provider only after separate consent | Current consent state is append-only and revocable; AI routes check `AI_PROCESSING` before transfer. |
| Resume text and derived profile | Optional resume enrichment requested by the founder | API/database | Authenticated PDF/TXT intake, 5 MB bound, parser validation, and no public file serving path. |
| Consent history, IP, and user-agent metadata | Prove and manage consent decisions | API/database | A consent grant/revocation appends a record; the founder can inspect status/log and revoke optional categories. |
| Owner lifecycle audit metadata | Give the founder and operators bounded evidence of account, assessment, notification, and reminder state transitions | API/database | Events are append-only, owner-scoped, metadata-allowlisted, retained only for the lifetime of the account, and transactionally deleted at erasure. The application has no legal-hold retention exception. |
| Account-erasure receipt | Recover truthful proof after a committed deletion response is lost | API/database | Exactly one immutable receipt remains linked to the anonymized account row. That stable tombstone link and bounded counts make the receipt minimal pseudonymized proof that permits controller-side singling out; it is not anonymous. The client recovery bearer is a canonical UUIDv4; only its SHA-256 hash is persisted. The rate-limited unauthenticated recovery endpoint gives invalid and unknown bearers the same response and, on success, returns only receipt ID, deletion time, and completion state. Neither response exposes the internal account link, counts, bearer/hash, identity, answers, credentials, or free text. |
| Connected-account tokens and account metadata | Optional external connection and approved action execution | API/database | Tokens use Fernet encryption; production now rejects the missing-crypto plaintext fallback. Normal API serialization and export redact token/secret fields. |
| LLM prompt-derived inputs and usage metadata | Optional founder-requested insights | Approved AI provider only after consent; local operational log | Generic unmetered calls are blocked. The sole live path is consented, rate-limited, metered, and logs only metadata/lengths, not prompts or responses. |
| Billing email, checkout metadata, and credit receipts | One-time prepaid credit replenishment | Stripe/API/database | Stripe-hosted Checkout; signed webhook plus amount/currency/metadata validation before idempotent credit grant. On erasure, direct owner links are removed while minimal Stripe lifecycle identifiers remain as pseudonymized financial-reconciliation data. The controller can re-associate those identifiers through Stripe; their lawful basis and retention duration require an approved controller policy. |
| In-app notifications, reminders, and private workspace invitations | Founder-requested workflow coordination | API/database | Owner-scoped pagination; reminders are durable; expired invitation secrets are redacted; approved transient records are cleaned only through dry-run-first, legal-hold-aware retention. |
| Support diagnostics | Consented troubleshooting | Operator-selected directory outside the repository | The bundle hashes its consent reference and contains only allowlisted app/dependency status metadata and normalized error codes; it rejects repository/symlink destinations and raw failures. |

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
6. Live external actions are queued and return a pending state. A separately
   executable worker rechecks policy and reconciles durable provider receipts;
   neither queue acceptance nor a manual confirmation is represented as
   third-party delivery proof.

No browser analytics vendor SDK or platform-wide founder analytics endpoint was
identified in this review. Existing dashboard analytics are local, owner-scoped
derivations of stored records. Dashboard cache reads and publications share the
durable account-erasure fence with metered insights, and erasure removes only
the deleted founder's cache entries after persisting that fence.

## Rights And Controls

| Right/control | Evidence | Limitation |
| --- | --- | --- |
| Access/export | Authenticated `GET /api/v1/privacy/export` returns user-owned records and lists redacted fields. | The export is a JSON download; portability format and support process need product/legal review. |
| Erasure | Confirmed authenticated deletion first fences and removes founder-derived Redis caches, then purges discovered owner/child rows including owner lifecycle audit events, anonymizes the account, and atomically persists one immutable minimal receipt in SQL. A post-fence SQL failure rolls SQL changes back while the cache fence and purge remain; the founder retries with the same deletion operation ID. The browser keeps its recovery UUID only in tab-scoped session storage for at most 24 hours; an exact retry or the rate-limited recovery endpoint returns the same minimal proof after a lost response. | Aggregate benchmark statistics, the minimal pseudonymized erasure receipt, and detached Stripe lifecycle identifiers may remain. The receipt permits controller-side singling out through its stable anonymized-account link. The Stripe identifiers are pseudonymized, not anonymous, because the controller can re-associate them through its provider account. Active recurring billing blocks deletion until cancellation. No application legal-hold exception retains owner lifecycle events. Downgrade refuses to drop owner audit/receipt tables while either contains evidence. |
| Consent and withdrawal | `/api/v1/consent/status`, grant, revoke, and log expose the current state and history; optional AI, outreach, benchmark, and account-connection categories can be revoked. | Assessment storage is necessary for the service; the founder must delete the account to stop it. Legacy `/api/mvp/consent` is compatibility-only and must not be treated as the canonical AI-consent path. |
| Confidentiality | Exact-origin production checks, security headers, owner-scoped service patterns, secret redaction, encrypted connection tokens, and rate limits are implemented. | Live TLS/proxy behavior and cookie attributes need deployed-browser proof. |
| Retention and minimization | The retention command is dry-run by default, cleans only approved transient notification/reminder classes, redacts expired invitation secrets, honours explicit/invalid legal holds fail-closed, and uses bounded locked batches. Owner lifecycle audit events instead follow the account lifetime and have no application hold exception; one minimal pseudonymized erasure receipt and pseudonymized financial-reconciliation identifiers remain afterward. | Founder records, consent/payment/delivery receipts, backups, and support-bundle schedules require separately approved policies. In particular, this repository does not assert an approved lawful basis or retention duration for detached Stripe identifiers; no broad time-based founder purge is implied. |

## Highest Privacy Risks And Required Mitigations

| Risk | Current mitigation | Required follow-up |
| --- | --- | --- |
| Sensitive assessment data is sent to an external processor without meaningful consent. | The live insights route checks canonical `AI_PROCESSING` consent before provider use; other generic live-client calls fail closed. | Verify the consent wording, provider contract, geography, model policy, and an authorized non-production request before enabling a provider. |
| Connected-account credentials leak or are persisted plaintext. | Token fields are redacted from responses/exports and encrypted using Fernet; production refuses a missing crypto dependency. | Validate the actual deployment key source, rotation procedure, and recovery path. |
| A deletion request leaves orphaned personal data or returns unverifiable success after its response is lost. | Model-discovery deletion traverses owner/foreign-key descendants. The SQL purge, anonymization, owner-audit removal, and bounded pseudonymized receipt insert share one transaction; the Redis fence/purge precedes that transaction and deliberately persists after SQL rollback. Exact-operation retries return the same receipt. Only a hash of the recovery bearer is retained. ORM and PostgreSQL guards reject incomplete anonymization and receipt mutation/deletion, and schema downgrade refuses to discard retained evidence. | Rehearse deletion, post-fence rollback and same-operation retry, lost-response recovery, downgrade refusal, and empty downgrade/re-upgrade against PostgreSQL; routinely re-run coverage when models/migrations change. |
| Logs, backups, or operational support retain personal content too long. | LLM audit logs retain metadata rather than prompt/response content; runtime artifacts are ignored; support bundles are metadata-only and written outside the repository; approved transient records have bounded dry-run/apply cleanup. | Approve backup/support retention and erasure, immutable-receipt minimums, access owners, and restoration-versus-erasure behavior. |
| Detached Stripe identifiers are incorrectly treated as anonymous or retained without an approved schedule. | The deletion receipt and this DPIA classify them as pseudonymized, disclose controller re-association through Stripe, and limit their application purpose to financial reconciliation. | The controller/privacy owner must document the lawful basis, retention duration, access owners, and deletion procedure before production processing. |
| Founder data is exposed across tenants. | A registered-route inventory rejects both missing and invalid credentials on every non-allowlisted API method. High-risk privacy/action/workspace routes also have direct owner/non-owner coverage. | Continue adding semantic owner/non-owner tests whenever an owner-scoped query changes; authentication inventory alone cannot prove the resource predicate. |

## Launch Gates And Owners

The 2026-09-19 candidate adds public bilingual `/privacy-notice` information
before registration, with links from the website, registration and login.
It deliberately identifies unconfirmed controller/contact/retention/provider
details and is not an approved production notice. Optional public build values
`VITE_PRIVACY_OPERATOR` and `VITE_PRIVACY_EMAIL` must contain only owner-confirmed
public contact details, never credentials. The Dockerfile accepts explicit build
arguments; canonical release builds leave them unconfigured. A configured image
requires a rebuild and fresh release evidence, not an assumed runtime env change.
This implementation does not satisfy the legal-owner approval gate below.

| Gate | Accountable role | Evidence required |
| --- | --- | --- |
| Confirm data-controller/processor roles, applicable jurisdictions, notices, and lawful basis | Product/legal owner | Signed privacy notice and processor inventory; no code-only inference. |
| Approve each live LLM/Stripe/external-account processor | Privacy/security owner | Contract, location/retention terms, protected credential verification, and test result without founder data. |
| Configure production secret and encryption-key management | Deployment owner | Redacted startup/rotation evidence and access-control review. |
| Prove proxy/TLS and privacy UI journeys | Release owner | Browser test against non-production deployment, including consent revocation, export, and deletion. |
| Approve retention and backup deletion | Privacy/operations owner | Approved class-by-class schedule, legal-hold rule, backup-erasure process, and restore/deletion drill. |

## Evidence Reviewed

- [`data_privacy_service.py`](../changepreneurship-backend/src/services/data_privacy_service.py)
  and [`privacy.py`](../changepreneurship-backend/src/routes/privacy.py) —
  export/deletion scope, redaction, and fail-closed purge behavior.
- [`vos_records.py`](../changepreneurship-backend/src/models/vos_records.py)
  and [`tests/test_privacy.py`](../changepreneurship-backend/tests/test_privacy.py)
  — opportunity data export and account-erasure coverage.
- [`account_erasure_receipt.py`](../changepreneurship-backend/src/models/account_erasure_receipt.py),
  [`owner_audit_event.py`](../changepreneurship-backend/src/models/owner_audit_event.py),
  [`tests/test_account_erasure_receipt.py`](../changepreneurship-backend/tests/test_account_erasure_receipt.py),
  and [`tests/test_postgres_owner_audit_append_only.py`](../changepreneurship-backend/tests/test_postgres_owner_audit_append_only.py)
  — minimal receipt shape, atomic retry behavior, account-lifetime audit
  retention, and ORM/PostgreSQL immutability.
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
- [`api_auth_contract.py`](../changepreneurship-backend/src/utils/api_auth_contract.py)
  and [`test_phase009_route_error_contract.py`](../changepreneurship-backend/tests/test_phase009_route_error_contract.py)
  — registered-route missing/invalid-token enforcement.
- [`data_retention_service.py`](../changepreneurship-backend/src/services/data_retention_service.py),
  [`support_bundle_service.py`](../changepreneurship-backend/src/services/support_bundle_service.py),
  [`tests/test_data_retention.py`](../changepreneurship-backend/tests/test_data_retention.py),
  and [`tests/test_support_bundle.py`](../changepreneurship-backend/tests/test_support_bundle.py)
  — scoped retention/legal-hold behavior and metadata-only support evidence.
