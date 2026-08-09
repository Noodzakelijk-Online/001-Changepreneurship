# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

_The accumulated `0.1.0-rc.2` candidate changes are recorded in the dated
preparation ledger below. The date does not claim a tag or release; final
freeze, tag, and release evidence remains out-of-band._

## [0.1.0-rc.2] - 2026-08-08

> Release candidate containing the repository-controlled closeout work built on
> prior baseline `c73e7dd99cbc637279903b442c6bc0fcfbefaad2`. Current local
> evidence is recorded for the accumulated pre-freeze candidate; it is not yet
> a frozen-candidate verdict. The immutable SHA, final independent normal and
> high-risk accumulated-candidate reviews, clean-clone verification, exact-head
> CI, Oracle, exact containing-commit Graphify, tag, and release evidence must
> be recorded out-of-band after freeze/push rather than self-referenced here.

### Added

- **Provider readiness:** Added a credential-safe, network-free readiness
  diagnostic that identifies missing or placeholder provider/model settings,
  pricing prerequisites, and operator-stop state without printing secrets.
- **Release governance:** Added synchronized SemVer metadata, a machine-checked
  changelog contract, a fail-closed aggregate CI status, and a source-controlled
  minimum GitHub branch-protection policy with read-only verification tooling.
- **Stripe financial integrity:** Added durable purchase-adjustment and webhook
  event records, semantic refund/dispute reconciliation, a provider-free legacy
  purchase-identity release gate, and an explicitly confirmed identity-backfill
  procedure.
- **External readiness evidence:** Added provider, deployment, Stripe, and
  independent non-technical-user runbooks, truthful `NOT_PERFORMED` templates,
  and a validator that rejects secrets, placeholders in completed records, and
  incomplete completion contracts. Secret detection covers GitHub `gh[pousr]_`
  and `github_pat_` token bodies from 36 through 255 characters, Slack `xox*`
  and `xapp-*` tokens, compact JWTs, PEM private keys, list-nested strings,
  credential-bearing URLs, and modern provider-key patterns.
- **Browser security regression:** Added a Playwright regression for hostile AI
  insight HTML, covering the sanitizer's explicit element, attribute, and class
  allowlist.
- **PostgreSQL recovery truth:** Hardened the supplemental recovery drill as
  `live_logical_stream` evidence with explicit non-retained-artifact/ACL
  flags, name/OID/token target claiming, reverified drop or quarantine,
  bounded cleanup, and sanitized operator output. Retained-backup recovery
  remains a separate real-artifact gate.

### Changed

- **AI insight safety:** Canonical venture/governance-context construction now
  fails closed with a retryable `AI_CONTEXT_UNAVAILABLE` response before a
  provider request can proceed without that context.
- **Stripe reversals:** Refund and dispute events are reconciled by semantic
  Stripe object identity and idempotent financial adjustments. Reversing
  already-spent purchased credits can produce a visible negative liability
  instead of silently minting or clamping value.
- **Stripe checkout retries:** An ambiguous provider outcome now retains and
  reuses the same durable `CREATING` obligation and stable Stripe idempotency
  key. A second owner/intent lock fence revalidates the obligation immediately
  before provider contact.
- **Migration safety:** The purchase-reversal downgrade now refuses before DDL
  when active- or erased-owner Stripe identity, webhook, refund/dispute,
  reconciliation, adjustment, or reversal evidence exists.
- **Browser CI selection:** Both browser CI entry points now select `@critical`.
  All nine CF-A/B/C/C0/D/E/F/G/H suites remain selected, and strengthened
  action, Value Zone, and export gates bring discovery to 38 critical tests.
- **Disposable PostgreSQL guards:** Runtime and migration gates now require an
  exact confirmation flag and delimited test-database token, and reject every
  URL query or fragment that could reroute a supposedly disposable connection.
- **Recovery cluster boundary:** The live-stream drill now compares PostgreSQL
  16 cluster system identifiers, always requires target-cluster confirmation,
  and allows same-cluster execution only for explicitly confirmed loopback
  disposable tests.

### Fixed

- **Provider configuration:** Startup validation, readiness, and runtime now
  agree on the Groq-only metered path. Unsupported providers, unrelated
  credentials, and explicit blank, padded, or placeholder models fail closed
  without creating a provider client or disclosing configured values.
- **Legacy AI consensus:** The three authenticated consensus/executive-summary
  aliases are now deterministic HTTP `410` retirement tombstones that direct
  callers to `POST /api/ai/insights-report`; configured Groq, Gemini, or
  Mistral keys cannot trigger unmetered provider construction, founder-data
  collection, or credit side effects through those aliases.
- **Legacy Stripe identity:** Settled purchases without durable payment-intent,
  charge, and mode identity now block rollout until the guarded backfill is
  completed and the read-only release gate passes.
- **Critical-flow false passes:** CF-H4/H5 and CF-C0 now fail on missing seeded
  prerequisites; CF-G2 owns its POST/GET round trip and cannot pass by skipping
  a retry in a fresh worker. Value Zone and export gates assert deterministic
  no-evidence and blocked-state preconditions.
- **Canonical onboarding export:** Blocked or malformed VentureState gates now
  produce bounded founder-safe blockers, and can never be labeled externally
  ready because legacy `blockers` fields are absent.
- **Early Stripe reversal audit:** A signed refund can reconcile while a durable
  purchase remains `CREATING`; its adjustment, webhook inbox, and owner audit
  commit atomically and later completion applies the held reversal.
- **Governance snapshots:** Missing or malformed GitHub destructive-control
  objects no longer compare equal to policy values that require `false`.
- **Sanitizer browser loading:** The hostile-output regression now resolves the
  frontend sanitizer module from the actual repository and container
  Playwright working directories.
- **Narrow dashboard actions:** Corrected 375px Export-action clipping so the
  control remains reachable within the dashboard viewport.
- **PostgreSQL migration rehearsal:** Resolved create-all versus Alembic foreign
  key naming drift by locating the constrained columns dynamically before
  downgrade operations. A fresh prior-schema upgrade/downgrade/re-upgrade path
  now completes on PostgreSQL 16.
- **Stripe checkout conflicts:** Incompatible retries, open checkouts, duplicate
  active obligations, and reconciliation-required obligations now return a
  sanitized `CREDIT_CHECKOUT_CONFLICT` response with HTTP `409` before Stripe is
  contacted.
- **Production Stripe configuration:** Padded server keys, webhook secrets, and
  public base URLs, plus blank, placeholder, or malformed webhook secrets, now
  fail closed without echoing configured values.
- **Browser fixture isolation:** State-mutating action-lifecycle tests now use a
  separately seeded founder and token, so the immutable `draft_phase3`
  source-of-truth fixture remains free of direct and behavioral evidence even
  when the complete browser suite runs lifecycle cases first.

### Verification

- Python 3.12 backend: `2,259 passed / 70 skipped / 0 failed` in `599.97s`;
  the latest focused AI/auth/retention/credit selection passed `168`, and
  `pip check` plus the strict dependency audit pass.
- Frontend: `197/197` tests, `0` lint findings, clean production audit, and two
  byte-identical host builds of `103` files / `9,362,755` bytes. The existing
  `508.95 kB` chunk-size warning remains non-blocking.
- Runtime/release: Compose resolves `9` services and the four-service build
  passes; release metadata is `0.1.0-rc.2`; workflow parsing finds `6` jobs; the
  Node CI-monitor suite passes `12` tests. The live governance verifier exits
  `2` because branch protection could not be proven with the available external
  access; the result does not distinguish missing access from configuration.
- Code graph: historical pre-freeze staged-index Graphify 0.9.5 evidence
  recorded `815` manifest entries, `791` files selected for re-extraction,
  `8,752` nodes, `17,332` post-build undirected links, and `538` raw
  communities. The raw JSON had `0` absolute source paths, `0` missing, blank,
  or dangling endpoints, and `0` exact duplicate links. Two resolver self-loops
  remained: `input-otp` and `sonner`. Generated-report community and
  knowledge-gap summaries were excluded because they were internally
  inconsistent. Raw producer-edge collapse is not assessable from the
  persisted simple graph. Exact containing-commit Graphify is intentionally
  out-of-band after freeze/push.
- Browser: historical pre-late-race full `668 passed / 2 conditional skips / 0 failed`;
  historical CI selection `83/83`, standalone compatibility `4/4`, and standalone visual `11/11`;
  the current focused account-deletion race file passes `5/5`,
  and focused responsive QA `5/5`. Visible Chrome DevTools fixture-isolation QA
  exercised `21` scoped controls with `0` product failures; exact-run PNG
  persistence was the only tooling limitation.
- Review boundary: prior scoped reviews remain historical. Final independent
  normal and high-risk reviews of the accumulated candidate are intentionally
  out-of-band after freeze; no whole-candidate review PASS is claimed here.
- External-evidence sanitizer coverage passes `64` focused tests.

Only Phase 081 (an independent non-technical human result) and Phase 115 (the
composite real provider, Stripe, deployment, branch-governance, and accountable
operator proof) remain externally blocked.

## [0.1.0-rc.1] - 2026-08-08

> Prior pushed baseline: `c73e7dd99cbc637279903b442c6bc0fcfbefaad2`.
> The evidence below is point-in-time history and does not verify the current
> `0.1.0-rc.2` candidate.

### Added

- **Privacy and collaboration:** Added owner-scoped workspaces, secure invitation
  acceptance and expiry, role controls, peer-review decisions, and paginated
  collaboration audit events.
- **UI and internationalization:** Added English and Dutch copy and locale
  persistence across onboarding, navigation, assessments, Action Center,
  notifications, AI insights, connected accounts, help, and workspace-team
  surfaces.
- **Compliance and CI:** Added deterministic CycloneDX and SPDX dependency
  inventories, third-party notices, checksums, and an enforced license-policy
  workflow.
- **Retention and support:** Added dry-run-first retention cleanup with bounded
  batches and retention holds, including notification and reminder cleanup and
  expired-invitation secret redaction. Added consent-referenced, metadata-only
  support bundles that must be written outside the repository.
- **Reliability:** Added notification reminders, normalized JSON API error
  envelopes, bounded VOS collection pagination, and Phase 116 browser coverage
  for critical authenticated flows.

### Changed

- **Reliability:** Hardened assessment and deliverable persistence so stale
  completions cannot overwrite newer edits or report unsaved work as saved;
  failed saves remain visible and retryable.
- **Worker and retry safety:** Changed action execution to use atomic claims,
  worker ownership heartbeats, stable idempotency keys, bounded retries,
  database recovery sweeps, and deduplication of repeated proposals.
- **Privacy and collaboration:** Expanded account export and erasure handling
  for owned workspace, connection, evidence, and collaboration records while
  preserving member isolation and transactional rollback on incomplete purge.

### Fixed

- **Worker and retry safety:** Prevented concurrent approval/cancellation races,
  duplicate remote delivery after retry or recovery, and automatic resend when
  delivery outcome is ambiguous; ambiguous deliveries now require an explicit,
  owner-scoped resolution.
- **UI and internationalization:** Corrected locale-sensitive accessibility
  labels, first-run onboarding behavior, save-status feedback, notification
  controls, and truthful retryable connected-account states.
- **Reliability:** Removed stale fixture assumptions and added deterministic
  end-to-end setup for current critical paths.

### Security

- **Privacy and collaboration:** Hardened invitation enumeration resistance,
  token rotation and expiry, append-only audit events, owner authorization, and
  reviewer decision races.
- **Retention and support:** Restricted support bundles to allowlisted
  operational metadata, normalized failure codes, private file permissions,
  and repository-escape checks for direct and symlinked output paths.
