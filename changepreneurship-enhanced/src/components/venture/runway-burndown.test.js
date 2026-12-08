import test from 'node:test'
import assert from 'node:assert/strict'
import { computeRunwayBurndown } from './runwayBurndownState.js'

test('computeRunwayBurndown returns unavailable cleanly when effectiveMonths is missing', () => {
  const empty = computeRunwayBurndown({ effectiveMonths: null })
  assert.equal(empty.available, false)
  assert.deepEqual(empty.points, [])
  assert.equal(empty.projectedStatus, 'Unknown')
})

test('computeRunwayBurndown models 12-month burn-down and parachute vs hard-block thresholds', () => {
  const baseline = computeRunwayBurndown({
    effectiveMonths: 7.3,
    reemploymentMonths: 3,
    incomeStable: false,
    burnOffsetMonths: 0,
  })
  assert.equal(baseline.available, true)
  assert.equal(baseline.points.length, 13)
  assert.equal(baseline.points[0].remaining, 7.3)
  assert.equal(baseline.points[7].remaining, 0.3)
  assert.equal(baseline.points[8].remaining, 0)
  assert.equal(baseline.projectedEffective, 7.3)
  assert.equal(baseline.projectedSafeWindow, 4.3)
  assert.equal(baseline.projectedStatus, 'Adequate')
  assert.equal(baseline.monthsUntilSoftBlock, 3.3)
  assert.equal(baseline.monthsUntilHardBlock, 6.3)

  const softBlocked = computeRunwayBurndown({
    effectiveMonths: 7.3,
    reemploymentMonths: 3,
    incomeStable: false,
    burnOffsetMonths: 4,
  })
  assert.equal(softBlocked.projectedEffective, 3.3)
  assert.equal(softBlocked.projectedSafeWindow, 0.3)
  assert.equal(softBlocked.projectedStatus, 'Soft Block')

  const hardBlocked = computeRunwayBurndown({
    effectiveMonths: 7.3,
    reemploymentMonths: 3,
    incomeStable: false,
    burnOffsetMonths: 7,
  })
  assert.equal(hardBlocked.projectedEffective, 0.3)
  assert.equal(hardBlocked.projectedStatus, 'Hard Block')

  const stable = computeRunwayBurndown({
    effectiveMonths: 8,
    reemploymentMonths: 3,
    incomeStable: true,
    burnOffsetMonths: 2,
  })
  assert.equal(stable.reemploymentMonths, 0)
  assert.equal(stable.projectedSafeWindow, 6)
  assert.equal(stable.projectedStatus, 'Strong')
  assert.equal(stable.monthsUntilSoftBlock, null)
})
