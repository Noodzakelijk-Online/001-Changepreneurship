# ADR: Preserve legacy entrepreneur-profile data for account export

- Status: Accepted; legacy UI/recommendation engine retired, export compatibility retained
- Date: 2026-10-19
- Related issue: [#39 — Delete or route the dead legacy archetype+score system](https://github.com/Noodzakelijk-Online/001-Changepreneurship/issues/39)

## Context

The old `UserDashboard` page and client-side `calculateArchetype` /
`ENTREPRENEUR_ARCHETYPES` implementation are absent from the current frontend
source. The old backend personalized-recommendation helpers were also
unregistered and unused; they have been removed. `AssessmentContext` remains
active for assessment state and is not the old archetype calculator.

The persisted `entrepreneur_archetype` and `opportunity_score` fields are not
safe to delete as presumed-dead data. The authenticated
`/api/analytics/dashboard/entrepreneur-profile` reader serializes them, and the
dashboard data loader includes that response in the founder-requested account
export. The retired recommendations function was never registered as a route,
and no current founder-facing routing or readiness service consumes these
values. Removing the columns or values without an export/migration plan could
silently discard historical founder data.

## Decision

- The removed `UserDashboard` and archetype-calculation/recommendation engines
  must not be restored or used for phase access, founder routing, venture
  readiness, or recommendations.
- The Venture Operating Matrix and current venture-state services remain the
  product sources for current founder guidance.
- Retain existing archetype/score fields and their existing owner-scoped
  profile serializer for account export. They are historical data, not active
  product guidance. No new product decisions may be based on these values.
- Before deleting the fields or analytics serializer, first preserve existing
  owner data in the supported export/migration path, identify any external API
  consumers, and test that the current founder journey no longer reads them.

## Evidence and remaining work

- No `UserDashboard`, `calculateArchetype`, or `ENTREPRENEUR_ARCHETYPES`
  implementation is present in `changepreneurship-enhanced/src`; the unused,
  unregistered Python recommendation pipeline has been removed.
- The authenticated profile endpoint remains called by
  `hooks/dashboardDataLoader.js`; `UnifiedDashboard.jsx` includes that profile
  object in the user-requested data export.
- `test_legacy_profile_is_exportable_but_recommendation_route_is_absent` proves
  that historical profile values remain exportable while the retired
  recommendation URL stays unavailable. Future retirement of the legacy
  export fields is a separate versioned export-contract decision; the current
  issue's dead UI/scoring-engine scope is complete.
