# Goal Completion Matrix

**Working branch:** `codex/phase-116-final-closeout`

**Current base commit:** `dfde4971fc657bbb0f2ecf02b126ede9bd6163f7`

**Last pushed revision:** `339cfb6c975dd0459d1144b607b204646dfe00da`

**Final candidate revision:** `pending`

**Final-closeout PR:** [#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77)

**Last pushed CI:** [run 30716193732](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30716193732) — failing; the reviewed local remediation is green but not frozen or pushed

This is the current closeout index for the 116 phases in
`D:/001-Changepreneurship__Giant_Codex_Goal_Prompt.pdf`. It supersedes the
older grouped status table and the point-in-time test counts in prior reports.
The authoritative file has SHA-256
`721B1C6CC7346688185BFC1D2CC20CACAF4A0320DDC960609584ED91E29A42AF`.
Its extracted 124-page text is byte-identical to the repository reference PDF,
despite different PDF container bytes and hashes.
The detailed historical evidence remains in
[`PDF_PHASE_EXECUTION_REPORT.md`](PDF_PHASE_EXECUTION_REPORT.md), but this
matrix is authoritative for current classification and gaps. It is provisional
until the exact-candidate test/PR/Oracle ledger in
[`116-VERIFICATION.md`](../.planning/phases/116-reliability-closeout/116-VERIFICATION.md)
is complete.

## Classification

- **Implemented** — the phase's repository deliverable exists with direct
  source, test, and/or reviewed-document evidence. This is not a claim that an
  excluded real external event happened.
- **Partial** — a concrete repository implementation or exact-candidate
  verification gate remains.
- **Missing** — no required repository artifact was found.
- **Blocked** — a required, non-excluded dependency prevents progress.
- **Not applicable** — the phase is solely one of the four user-excluded real
  external proofs.

These are the PDF status values; no custom `Combined`, `Evidenced locally`, or
`Partial — local gap` status is used. The excluded proofs are scope exceptions,
not claims that those events happened. The separate post-PR Oracle consultation
is a required goal-level gate and remains `pending`.

## Per-phase matrix

| Phase | PDF deliverable | Current classification | Current evidence / concrete gap |
| --- | --- | --- | --- |
| 000 | Repository integrity and true starting point | Implemented | Git history, working branch/base, dirty-candidate limitation, and final revision placeholder are recorded. |
| 001 | Complete file and dependency audit | Implemented | [`TECHNICAL_AUDIT.md`](TECHNICAL_AUDIT.md), manifests, route inventories, and compliance inputs provide the repository audit. |
| 002 | Product definition and user outcome contract | Implemented | [`CRITICAL_PATH.md`](CRITICAL_PATH.md) and [`REQUIREMENTS_TRACEABILITY.md`](REQUIREMENTS_TRACEABILITY.md) define the founder outcome, safe external boundaries, and evidence-based completion contract. |
| 003 | Critical path definition and smoke test | Implemented | Critical-path and acceptance artifacts plus backend journey tests exist; final browser execution is tracked separately under phases 043/115. |
| 004 | Architecture decision and current stack validation | Implemented | React/Vite, Flask/SQLAlchemy, PostgreSQL/Redis, Caddy, worker, and Compose boundaries are documented; real deployed-runtime proof is excluded. |
| 005 | Data model, ownership, and persistence design | Implemented | [`DOMAIN_MODEL.md`](DOMAIN_MODEL.md), owner-scoped models/services, migrations, reconciliation, uniqueness, collection integrity, and venture-scoped assumption-provenance contracts cover the design. |
| 006 | Configuration validation and startup guards | Implemented | Production configuration rejects unsafe helpers/mocks/placeholders and has direct startup/configuration coverage. |
| 007 | Authentication model and session security | Implemented | Auth/session restoration, invalid-token handling, password/session boundaries, and direct backend/frontend regressions exist. |
| 008 | Authorization and resource ownership | Implemented | A live URL-map inventory probes missing and invalid credentials on every non-allowlisted API method; high-risk routes also have owner/non-owner tests. |
| 009 | API contract and error envelope | Implemented | Central public-route/error contracts, exact finite domain allowlists, type-only logging, and route fault injection cover the registered API. |
| 010 | Frontend architecture and navigation model | Implemented | React providers/routes, responsive SideNav, modal/focus behavior, locale-aware navigation, and focused regressions document the current model. |
| 011 | Core workflow vertical slice | Partial | Source and focused backend/frontend coverage exist; the frozen-candidate running-stack journey is still pending. |
| 012 | External provider reality review | Not applicable | A real provider connection/call is explicitly excluded; local consent, pricing, metering, failure, and no-fake-success controls are still tested. |
| 013 | Compliance and platform policy boundaries | Implemented | Security/privacy/threat/license/service reviews and fail-closed compliance policy exist. This is engineering evidence, not legal advice or service authorization. |
| 014 | No fake success and no mock production behavior | Implemented | Test-helper/mock guards, truthful fallback contracts, queue-pending semantics, and source checks exist. |
| 015 | Storage, files, uploads, and media safety | Implemented | Bounded in-memory parsing, traversal/type validation, and production fail-closed ClamAV scanning are implemented/tested; real scanner deployment proof is excluded. |
| 016 | Background jobs, schedulers, and workers | Implemented | Separately executable action/reminder workers have locking, heartbeat, recovery, bounded retry/polling, and focused coverage. |
| 017 | Idempotency and duplicate action prevention | Implemented | Stable action identities, atomic enqueue, callback signatures, receipt reconciliation, retry fencing, and duplicate-delivery tests exist. Current remediation additionally validates the complete outcome payload before mutation and commits or rolls back the action, evidence, and Venture Operating System (VOS) projection together; pushed `339cfb6` failed the manual-send action-lifecycle E2E, while focused and full local verification now pass. |
| 018 | Rate limits, cooldowns, and provider quotas | Implemented | Authenticated-owner/IP rate limits, upload/action/notification bounds, configured provider pricing/quota checks, and tests exist; real account quota is excluded. Pushed `339cfb6` failed the AI cooldown E2E, while focused and full local verification now pass. |
| 019 | Audit logging and event history | Implemented | Action/workspace/review/credit/consent/owner histories and privacy-safe type/code-only failure logging are implemented. Current migration tests require downgrade locking to preserve nonempty owner-audit and provenance evidence; final focused verification is pending. |
| 020 | User-facing dashboard and next-action design | Implemented | Dashboard keeps per-source state, full/partial failure, retry, blockers/next action, stale-request protection, and fail-closed export. |
| 021 | Forms, validation, and autosave behavior | Implemented | Assessment persistence is backend-authoritative with queued save coordination, stale-owner invalidation, failure status, and focused tests. Current remediation also makes a failed post-submit recomputation invalidate the old venture-state snapshot; final focused verification is pending. |
| 022 | Search, filters, sorting, and pagination | Implemented | Active action/evidence/assumption/phase/notification/review collections use owner-scoped bounded pagination, filters/order, and regression coverage. Evidence creation rejects future or overflowing collection dates, and only fresh qualifying evidence can affect phase state; final focused verification is pending. |
| 023 | Import and export workflows | Implemented | Resume import validates bounded PDF/TXT content and privacy/dashboard exports fail closed on unsafe/incomplete state. |
| 024 | Templates, presets, and reusable user defaults | Implemented | Owner-scoped reusable manual outreach drafts and persisted locale/workflow preferences use existing domain records/storage without fake delivery. |
| 025 | AI/provider abstraction and deterministic fallback | Implemented | Generic unmetered provider calls fail closed; the sole live path is consented/priced/metered; deterministic no-result/refund behavior is covered. Real provider proof is excluded. |
| 026 | Human review queue and approval gates | Implemented | Workspace-scoped reviewer roles, no self-review, decision reason/history, revocation filtering, and invitation privacy are implemented/tested. |
| 027 | Notifications and reminders | Implemented | Durable owner-scoped inbox notifications, pagination, recurring reminders, worker delivery, cancellation, and retention behavior exist. Pushed `339cfb6` failed notification schedule/cancel and reminder-cursor E2E cases; focused and full local verification now pass. No email-delivery claim is implied. |
| 028 | Privacy controls and data deletion | Implemented | Export/delete, redaction, transactional rollback, collaborator-safe workspace handling, consent, and session invalidation have direct coverage. Pushed `339cfb6` failed completed-deletion sign-out; current remediation refuses dispatch without recovery state and fences delayed owner-A responses from owner B. Focused and full local verification now pass. |
| 029 | Security headers and web security | Implemented | CSP, headers, CORS, exact-origin CSRF, proxy handling, static-route retirement, and direct security tests exist. |
| 030 | Secrets management and credential rotation | Implemented | Fail-closed validation, redacted diagnostics, ignored artifacts, and protected-store rotation/revocation/rollback runbook exist; real deployment rotation is excluded. |
| 031 | Local development one-command experience | Partial | Canonical Compose commands/install script exist; the exact-candidate clean rehearsal remains pending. |
| 032 | Docker and deployment readiness | Partial | Canonical Compose/Docker/Caddy/health configuration exists; final all/compat local stack evidence remains pending and real deployment proof is excluded. |
| 033 | Database migrations and rollback safety | Implemented | Prior upgrade/downgrade/re-upgrade and founder-profile concurrency evidence passed. The reconciled remote-tip candidate passes the exact PostgreSQL CI boundary selection (`62 passed`), the migration-path gate (`1 passed`), and the former lock-waiter failure repeatedly. Exact immutable-revision reconciliation remains pending. |
| 034 | CLI and doctor/self-diagnostic command | Implemented | `flask doctor`, API-contract, retention, reconciliation, support-bundle, and operator commands report safe metadata and have direct coverage. |
| 035 | Observability, health, and readiness endpoints | Implemented | Separate liveness/readiness behavior, bounded dependency checks, and container health wiring are covered. |
| 036 | Admin/operator diagnostics | Implemented | Founder-visible cross-tenant diagnostics are retired; authenticated/CLI/operator-safe metadata replaces a nonexistent admin-role fiction. |
| 037 | Demo mode with explicit labelling | Implemented | Production bypasses are removed/gated; explicit non-production fixtures/mock controls remain labelled and absent from production. |
| 038 | Fake provider lab for tests only | Implemented | Mock-provider paths are explicit non-production/test-helper behavior and production startup rejects them. |
| 039 | Test-data factories and fixtures | Implemented | Seed/test helpers and Playwright fixture creation are fail-closed outside explicit non-production use. |
| 040 | Backend test suite | Partial | The reconciled remote-tip candidate passes the expanded Linux/Python 3.12 suite (`1,771 passed, 66 skipped`). It remains `Partial` only because no immutable owner-reviewed commit exists yet. |
| 041 | Frontend and component test suite | Partial | The reviewed working tree passes `184` tests, lint, and two deterministic production builds. It remains `Partial` only because no immutable owner-reviewed commit exists yet. |
| 042 | Worker/job test suite | Implemented | Action/reminder worker claim, lease, heartbeat, retry, stop, recovery, fencing, persistence, and receipt regressions exist; deployed-worker proof is excluded. |
| 043 | End-to-end workflow tests | Partial | The final reconciled candidate passes the exact CI browser command (`49 + 4`) after the last backend review fixes; the prior full running-stack/visual suite passed (`667 passed, 2 skipped`). Immutable exact-commit evidence remains pending. |
| 044 | Acceptance test matrix | Partial | [`ACCEPTANCE_TESTS.md`](ACCEPTANCE_TESTS.md) maps the remediation contracts; focused, exact-CI, and full browser runs pass locally. The final commit SHA and PR-CI links remain pending. |
| 045 | Adversarial break-the-app tests | Implemented | Missing/invalid auth, owner isolation, callback forgery/replay, unsafe uploads, failures, retries, privacy rollback, and production guards have local adversarial tests. |
| 046 | Cross-user isolation tests | Implemented | Route-wide authentication plus focused assessment/action/privacy/workspace/MVP isolation tests cover retained owner boundaries. |
| 047 | File safety and path traversal tests | Implemented | Unsafe names/types/content, bounded parsing, scanner outage/threat/response, and no-write behavior are directly covered. |
| 048 | Provider failure simulation | Implemented | Deterministic provider failure, truthful no-result, credit refund/idempotency, logging privacy, and UI fallback behavior are covered without a real provider. |
| 049 | Accessibility review | Partial | Semantic/focus/live-region/component regressions and the full browser suite pass. Playwright fallback visual review is recorded; a frozen-revision four-viewport evidence package remains pending. |
| 050 | Responsive and browser compatibility | Partial | Chromium/Firefox/WebKit/mobile compatibility and responsive tests pass locally. A frozen-revision four-viewport evidence package remains pending. |
| 051 | Performance baseline and indexing | Implemented | On isolated PostgreSQL 16.14, representative route SQL over 200,000 rows per collection used owner-history indexes for pages, produced no temp spill, and kept sampled page/count queries below one second. This is not deployed-production capacity proof. |
| 052 | Large dataset and pagination testing | Implemented | Collection regressions exist. Prior local evidence: the PostgreSQL pagination selection passed (`48 passed`), including the production-shaped local dataset used for phase 051; exact final-candidate reconciliation remains pending. |
| 053 | Backup and restore procedures | Implemented | Guarded scripts/runbook/static tests exist; the reviewed working tree completed an isolated PostgreSQL restore at `assumption_provenance_forward` with 89 tables, 87 sequences, matching source/restore fingerprint, sentinel verification, and automatic target cleanup. |
| 054 | Data reconciliation and repair commands | Implemented | Credit reconciliation plus migration/bootstrap/current-record repair boundaries are explicit and dry-run/fail-closed where destructive; retention cleanup is evaluated separately under phase 102. |
| 055 | Product analytics local-first design | Implemented | Owner-scoped dashboard analytics and the absence of third-party/cross-tenant analytics are documented/tested; no speculative telemetry program is required. |
| 056 | SaaS readiness without forced billing | Implemented | Core workflows are not subscription-gated; optional prepaid credits, hosted Checkout, signed/validated/idempotent webhook simulation, and fail-closed boundaries exist. Real Stripe-event proof is excluded. |
| 057 | Internationalization and Dutch/English readiness | Implemented | EN/NL catalogue, device preference, dynamic document language, locale dates, key-completeness tests, and documented scope exist; final locale visual QA is pending under phases 049–050. |
| 058 | Feature flags and rollout controls | Implemented | Fail-closed production flags/test-helper guards and rollout/rollback policy exist; real deployed rollout proof is excluded. |
| 059 | Formal state machines | Implemented | Canonical action/review/worker/reminder/invitation states and transition/audit constraints are documented. Current remediation makes evidence/provenance transitions explicit: founder input cannot self-validate, only fresh owned `DIRECT`/`BEHAVIORAL` evidence qualifies, and venture-scoped projections use row locking; final focused verification is pending. |
| 060 | Domain model specification | Implemented | [`DOMAIN_MODEL.md`](DOMAIN_MODEL.md) maps tenant roots, canonical records, ownership, compatibility boundaries, and persistence. |
| 061 | Data invariants and constraints | Implemented | Reconciliation, partial uniqueness, founder-profile version locking, collection indexes, and evidence/provenance constraints exist. The reconciled remote-tip PostgreSQL selection passes `62` cases, including venture-scoped assumption races and downgrade locking that preserves owner-audit/provenance evidence. Immutable exact-commit proof remains pending. |
| 062 | Pre-action safety review screen | Implemented | Rationale/details, approval/review/connection/manual/pending states, no direct synchronous live success, and focused UI/API contracts exist. |
| 063 | Provider credential verification checklist | Implemented | Safe checklist and redacted configuration-presence status exist. Real credential/account verification is explicitly excluded. |
| 064 | Threat model and security design review | Implemented | [`THREAT_MODEL.md`](THREAT_MODEL.md) now covers route inventory, workers/review/receipts, scanning, retention/support, migrations, controls, and residual risk. |
| 065 | Privacy impact assessment | Implemented | [`PRIVACY_IMPACT_ASSESSMENT.md`](PRIVACY_IMPACT_ASSESSMENT.md) covers processing, rights, route boundary, retention/legal holds, support bundles, and launch gates. |
| 066 | Supply chain and dependency review | Partial | Application dependency audits and compliance self-tests are clean; workflow actions and container references are immutable, and the backend graph is exactly constrained. Canonical container/OS SBOM evidence is green on the pushed workflow, but exact final-commit evidence remains pending. |
| 067 | License and third-party service review | Partial | The license policy, exact-version Psycopg exceptions, service inventory, and canonical License/SBOM workflow pass. Final-commit inventory evidence and service-owner approvals remain pending. This is not legal advice. |
| 068 | CI/CD quality gates | Partial | The three historical failures are fixed on a candidate reconciled from PR #77's remote tip: backend `1,771/66`, exact PostgreSQL `62`, migration path `1`, frontend `184` plus lint/audits/deterministic `dist`, and exact E2E `49 + 4`. PR #77 still points at the older failing revision because commits require owner review; green final-commit checks remain pending. |
| 069 | Release process, canary, and rollback | Implemented | Runbook, health/migration/backup/canary/rollback gates, and fail-closed stop criteria exist. Real deployed canary/rollback proof is excluded. |
| 070 | Operator runbook | Implemented | [`OPERATOR_RUNBOOK.md`](OPERATOR_RUNBOOK.md) links readiness, workers, safety stops, migration, backup, retention, support, and rollback controls. |
| 071 | User guide and help system | Implemented | Guide and localized Help Center/navigation exist; independent non-technical-user validation is excluded. |
| 072 | Troubleshooting guide and error catalog | Implemented | [`TROUBLESHOOTING.md`](TROUBLESHOOTING.md) plus stable API/UI error states cover current safe outcomes. |
| 073 | UI action audit | Partial | The reviewed working tree completed the full interaction suite and Playwright visual fallback with no unresolved UI finding. Immutable final-commit evidence remains pending. |
| 074 | Backend endpoint usage audit | Partial | [`API_USAGE_AUDIT.md`](API_USAGE_AUDIT.md) covers registrations and authentication boundaries but explicitly does not trace every endpoint to frontend/service/worker/external callers or prove orphan retirement. A frozen-candidate endpoint-to-caller/orphan trace remains. |
| 075 | Documentation truthfulness audit | Partial | Closeout documents separate the green reviewed working tree from the older red PR revision and preserve all four external exclusions. The final post-freeze SHA/check-link/Oracle sweep remains pending. |
| 076 | Technical debt register | Implemented | [`TECHNICAL_DEBT_REGISTER.md`](TECHNICAL_DEBT_REGISTER.md) distinguishes exact-candidate gates, operational approval, scope exceptions, and real remaining ceilings. |
| 077 | Bug hunt log | Partial | Normal review additionally found and fixed an unregistered action-cancel endpoint and Linux deep-JSON error misclassification. The reconciled full backend and definitive browser runs pass. Final frozen-diff references remain pending. |
| 078 | Red-team review loop one | Partial | Security/backend normal review and adversarial tests completed with no unresolved merge blocker. Immutable final-commit evidence remains pending. |
| 079 | Red-team review loop two | Partial | Frontend/UI normal review, fault-injection tests, and visual fallback completed with no unresolved merge blocker. Immutable final-commit evidence remains pending. |
| 080 | Red-team review loop three | Partial | CI/migration/tests/documentation review completed and affected gates reran green locally. Immutable final-commit evidence remains pending. |
| 081 | Non-technical user simulation | Not applicable | An independent non-technical-user result is explicitly excluded. Automated/persona simulations do not claim independence. |
| 082 | Autonomy-first product review | Implemented | [`AUTONOMY_PRODUCT_REVIEW.md`](AUTONOMY_PRODUCT_REVIEW.md) and queue/manual/no-fake-success boundaries review the autonomy contract; live founder result is excluded. |
| 083 | Value review | Implemented | [`VALUE_AND_REALISM_REVIEW.md`](VALUE_AND_REALISM_REVIEW.md) evaluates useful founder outcomes and truthful limits; independent user result is excluded. |
| 084 | Product realism review | Implemented | Product/runtime/provider/manual-delivery boundaries are documented and enforced; deployed/user proof is excluded. |
| 085 | Requirements traceability | Partial | [`REQUIREMENTS_TRACEABILITY.md`](REQUIREMENTS_TRACEABILITY.md) maps current remediation contracts; local reviewed results are reconciled separately from the older failing PR revision. Final SHA, green PR checks, and Oracle verdict remain pending. |
| 086 | Task graph and dependency map | Implemented | [`TASK_GRAPH.md`](TASK_GRAPH.md) maps founder state, review/workers, privacy operations, candidate gates, PR, Oracle, and scope exceptions. |
| 087 | Codex worklog and checkpoints | Implemented | Worklog/checkpoints preserve historical evidence and current closeout instructions; final checkpoint is pending. |
| 088 | Context-loss resume safety | Implemented | Recovery guide plus matrix/trace/verification/gate ledger give the next agent exact state without relying on chat memory. |
| 089 | Progressive stabilization gates | Implemented | [`STABILIZATION_GATES.md`](STABILIZATION_GATES.md) and the verification ledger order focused, aggregate, runtime, PR, and Oracle proof. |
| 090 | No vanity work rule | Implemented | Debt/gate documents and Phase-116 changes prioritize real integrity, privacy, runtime, and evidence gaps over speculative features. |
| 091 | Feature-level definition of done | Implemented | Traceability defines explicit workflow/data/UI/AI/action/deployment completion criteria, including failures and scope exceptions. |
| 092 | Fresh-clone dry run | Partial | Earlier clone evidence is historical; exact frozen-candidate rehearsal is pending. |
| 093 | Manual verification evidence | Partial | Consolidated local test, visual, review, bundle-hash, and backup/restore artifacts exist under the ignored output directory. Exact-commit and PR evidence remain pending. |
| 094 | Final no-excuses search | Partial | Obsolete entry points/callers are addressed; final diff validation and dangerous-pattern scans are clean locally. The exact frozen diff sweep remains pending. |
| 095 | Completion matrix | Partial | This matrix now has all 116 rows and PDF vocabulary, but final gate/Oracle statuses and revision are pending. |
| 096 | Final verification report | Partial | Phase-116 verification supersedes the historical report and uses pending placeholders; final verdict awaits its ledger. |
| 097 | Final response requirements | Partial | PR #77 and failed pushed-revision evidence are recorded, but the final candidate SHA, green checks, Oracle verdict, final files/results, and residual-risk handoff remain pending. |
| 098 | Post-completion maintenance plan | Implemented | [`MAINTENANCE_PLAN.md`](MAINTENANCE_PLAN.md) defines change/release/monthly/incident cadence and evidence refresh. |
| 099 | Roadmap and blocked items | Implemented | [`ROADMAP_AND_BLOCKERS.md`](ROADMAP_AND_BLOCKERS.md) names PR #77, the failed `339cfb6` checks, unfrozen remediation, remaining candidate gates, and the four scope exceptions. |
| 100 | Real-provider cleanup and account safety | Not applicable | Real provider account connection/proof is excluded; local provider cleanup, redaction, consent, pricing, credit, and failure controls are implemented. |
| 101 | Support/debug bundle design | Implemented | Metadata-only consent-hashed bundle implementation rejects raw fields/failures and repository/symlink destinations, writes atomically with owner-only permissions, and has CLI/tests. |
| 102 | Data retention and archival policy | Implemented | Dry-run-first retention, legal holds, approved transient classes, bounded page commits, partial-failure/rerun semantics, expired-invitation secret redaction, and OID-verified isolation passed in the expanded 28-case selection against PostgreSQL 16. |
| 103 | Migration from prototype to production | Partial | Obsolete entry/static paths and unsafe overrides are removed. The reviewed working tree passes PostgreSQL boundary and backup/restore proof plus local Compose/E2E; exact-commit CI remains pending. Real deployment proof is excluded. |
| 104 | Operator safety stop and emergency controls | Implemented | AI/external-action/Stripe capability stops re-read state at call boundaries, fail closed on invalid configuration, preserve/recover queued work, and have direct tests/runbook. |
| 105 | User onboarding and first-run wizard | Implemented | Onboarding UI/API, safe outage state, classification, EN/NL content, first-run routing, and focused tests exist; final browser result is tracked under phase 115. |
| 106 | Role-based settings and team permissions | Implemented | Workspace RBAC, private expiring invites, race-safe switching, reviewer queues, revocation cleanup, and no self-review are implemented; independent user result is excluded. |
| 107 | Quality scoring and confidence display | Implemented | Readiness/insight confidence levels, evidence/risk basis, and fallback labelling exist. Founder input cannot self-validate evidence or confidence; only fresh owned `DIRECT`/`BEHAVIORAL` evidence can qualify. Focused and full browser verification pass locally. |
| 108 | Human decision minimization | Implemented | Safe defaults automate deterministic progression/queueing while reserving consent, peer review, manual delivery, and ambiguous outcomes for necessary human decisions. |
| 109 | Exception-based workflow dashboard | Implemented | Dashboard and Action Center surface blockers, failed/partial sources, pending/manual/review/connection states, retry, and truthful next actions. |
| 110 | Safe retries and recovery strategy | Implemented | Bounded retry/backoff, leases/heartbeat/claim fencing, durable retry state, startup recovery, stop resumption, and receipt reconciliation have direct tests. Account deletion requires stored recovery state before dispatch and rejects stale cross-owner completion; focused and full browser verification pass locally. |
| 111 | Ambiguous external action resolution | Implemented | Pending receipts, final-attempt reconciliation, manual-resolution state, callback signatures, duplicate prevention, and no fake delivery success are implemented; real external event proof is excluded. |
| 112 | Versioning and changelog discipline | Implemented | Git history, branch/commit evidence, migrations, schema/versioned bundles, and [`CHANGELOG.md`](../CHANGELOG.md) exist; final release entry follows the frozen commit. |
| 113 | Regression baseline | Partial | Reconciled remote-tip baseline: backend `1,771/66`, frontend `184`, exact PostgreSQL boundary `62`, migration path `1`, exact CI E2E `49 + 4`, prior full E2E/visual `667/2`, deterministic 103-file bundle, and backup/restore pass. Exact immutable-commit totals remain pending. |
| 114 | Maintenance and refactoring review | Partial | Normal, security, UI, migration, CI, test, and documentation review completed with no unresolved merge blocker. Final frozen-diff confirmation remains pending. |
| 115 | Final human-operator readiness test | Partial | Local operator, PostgreSQL, browser, visual, and recovery evidence is green. Clean-clone, owner-approved commit, green PR #77 checks, and the required post-PR Oracle verdict remain pending. |

## Remaining exact-candidate closeout

The remaining `Partial` rows are explicit gates, not vague aspirations:
freeze/review one revision; run final backend/frontend/security/compliance,
affected PostgreSQL, Compose/Playwright, and four-viewport evidence; preserve
the recorded 200,000-row query-plan baseline; refresh the
documentation/no-excuses/graph/clean-clone artifacts; push the final reviewed
revision to PR #77 and obtain green checks; then run the mandatory Oracle
consultation and resolve all non-excluded findings. No older test count or
source presence closes those rows.
