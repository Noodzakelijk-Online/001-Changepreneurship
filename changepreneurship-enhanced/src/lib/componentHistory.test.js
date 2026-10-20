import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { changedHistoryFields, historyRecordFields, historyTimestamp, historyValueFields, isComponentHistory } from './componentHistory.js'

const snapshot = { component_id: 'venture_identity', current_state: 'A', version: 2 }
const entry = { version: 2, event: 'component_composed', at: '2026-09-20T00:00:00+00:00', snapshot }
const report = { component_id: 'venture_identity', current_version: 2, history_limit: 30, omitted_entries: 0, has_earlier_gap: false, entries: [entry] }

test('history contract distinguishes empty recorded history from a failed or malformed read', () => {
  assert.equal(isComponentHistory(report, 'venture_identity'), true)
  assert.equal(isComponentHistory({ ...report, entries: [] }, 'venture_identity'), true)
  for (const value of [null, {}, { ...report, entries: {} }, { ...report, current_version: true },
    { ...report, entries: [entry, entry] }, { ...report, omitted_entries: -1 },
    { ...report, entries: [{ ...entry, snapshot: null }] },
    { ...report, entries: [{ ...entry, version: 3 }] },
    { ...report, entries: [{ ...entry, snapshot: { component_id: 'other' } }] }]) {
    assert.equal(isComponentHistory(value, 'venture_identity'), false)
  }
  assert.equal(isComponentHistory(report, 'other'), false)
})

test('diff compares recorded public values without counting timestamps or key order as change', () => {
  const previous = { ...snapshot, inputs: { b: 2, a: 1 }, outputs: { decision: 'Before' }, actions: ['a', 'b'] }
  const next = { ...previous, version: 3, updated_at: 'today', current_state: 'B', inputs: { a: 1, b: 2 },
    outputs: { decision: 'After' }, actions: ['b', 'a'] }
  assert.deepEqual(changedHistoryFields(next, previous), ['current_state', 'outputs', 'actions'])
  assert.equal(changedHistoryFields(next, null), null)
  assert.deepEqual(changedHistoryFields({ ...previous, brain_context: 'private' }, previous), [])
  assert.deepEqual(changedHistoryFields({ component_id: 'a' }, { component_id: 'a', evidence: ['old'] }), ['evidence'])
})

test('record review excludes metadata and private context while retaining common record sections', () => {
  assert.deepEqual(historyRecordFields({ ...snapshot, evidence: [], brain_context: {}, version_history: [] }),
    [['current_state', 'A'], ['evidence', []]])
  assert.deepEqual(historyValueFields({ id: 42, component_id: 'problem_opportunity', version: 7, created_at: '2026-09-20', brain_context: {}, INTERNAL_METHODS: ['hidden'] }),
    [['id', 42], ['component_id', 'problem_opportunity'], ['version', 7], ['created_at', '2026-09-20']])
})

test('stored confidence is not presented as evidence-rated in either locale', () => {
  const history = readFileSync(new URL('../components/venture/VentureComponentHistory.jsx', import.meta.url), 'utf8')
  const connections = readFileSync(new URL('../components/venture/VentureComponentConnections.jsx', import.meta.url), 'utf8')
  for (const source of [history, connections]) {
    assert.ok(source.includes('Recorded confidence (not evidence-rated)'))
    assert.ok(source.includes('Vastgelegd vertrouwen (niet op basis van bewijs berekend)'))
  }
})

test('timestamp displays known UTC explicitly and does not assume timezone for legacy snapshots', () => {
  assert.equal(historyTimestamp(null, 'en'), null)
  assert.equal(historyTimestamp('bad date', 'en'), null)
  assert.deepEqual(historyTimestamp('2026-09-20T00:15:00', 'nl'), { label: '2026-09-20 00:15:00', hasZone: false })
  assert.equal(historyTimestamp('2026-09-20T00:15:00+02:00', 'en').hasZone, true)
  assert.match(historyTimestamp('2026-09-20T00:15:00+02:00', 'en').label, /19 Sept 2026/)
})
