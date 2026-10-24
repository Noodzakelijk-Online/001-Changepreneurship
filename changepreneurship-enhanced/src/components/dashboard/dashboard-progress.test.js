import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { getDashboardProgressSummary } from './dashboardProgress.js'

const summary = { total: 7, validated_complete_count: 2, draft_complete_count: 3, stale_count: 1 }

test('only canonical validated phases contribute to progress, with drafts and stale phases separate', () => {
  assert.deepEqual(getDashboardProgressSummary(summary, true), { total: 7, validated: 2, draft: 3, stale: 1, percent: 29 })
  assert.deepEqual(getDashboardProgressSummary({ ...summary, validated_complete_count: 0 }, true), { total: 7, validated: 0, draft: 3, stale: 1, percent: 0 })
})

test('missing, unloaded, contradictory and malformed progress stays unknown instead of inventing zero or completion', () => {
  assert.equal(getDashboardProgressSummary(summary, false), null)
  for (const value of [undefined, {}, { completed_phases: 7, overall_progress: 100 }, { ...summary, total: 8 }, { ...summary, stale_count: 3 }]) {
    assert.equal(getDashboardProgressSummary(value, true), null)
  }
  for (const field of ['validated_complete_count', 'draft_complete_count', 'stale_count']) {
    for (const value of [null, undefined, '2', true, -1, 8, 0.5, NaN, Infinity]) {
      assert.equal(getDashboardProgressSummary({ ...summary, [field]: value }, true), null, `${field}: ${value}`)
    }
  }
})

test('the live dashboard exposes verified progress and evidence, not just the legacy fallback', () => {
  const source = readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')
  const liveDashboard = source.slice(source.indexOf('if (hasData) return'), source.indexOf('if (!loading && !hasData'))
  assert.match(liveDashboard, /data-testid="validated-phase-count"/)
  assert.match(liveDashboard, /data-testid="evidence-review-count"/)
  assert.match(liveDashboard, /progressSummary\.draft/)
  assert.match(liveDashboard, /JourneyRoadmap/)
  assert.match(liveDashboard, /\/evidence-ledger/)
  assert.doesNotMatch(source, /metrics\?\.completed_phases|metrics\?\.overall_progress/)
})
