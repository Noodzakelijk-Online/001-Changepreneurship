# ADR: Preserve legacy entrepreneur-profile data for account export

- Status: Accepted; legacy UI/scoring removal verified, profile-data retirement pending
- Date: 2026-10-19
- Related issue: [#39 — Delete or route the dead legacy archetype+score system](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/39)

## Context

The old `UserDashboard` page and client-side `calculateArchetype` /
`ENTREPRENEUR_ARCHETYPES` implementation are absent from the current frontend
source. `AssessmentContext` remains active for assessment state and is not the
old archetype calculator.

The persisted `entrepreneur_archetype` and `opportunity_score` fields are not
safe to delete as presumed-dead data. The authenticated
`/api/analytics/dashboard/entrepreneur-profile` reader still serializes them,
and the dashboard data loader includes that response in the account data
export. Removing the columns or values without an export/migration plan could
silently discard historical founder data.

## Decision

- The removed `UserDashboard` and client archetype-calculation engine must not
  be restored or used for phase access, founder routing, venture readiness, or
  recommendations.
- The Venture Operating Matrix and current venture-state services remain the
  product sources for current founder guidance.
- Retain existing archetype/score fields as legacy, read-only account-export
  data until the export contract is versioned and its consumers are retired or
  migrated. No new product decisions may be based on these values.
- Before deleting the fields or analytics serializer, first preserve existing
  owner data in the supported export/migration path, identify any external API
  consumers, and test that the current founder journey no longer reads them.

## Evidence and remaining work

- No `UserDashboard`, `calculateArchetype`, or `ENTREPRENEUR_ARCHETYPES`
  implementation is present in `changepreneurship-enhanced/src`.
- The authenticated profile endpoint remains called by
  `hooks/dashboardDataLoader.js`; `UnifiedDashboard.jsx` includes that profile
  object in the user-requested data export.
- This decision prevents data loss; it does not claim that the legacy profile
  endpoint or fields have been fully retired. Keep issue #39 open until the
  export/API boundary is intentionally replaced or formally retained as a
  compatibility contract.
