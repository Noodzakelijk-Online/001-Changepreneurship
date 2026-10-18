import assert from 'node:assert/strict'
import test from 'node:test'
import {
  READINESS_STATUS_LABELS,
  READINESS_STATUS_LEGEND,
  readinessStatusLabel,
} from './readinessStatus.js'

test('all readiness surfaces share the six CEO status labels in numeric order', () => {
  assert.deepEqual(READINESS_STATUS_LABELS, [
    'Strong', 'Adequate', 'Watch', 'Soft Block', 'Hard Block', 'Hard Stop',
  ])
  assert.deepEqual(READINESS_STATUS_LABELS.map((_, level) => readinessStatusLabel(level)), READINESS_STATUS_LABELS)
})

test('Founder Operating Matrix legend uses the canonical zero-based labels and all six states', () => {
  assert.deepEqual(
    READINESS_STATUS_LEGEND.map(({ level, label }) => ({ level, label })),
    READINESS_STATUS_LABELS.map((label, level) => ({ level, label })),
  )
  assert.ok(READINESS_STATUS_LEGEND.every(({ className }) => className.length > 0))
})

test('invalid readiness levels render as unknown instead of a mismatched legacy label', () => {
  for (const level of [null, undefined, -1, 6, 2.5, '4']) {
    assert.equal(readinessStatusLabel(level), 'Unknown')
  }
})
