# CEO-spec vs repository audit — 2026-10-19

## Scope

Fresh eight-track source comparison of inspection snapshot
`57dd0104ebf2594ae5b8f3c4d32e5a149bc711b5` against the CEO requirements and
current Business Plan in connected Google Drive, with code, tests, issues, PRs,
branch refs, and hosted CI checked. Independent read-only reviews covered
product/components, readiness/safeguards, finance/billing, actions/consent,
GTM/mentorship, outcomes/documents, architecture/privacy, and release/governance.
This is not production, legal, deployment, provider, or authenticated-founder
acceptance. No database/service or provider account was started or changed.

## Executive result

The repository has a substantial seven-phase platform, 44 venture-component
specifications/persistence contracts, private framework bindings, owner-scoped
records, readiness/evidence gates, prepaid billing, guarded actions, consent
controls, exports, and outcome follow-up foundations. It is not complete
against the CEO/Business Plan and is not production accepted. The Builder was
ignoring backend `next_focus`; this candidate adds a bilingual opt-in next-step
prompt that preserves drafts and does not auto-navigate. Three distinct new
findings were filed: [#117](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/117),
[#118](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/118),
[#119](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/119).

| Track | Evidence and disposition |
|---|---|
| 1. Brain/components/flow | 44 component records and private knowledge bindings exist. The ignored `next_focus` recommendation is now exposed as an opt-in CTA. Existing phase routing and draft preservation remain. |
| 2. Readiness/safeguards | 16 founder labels exist in a classifier, but canonical Phase 1 does not call it; profile/response contains no classified founder type. The separate 30-profile overlay catalogue is complete, but classification is not wired to Phase 1 and is not inferred from free text. The UI exposes 9 score/level pairs versus 22 source macro-dimensions; further scoring is internal/provisional and not calibrated outcome evidence. #60's benchmark maturity tiers are implemented on inspection, with sample-size and privacy caveats below. Market validity/business model have later-phase gates; no canonical Phase 1 bypass was demonstrated. |
| 3. Finance/billing | Prepaid credits and individual Stripe Checkout exist. Institutional pooled budgets, invoices, cohort operations, and privacy-safe usage reporting do not. The financial sheet is a planning model, not actual cash, signed financing, or validated runway. No unsupported prices/commitments added; #64/#68 remain. |
| 4. Actions/consent | Canonical action lifecycle is substantially implemented. Two authenticated legacy MVP POST routes still write policy/outcome records, but the executable API retention manifest explicitly keeps them until canonical policy equivalence and outcome-history visibility are proven. The ADR retires other legacy edit/approve/reject/cancel routes; it does not prove these two prerequisites are met. Filed #117 to track those migration gates; do not tombstone these routes or alter history prematurely. |
| 5. GTM/mentorship | Mentor discovery/ranking exists; provider OAuth, external matching/contact send, and reply/meeting/advice tracking are not connected. Channel attribution/funnel reporting is absent. Business Plan schedules OAuth/channel work for months 6–12, so these are roadmap items, not launch regressions. Related #62/#63/#68. |
| 6. Outcomes/docs/exports | At the 2026-10-19 baseline, longitudinal capture existed but its KPI calculator had no report caller. A later 2026-10-20 update adds an allowlisted, aggregate-only longitudinal endpoint with small-cell suppression; its report-owner list is blank by default and production acceptance remains open. Six audience drafts are temporary UI state and Markdown-only. PDF infrastructure exists; current-head authenticated acceptance remains unverified. Existing #63/#65/#67 remain open for their respective acceptance. The Business Plan §§9.5, 12.2, 15.3–15.4 define Meaningful Action Outcome (MAO) as an approved action executed with verifiable status/response that changes the venture record, and specify an initial target of ≥40% of activated users plus evidence/state-change guardrails. The composite MAO is now computed/reported conservatively; #118 remains open for other-channel, response, production-owner and field acceptance. |
| 7. Architecture/privacy | The 2026-10-20 readiness ADR separates the versioned user-level Phase 1 result from the venture-scoped operational snapshot; no rows are merged or migrated. New MVP code uses `VentureReadinessSnapshot`, retaining the prior import as an alias. The inspection candidate now implements keyed source fingerprints and preserves owner-maintained state during bootstrap; #119 remains open pending review/acceptance. No export/erasure omission was proven. The Venture/VentureRecord split is already tracked; privacy, retention, legal review, and restore drill remain operational gates. |
| 8. Release/governance | PRs #109–112, #114, #116 merged to `inspection`; PR #113 was a main-only deployment wording change. On 2026-10-20 the relevant runtime commit from PR #120 was consolidated onto `inspection` as `3cb4f4c`; the substantive PG18/runtime work was already present, and the port adds the exact Alpine 3.24.2 labels plus README clarification. PR #120 was closed and its source branch deleted after preserving head `c5e22a4` at an archive tag. `main` was not changed. PR #120 Actions failed before any steps ran, so they provide no code-test result. |

## Source interpretation

- Internal frameworks remain behind the Brain; the knowledge catalogue is the
  runtime binding. `VentureArchitectureService.INTERNAL_METHODS` is an unused
  declaration, not proof that frameworks leak to users or that binding is absent.
- The Business Plan's institutional operations and financial targets are not
  shipped capabilities. Y5 revenue/EBITDA and Y3 funding need remain model
  assumptions; no evidence establishes actual cash or secured funding.
- The Business Plan §§9.5, 12.2, 15.3–15.4 define the MAO event and initial
  ≥40%-of-activated-users target. The repository has action/outcome and evidence
  primitives plus simpler activity metrics, but no composite MAO computation
  or report. Activation semantics, trusted evidence provenance/verification,
  and event-to-venture joins still need operational definition. Proposal,
  approval, or unverified self-report alone do not qualify. This is distinct
  from #63.
- Duplicate readiness stores indicate consistency/canonicalization risk, not a
  proven privacy export or deletion failure.

## MAO reporting implementation update — 2026-10-20

The inspection candidate now computes a deliberately conservative,
consent-scoped MAO lower bound and exposes it at the authenticated
`/api/v1/metrics/platform-mao` endpoint. Activation requires explicit owner
approval of a Venture-State-derived action; the currently observed numerator
requires a matching server-recorded SMTP `SENT` event and VOS outreach record.
The report returns aggregate figures only, suppresses cohorts below five, and
fails closed unless a numeric report-owner ID is configured. Unobserved
outcomes remain unknown rather than being counted as failures. Focused local
tests passed (18 tests across MAO reporting, operator diagnostics, action
authorization, and longitudinal metrics); this is not hosted CI or deployment
acceptance.

This closes the initial computation/report-caller gap, but does not complete
the business-plan metric: email-server acceptance does not prove recipient
reading, response, or causality, and manual/other-channel outcomes remain
unobserved. The endpoint has no production owner configured by this change.
Issue #118 remains open for broader operational coverage and acceptance. The
earlier audit snapshot above remains a record of its 2026-10-19 state.

## MAO definition and venture-link hardening — 2026-10-20

The current Google Drive Business Plan's KPI table defines activation as a user
accepting the route and preparing an action; its initial MAO gate is 40% of
activated users. The report now names that source definition and treats a
consented owner-approved, Venture-State-derived prepared action as the measurable
proxy. For the observed numerator, the live SMTP receipt and VOS `SENT` outreach
record must additionally agree on action, owner, and venture, and that venture
must exist and belong to the owner. This prevents a correct action/user pair
with a mismatched or missing venture record from counting. Focused tests cover
the consent, approval, owner, and same-venture join. This narrows the candidate's
claim; it still does not establish recipient response, causality, other-channel
coverage, production configuration, or operational acceptance. Issue #118 stays
open for those gaps.

## Legacy action migration history preservation — 2026-10-20

The bounded, owner-scoped legacy-action backfill now carries every associated
MVP `ActionOutcome` into both canonical `outcome_data` and the preserved legacy
provenance payload. The source fingerprint includes this outcome snapshot, and
the owner history endpoint regression confirms migrated outcomes remain
visible. Invalid or cross-owner/action/venture outcome references fail the
whole batch before writes. Focused migration and migration-contract tests passed
**20 tests** in an isolated Python 3.12 container. No production database was
read or changed. This closes only the code-level outcome-history preservation
gap: #117 still requires production-data reconciliation, equivalent policy for
all open legacy actions, stopping supported legacy writers, and demonstrated
client compatibility before either legacy route can be retired. Production
backfill must not run while legacy outcome or policy writers can race the snapshot.

The inspection candidate now also copies linked `ActionPermissionPolicy` rows
into the owner-visible `legacy_mvp_action.permission_policies` provenance and
includes them in the source fingerprint. Cross-owner/action records, malformed
operation JSON, and invalid policy field shapes fail the complete batch before
any writes. The snapshot is explicitly marked as historical and non-authorizing;
this does **not** satisfy policy equivalence for open legacy actions. The
production backfill gate therefore additionally requires stopping all legacy
policy writers before snapshotting, then proving canonical execution safeguards
are equivalent for every open action. The focused migration and contract suites
passed **25 tests** in an isolated Docker container using in-memory SQLite
fixtures. No production database was read or changed; PostgreSQL backfill and
legacy-writer shutdown remain unverified.

## Longitudinal outcomes report and privacy gate — 2026-10-20

The owner-scoped outcome records and checkpoint scheduler were connected to an
aggregate-only report route at `/api/v1/metrics/platform-longitudinal-outcomes`.
It is restricted to the explicit `LONGITUDINAL_OUTCOME_REPORT_USER_IDS`
allowlist, which is blank by default in the example and Compose configuration.
Activation and prevented-harm report cells are withheld unless every disclosed
group has at least ten owners; source-specific small counts are not returned.
Unknown follow-up remains separately bounded rather than imputed, current
aggregate-impact consent is required, and self-report is not described as
independent verification or causal impact. Regression tests cover fail-closed
owner authorization, small-cell suppression, full-cell formulas, and consent
coverage. This establishes repository implementation only: no production
report owner, consented production cohort, deployment, or field acceptance was
verified. Issue #63 remains open for those gates and remaining KPI definition
review.

## Readiness record boundary update — 2026-10-20

The two readiness models were mapped to their different bounded contexts and
the Phase 1 / venture-operational distinction was recorded in ADR
`ADR-20261020-readiness-record-boundaries.md`. New MVP runtime references use
`VentureReadinessSnapshot`; the old Python import remains an alias. The stored
table retains its existing records and gets three nullable provenance fields;
the legacy readiness API responses are now allowlisted founder summaries. No
existing rows were merged or deleted. The focused model, routing and
authorization suite passed **80 tests** in an isolated container; the
owner-scoped readiness privacy-export regression and model-boundary test passed
separately (**2 tests**). The current candidate adds source-version/freshness
provenance and protects owner-maintained state; `#119` remains open pending
review and acceptance. The checks are local Linux evidence only, not
PostgreSQL, hosted, deployment or operator acceptance.

## Backlog reconciliation — 2026-10-20

Focused source and acceptance-test review confirmed eight previously open issues
are implemented on the inspection candidate:

- **#54:** the agreed 25/20/20/25/10 overperformance verification is scored
  only when all components are present; the approved ≥75 total and ≥60
  external-evidence thresholds are enforced. Routing requires verification for
  apparent high readiness while preserving financial and other safety gates.

- **#52:** readiness communications use the CEO's canonical six-label status
  vocabulary; focused contract tests cover the vocabulary and both message
  paths.
- **#55:** safety guidance and low-score communications expose blocked and
  allowed paths; the focused readiness-message contracts exercise these
  fields, including fail-closed unknown warnings.
- **#59:** all ten deliverable lifecycle statuses are represented in backend
  effective-status handling and dashboard styling; tests cover professional-
  review gating and API effective status.
- **#61:** the nullable venture sector field and reversible Alembic migration,
  25-family taxonomy, validated Phase 2 persistence and required UI selection
  are present. Focused tests cover taxonomy, persistence, validation, and UI.
- **#56:** the issue scope was corrected from eight to ten missing assessments
  (adding Problem–Solution Fit and Evidence Quality). All ten are computed as
  source-labelled, owner-scoped internal assessments when evidence exists;
  missing evidence remains unassessed, provisional coverage can contribute
  only a non-blocking warning, and the Phase 1 response omits internal
  framework/component details. This is component-record coverage, not a
  calibrated venture-quality or success score.
- **#60:** benchmark outputs preserve the existing visibility gate of 10;
  specific cohorts remain Insufficient and disclose no metric below 20, then
  progress through Directional (20–99), Moderate (100–499), and Strong (500+).
  Broad/unknown cohorts with at least 20 cases are labelled General; those
  below 20 remain Insufficient and show no peer metric. These are
  sample-maturity labels, not statistical confidence
  intervals or guarantees of representativeness.
- **#58:** all 30 CEO-named founder profiles have overlay definitions and the
  required status/meaning/route-impact/recommended-action/evidence-basis
  explanation contract. The 20 added profile selections are accepted only as
  explicit structured input; free text is not used to guess a personal type.
  This verifies the overlay catalogue, not integration of founder-type
  classification into canonical Phase 1.

Verification against code at `0197d725fe6ad563a1b1d2b30f9f10efa2b768e6`
(documentation-only commits since the code candidate): **37 backend
tests passed** across readiness-message contracts, deliverable-status
taxonomy, sector taxonomy, Phase 2 persistence, migration-chain inclusion,
canonical sector selection/rejection, and the overperformance formula and
routing gate; **11 frontend tests passed** across readiness labels, deliverable
status, and Phase 2 submission. Some backend suites emitted existing
`datetime.utcnow()` deprecation warnings. These focused regressions support
closing #52, #54, #55, #59, and #61 as completed on inspection; the additional
#56 suite above supports closing #56. They do not establish hosted CI or
production acceptance.

The 2026-10-20 follow-up also reconciled **#53** and **#57**. The compensation
matrix has six added conditional, evidence-backed rules beyond its original two;
all eight rules preserve readiness levels and high-risk blocks, with regression
coverage in `test_phase1_compensation.py`. All five missing stabilization
tracks have task lists and explicit signal-based selection, with service and
route coverage in `test_stabilization_track_expansion.py`. These files are
unchanged since `b3aedb5`, the full backend-suite candidate above; the current
exact-head backend test remains unrun because pytest is unavailable locally and
hosted Actions did not start jobs.

**#51** was also closed after confirming that Phase 1 leaves market validity
and business-model readiness unassessed until current Phase 3/4 artifacts
exist. Authenticated routing then uses owner-scoped persisted validity scores
and structural-coherence decisions, while stale or absent artifacts do not
produce a blocker. The corresponding routing regressions are included in the
same audited backend-suite candidate.

Tickets **#64** and **#68** were subsequently closed against source and test
coverage: Phase 4 uses structured inputs for explicitly qualified financial
projections and typed risks that appear in the venture profile, while the five
CEO record types are represented by distinct records/history with append-only
guards where required. Their relevant implementation/test files are unchanged
since `b3aedb5`. #68's scoped completion does not resolve the separate
readiness-store ownership decision in #119.

**#21** was closed after reconfirming the tracked first changelog, Conventional
Commit guidance, pinned Release Please configuration and metadata tests. The
workflow prepares a draft release PR only when its token is configured; no tag
or public release is claimed.

Two older backlog entries were also reconciled to current policy. **#14** was
closed as superseded because its proposed `develop` branch conflicts with the
owner-selected `inspection` → Nicolai-controlled `main` workflow; this does not
claim that GitHub enforces branch protection. **#41** was closed as not planned
for non-LLM token charges: consensus is retired, phase summaries are deterministic,
and mentor drafts are template-based. The live generative insights path remains
metered; charging external actions would require a separately approved cost
policy.

For **#56**, verification on code at
`8b175344df91788ab02d6f206601b0e72ba4ad93` additionally passed **19 focused
backend tests** covering all component-mapped dimensions, Evidence Quality,
composite behavior, Phase 1 persistence/privacy, and migration round-trip, plus
**2 frontend tests** confirming founder-friendly labels and that unknown
internal keys are not exposed. Existing `datetime.utcnow()` deprecation
warnings remain in the backend tests.

For **#60**, verification on code at
`0f53c352cb682adffcbb5724d35555b6c8f49020` passed **14 focused backend tests**
covering threshold boundaries, preservation of the minimum-sample visibility
gate, safe omission of peer metrics below 20, message labels, sector cohort
separation, and consent-gated contribution.

For **#58**, verification on code at
`46b26202266d47dd6007893c359d7db09c222d0b` passed **8 focused backend tests**
covering all 30 catalog entries and explanation fields, all 20 explicit
selection keys, free-text non-inference, and preservation of phase-skip policy.

## Candidate verification and limits

- Frontend focused recommendation tests: **17 passed**. The full frontend
  suite was rerun on the current inspection candidate: **698 passed**; lint
  passed; production build succeeded with the existing large-chunk warning.
  Generated `dist/` files were restored and excluded.
- Browser inspection reached the public landing page; the authenticated Builder
  route redirected to auth because no authenticated backend session was
  available. No authenticated UI acceptance is claimed.
- Backend tests ran in an isolated Python 3.12 virtual environment
  against `b3aedb5` (corrected analytics-test candidate), using the repository test requirements and in-memory
  SQLite fixtures; no database or Compose stack was started. Targeted API
  retention, policy, migration-contract, action-state, and execution-policy
  tests passed (**70 passed**). The first full backend run found a brittle
  analytics test expecting four token checks although all three analytics
  route handlers are authenticated. The test now discovers route handlers
  and checks each for session verification. The full backend suite passed:
  **6,274 passed, 75 skipped, 42 subtests passed**. The subsequent `3cb4f4c`
  commit only changes the pinned Alpine patch label and README wording; its
  focused compliance/deployment/dependency tests passed (**52 passed**) and
  `docker compose config --quiet` passed with validation-only environment
  values. No Docker image build, database, or Compose stack was started. The
  development-key warning is expected in the test environment, not a
  production-secret check.
- A privacy regression test now explicitly covers owner-scoped export of MVP
  readiness rows, including dimension evidence and exclusion of another user's
  row. The test file passes Python syntax compilation, but pytest is not
  installed in this local runtime, so this new test has not run here. On exact
  head `f3e75dc`, all GitHub Actions jobs failed before any job steps ran; this
  is not a test result. No billing setting was changed; hosted CI is unavailable.
- Issues #1, #16, #19, #48, #62, #63, #65, #67 and #117–#119 remain open for their own
  implementation/acceptance. Issues #52/#54/#55/#56/#59/#61 are verified
  complete by the 2026-10-20 focused regressions above. Issues #51/#53/#57/
  #64/#68, #21, #14 and #41 were reconciled on 2026-10-20 against the unchanged
  files in the full-suite candidate or tracked release configuration. Backend exact-head
  regression,
  migrations/restore rehearsal, deployment, provider/Stripe, privacy/legal, and
  authenticated-founder acceptance remain unverified or outstanding.

## Branch evidence

At the current audit update, `origin/inspection` is
`f3e75dce1ed037ff1999ec7daff60b5937b7ce76`; `origin/main` remains at
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`.
PR #120 is closed and its original source head is preserved by
`archive/consolidation-20261020/codex-main-runtime-db-current-stable-20261019`.
Remote branch cleanup leaves only `inspection` and `main`. PRs #109–#112 are
merged into `inspection`; #109–#111 are squash commits, while #112 is a regular
two-parent merge commit. Promotion to `main` remains a separate
co-founder-controlled step. The PostgreSQL restore rehearsal, Docker image
build, and deployed acceptance remain unverified.

## Branch consolidation refresh — 2026-10-20

After PR #121, the verified remote heads are exactly `inspection` at
`07f060d298b7c09bbf9067d35ae147a4676f5b91` and `main` at
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. No pull requests are open. PR #121
was squash-merged to `inspection` after its only remaining change was reviewed
as deployment documentation; its original community-health and AGPL files were
already represented there in stronger forms. PR #120 remains closed unmerged,
and its original head is still recoverable from the archive tag. The approved
runtime work is present on inspection; the separate dirty Python 3.15
experiment was preserved locally and not promoted because it conflicts with
the supported binary-only Python 3.12 runtime.

PR #121's hosted workflows created jobs but recorded zero steps and returned
no logs. Those checks are unavailable test evidence, not code failures or
passes. The documentation-only PR diff passed local `git diff --check`. The
repository remains in progress and `main` was not modified.

## Readiness provenance and founder-facing boundary — 2026-10-20

The inspection candidate now records a keyed fingerprint of the source
assessment on the operational readiness snapshot without retaining raw answer
text. Re-bootstrap records the latest observed fingerprint but only refreshes
adapter-owned snapshots when the assessment changes; owner-maintained and
legacy snapshots are preserved. Migration `readiness_snapshot_provenance`
backfills existing rows as owner-maintained and is chained after
`component_identity`. Legacy readiness endpoints return allowlisted founder
summaries rather than raw scores, evidence notes, gate state, or rule-engine
diagnostics. The focused candidate suite passed **74 tests** across provenance,
readiness authorization, privacy, model boundaries, migration head, and release
guards. The interrupted full backend run is not counted as evidence. Hosted CI,
PostgreSQL migration/restore, and production/owner acceptance remain
unverified.

Before push, the remote inspection head is
`6eef72b81a2f0f2c12ecc71aaf17867d53743e48`; `main` remains
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. Open PRs #122–#126 are dependency
updates targeting `main`, intentionally separate from this inspection change.
Issue #119 remains open pending review and acceptance.

## Dependency branch consolidation — 2026-10-20

Dependabot PRs #122–#125 contain only dependency pins plus deployment-target
wording already represented on inspection. Their pins (cffi 2.1.1, tzdata
2026.5 for Windows, Flask-Limiter 4.1.1, and Groq 1.7.0) are incorporated in
the candidate; PR #126's psycopg2 2.9.13 is already present and is redundant.
The Python 3.12 universal constraints were regenerated from both requirement
files. A wheel-only install succeeded. The broad dependency-sensitive local
suite had **350 passed** before regeneration and **385 passed** against the
regenerated lock; seven deployment-config checks require Docker, Node, or Git
executables absent from the app-runtime test container. The exact Dockerfile
`app-runtime` target then built successfully on Python 3.12.15, and an offline
import smoke loaded the runtime; the temporary image was removed. GitHub Actions
jobs fail before any step and have no logs. PRs #122–#126 are closed, their
source heads are preserved as remote archive tags, and their branches are
deleted. Remote branch inventory now contains only `inspection` and `main`,
with no PRs open. This local evidence does not substitute for hosted CI,
PostgreSQL restore, or production acceptance. `main` remains separate and
unchanged.

## Prior follow-up verification — 2026-10-20

At inspection commit `a3e5b970fe9e9d51f95eb987c3b0213c8df79f5e`, the PDF
export coverage gap is closed in code. A new regression test exercises the
authenticated PDF route for all seven phase deliverable models and passes in
the isolated SQLite suite (**9 passed** in
`tests/test_deliverable_pdf_export.py`). An additional in-memory route smoke
used the current backend source mounted read-only inside the pre-existing
`changepreneurship-backend:pdf-export-check` container, with network disabled
and automatic container removal. All seven phase endpoints returned non-empty
PDF attachments with a `%PDF-1.7` header. No Docker image was built or retained.

The smoke-test image is dated 2026-10-16 and reports Python 3.12.13; the current
Dockerfile pins Python 3.12.15. Therefore the all-phase route/render behavior is
verified against the current source and a production-like Linux runtime, but an
image built from the exact current Dockerfile, hosted Actions, PostgreSQL,
deployment and production acceptance are still unverified. The live branch
inventory after the test commit is `inspection` plus `main`; `main` remains at
`693a1cd64bcd1a239bdbb655fac19c81fa63fbc8` and was not modified.
