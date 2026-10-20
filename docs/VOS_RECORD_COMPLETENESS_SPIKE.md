# VOS record completeness spike

## Source and current-state check

The CEO source lists 19 domain record types in `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt` under “Core record types.” The open issue #68 describes five as missing, but two already have canonical model owners:

| CEO concept | Existing canonical source | Decision |
|---|---|---|
| Founder Record | Versioned `FounderReadinessProfile` | Do not mirror founder dimensions into another table. |
| Venture Record | `VentureRecord` | Keep the venture identity and lifecycle here. |
| Idea Record | Mutable current projection in `VentureRecord`; immutable revision history in `IdeaRecord` | Keep one current venture projection, while appending source-labelled snapshots for material changes so the Brain can connect prior reasoning without exposing framework mechanics. |
| Automation Job Record | Canonical `UserAction` plus append-only `AutomationJobRecord` lifecycle events | Keep `UserAction` as the only approval/execution authority; record lifecycle events in a minimal projection that never copies action payloads or free-text audit data. |
| Financial Record | `FinancialRecord`; separate from Phase 4 projections and platform `CreditLedgerEntry` | Record source and actual/observed/planning basis explicitly; preserve corrections as append-only successors. |
| Opportunity Record | Previously absent | Implemented as an owner-scoped pipeline distinct from contacts and outreach. |

The remaining VOS families (assumptions, evidence, contacts, relationships, outreach, tasks, documents, risks, decisions, metrics, integrations, approvals, and versions) already have structured records. Therefore the “12 of 19” count is not an accurate description of domain coverage: multiple CEO concepts are represented by canonical models outside the original VOS set.

## FinancialRecord implementation

`FinancialRecord` now provides an owner- and venture-scoped source record for
`COST`, `REVENUE`, `RUNWAY`, `BUDGET`, `FUNDING_NEED`, `SPENDING_LIMIT`, and
`CASH_OBSERVATION`. Each record labels its basis as `ACTUAL`, `OBSERVED`,
`FORECAST`, `BUDGET`, or `TARGET`, and carries a required period start, an
optional period end, source label, and optional source note/evidence/version.
Runway is stored in months; other
amounts require a currency. Corrections append a successor rather than
rewriting the prior amount, and a record may have only one direct correction.

This is not the platform's prepaid-credit ledger, Phase 4's structured
projection, or an accounting system. No amount is inferred from narrative
answers or automatically promoted from forecast to actual; the basis is a
source-labelled assertion, not independent verification. The VOS summary
reports record counts by kind and basis; it deliberately does not add amounts
across currencies or evidence bases.

The model, migration, authenticated list/create endpoints, correction rules,
owner checks, and summary registration are implemented locally. An authenticated
frontend page now presents source labels, basis, period, currency/runway,
venture scope, pagination, and correction lineage; it deliberately does not add
values across currencies or combine actuals with forecasts. Backend and frontend
contract tests cover the local behavior. No production database was inspected
or migrated, no PostgreSQL rehearsal was completed, and no authenticated
live-user acceptance was performed.

## IdeaRecord implementation

`IdeaRecord` stores immutable, SHA-256-fingerprinted snapshots of the current
idea fields. Snapshots are appended from new-venture creation, Phase 2
assessment persistence, and founder edits; unchanged projections are deduped.
The owner-scoped, paged GET endpoint is for authenticated internal audit and
support use. The VOS summary exposes only count/latest-version metadata. The
Alembic migration installs PostgreSQL update/delete/truncate guards, while
account erasure is the explicit owner-scoped deletion exception. SQLite
migration, source-label/deduplication, owner-boundary, append-only, venture
creation, and account-erasure tests pass locally. No production migration or
PostgreSQL trigger rehearsal has been performed.

## AutomationJobRecord implementation

`AutomationJobRecord` stores one minimal append-only event for each canonical
action creation or appended audit-trail transition. It records the owning user,
action ID, sequence, event/status, actor label, source label, and timestamp; it
does not copy action payloads, message bodies, or free-text event data. The
database enforces append-only event rows, and action database triggers generate
rows even for bulk updates. The source JSON audit trail remains redaction-capable
for reviewer account erasure; job-record actor labels are normalized so they
never contain user IDs.
Existing history is backfilled from prior audit entries with a clearly labelled
migration baseline; no missing historical transitions are invented. The
owner-scoped paged read route and VOS count/status summary remain internal to
the authenticated product. SQLite trigger, backfill, owner-boundary,
immutability, privacy-erasure, migration, and API-contract tests pass locally.
PostgreSQL trigger rehearsal and production migration remain unverified.

## Opportunity behavior now present locally

- Authenticated, owner-scoped list and create endpoints at `/api/v1/vos/opportunities`.
- Pipeline stages `DISCOVERED`, `QUALIFIED`, `ENGAGED`, `COMMITTED`, `WON`, `LOST`, and `PAUSED`.
- Optional same-owner contact link, bounded description, optional non-negative value/currency, and expected decision date.
- Stage updates append to `OpportunityStageRecord`; the history endpoint is owner-scoped and paginated. No public mutation or deletion path is provided for history.
- VOS summary and operational coverage report the opportunity family; a migration adds both tables and indexes.

## Remaining decisions and acceptance

The domain coverage mapping is implemented locally without duplicating
canonical data: Founder remains the versioned `FounderReadinessProfile`, Idea
has immutable revision history beside its current venture projection, and
`UserAction` remains the only automation approval/execution authority with
`AutomationJobRecord` lifecycle events. The distinct financial record model
(per Robert's approval) and Opportunity pipeline have focused coverage. The
local code now represents the issue's five domain concepts without duplicating
founder/action payloads. Issue #68 remains open for production/PostgreSQL
rehearsal and hosted/authenticated acceptance. A safety fix marks an audience draft stale
and disables its Markdown export when a recorded source is missing, stale, or
has a different type/version after reload. This is a projection freshness
guard, not persistence/version history for audience drafts.

Focused local verification on 2026-10-18: backend financial-record,
opportunity, longitudinal outcome model, and KPI tests passed (32); frontend
suite passed (263); ESLint passed; production Vite build passed with the known
large-main-chunk warning. These checks do not prove PostgreSQL trigger/FK
behavior, hosted CI, migration rehearsal, deployment, or authenticated founder
acceptance. Those remain open release gates; issue #68 must not be closed as
complete yet, both because its literal record-type interpretation needs
resolution and because the release gates remain open.
