import test from 'node:test'
import assert from 'node:assert/strict'
import { buildDashboardTelemetryTiles, buildPhasePipelineSlots } from './dashboardTelemetryState.js'

test('buildDashboardTelemetryTiles preserves unknown dashes and surfaces runway and blocker status accurately', () => {
  const unknownTiles = buildDashboardTelemetryTiles({
    progressSummary: null,
    evidenceReview: { total: 0, missing: 0, stale: 0 },
    ventureStateLoaded: false,
    blockers: [],
    runwayData: null,
    enablementHealth: null,
    locale: 'en',
  })
  assert.equal(unknownTiles.length, 4)
  assert.ok(unknownTiles.every(t => t.value === '—'))

  const populated = buildDashboardTelemetryTiles({
    progressSummary: { total: 7, validated: 2, draft: 1, stale: 0, percent: 29 },
    evidenceReview: { total: 3, missing: 2, stale: 1 },
    ventureStateLoaded: true,
    blockers: [{ type: 'HARD_BLOCK', code: 'COFOUNDER_IP_ASSIGNMENT_MISSING' }],
    enablementHealth: {
      runway: {
        effective_months: 7.31,
        safe_experiment_window_months: 4.31,
        provenance_label: 'Ledger-backed (V3)',
      },
    },
    locale: 'nl',
  })

  const byId = Object.fromEntries(populated.map(t => [t.id, t]))
  assert.equal(byId.validated.value, '2/7')
  assert.match(byId.validated.sublabel, /29% · 1 concept/)
  assert.equal(byId.runway.value, '4.3m veilig')
  assert.match(byId.runway.sublabel, /7\.3m eff\. · Ledger-backed \(V3\)/)
  assert.equal(byId.evidence.value, '3')
  assert.equal(byId.safeguards.value, '1')
  assert.match(byId.safeguards.sublabel, /1 harde blokkade/)

  const mergedFromEnablement = buildDashboardTelemetryTiles({
    progressSummary: null,
    ventureStateLoaded: false,
    blockers: [{ type: 'HARD_BLOCK', code: 'COFOUNDER_IP_UNASSIGNED_BLOCK' }],
    enablementHealth: {
      dynamic_blockers: [
        { code: 'COFOUNDER_IP_UNASSIGNED_BLOCK', severity: 4 },
        { code: 'RUNWAY_WATCH', severity: 2 },
      ],
    },
    locale: 'en',
  })
  const mergedById = Object.fromEntries(mergedFromEnablement.map(t => [t.id, t]))
  assert.equal(mergedById.safeguards.value, '2')
  assert.match(mergedById.safeguards.sublabel, /1 Hard Block\(s\) active/)
})

test('buildPhasePipelineSlots maps canonical 7 phases to VALIDATED, DRAFT, ACTIVE, LOCKED statuses', () => {
  const slots = buildPhasePipelineSlots({
    self_discovery: { status: 'VALIDATED_COMPLETE', locked: false },
    idea_discovery: { status: 'DRAFT_COMPLETE', locked: false },
    market_research: { status: 'NOT_STARTED', locked: false },
    business_pillars: { status: 'NOT_STARTED', locked: true },
    product_concept_testing: { status: 'NOT_STARTED', locked: true },
    business_development: { status: 'NOT_STARTED', locked: true },
    business_prototype_testing: { status: 'NOT_STARTED', locked: true },
  }, 'en')

  assert.equal(slots.length, 7)
  assert.equal(slots[0].code, 'P1')
  assert.equal(slots[0].status, 'VALIDATED')
  assert.equal(slots[0].path, '/assessment/self-discovery-assessment')
  assert.equal(slots[1].status, 'DRAFT')
  assert.equal(slots[2].status, 'ACTIVE')
  assert.equal(slots[3].status, 'LOCKED')
})
