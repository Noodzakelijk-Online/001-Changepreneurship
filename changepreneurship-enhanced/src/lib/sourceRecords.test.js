import test from 'node:test'
import assert from 'node:assert/strict'
import { isEvidencePage, isEvidenceRecords, isEvidenceLinks } from './sourceRecords.js'
import { readFileSync } from 'node:fs'
const source = { id: 1, basis: 'a'.repeat(64), description: 'Dated report', strength: 'DESK_RESEARCH', condition: 'current', collected_at: '2026-09-20', stale_at: '2099-01-01T00:00:00' }
test('source pages require reviewable fields and bounded unique identities', () => {
  assert.equal(isEvidencePage({ evidence_options: [source], next_evidence_cursor: null }), true)
  for (const override of [{ basis: 'bad' }, { id: -1 }, { id: '1' }, { condition: 'validated' }, { collected_at: '2026-02-30' }, { stale_at: 'bad' }, { description: null }]) assert.equal(isEvidenceRecords([{ ...source, ...override }]), false)
  assert.equal(isEvidenceRecords([source, source]), false)
  assert.equal(isEvidencePage({ evidence_options: [source], next_evidence_cursor: '1' }), false)
  assert.equal(isEvidencePage({ evidence_options: [source] }), false)
})
test('evidence links require exact typed bounded references and cannot contain opaque extra fields', () => {
  const link = { id: 1, basis: 'a'.repeat(64) }
  assert.equal(isEvidenceLinks([link]), true)
  for (const invalid of [null, {}, [link, link], [{ ...link, hidden: 'keep' }], [{ ...link, id: '1' }], [{ ...link, basis: [link.basis] }], Array.from({ length: 21 }, (_, index) => ({ ...link, id: index + 1 }))]) assert.equal(isEvidenceLinks(invalid), false)
})
test('source dates accept actual timestamp variants without reinterpreting calendar dates', () => {
  for (const stale_at of [null, '2099-01-01T00:00:00', '2099-01-01T00:00:00Z', '2099-01-01T00:00:00+00:00', '2099-01-01T00:00:00.123456+02:00']) assert.equal(isEvidenceRecords([{ ...source, stale_at }]), true)
  assert.equal(isEvidenceRecords([{ ...source, strength: 'future' }]), false)
  assert.equal(isEvidenceRecords([{ ...source, collected_at: null, stale_at: null, condition: 'undated' }]), true)
})
test('source pagination cannot loop, repeat or move the bounded cursor backwards', () => {
  const rows = Array.from({ length: 50 }, (_, i) => ({ ...source, id: 100 - i }))
  assert.equal(isEvidencePage({ evidence_options: rows, next_evidence_cursor: 51 }), true)
  assert.equal(isEvidencePage({ evidence_options: rows, next_evidence_cursor: 51 }, 101), true)
  assert.equal(isEvidencePage({ evidence_options: rows, next_evidence_cursor: 51 }, 100), false)
  assert.equal(isEvidencePage({ evidence_options: rows, next_evidence_cursor: 100 }), false)
  assert.equal(isEvidencePage({ evidence_options: rows.slice(0, 2), next_evidence_cursor: 99 }), false)
  assert.equal(isEvidencePage({ evidence_options: [...rows].reverse(), next_evidence_cursor: null }), false)
  assert.equal(isEvidencePage({ evidence_options: [], next_evidence_cursor: 1 }), false)
})
test('source editor locks new choices and acknowledgment after unsafe refresh while preserving old lists', () => {
  const editor = readFileSync(new URL('../components/venture/GoalSources.jsx', import.meta.url), 'utf8')
  assert.ok(editor.includes('isEvidencePage(response.data, reset ? null : cursor)'))
  assert.ok(editor.includes('request.current !== controller'))
  assert.ok(editor.includes('disabled={disabled || loading || !!error ||'))
  assert.ok(editor.includes('disabled={disabled || loading || !!error}'))
  assert.ok(editor.includes("locale = 'en'"))
  assert.equal(editor.includes('setSources([])'), false)
})

test('shared source picker is independent of the goal register module', () => {
  const picker = readFileSync(new URL('../components/venture/GoalSources.jsx', import.meta.url), 'utf8')
  assert.ok(picker.includes("label = 'Goal source records'"))
  assert.equal(picker.includes('VentureGoals'), false)
  const goals = readFileSync(new URL('../components/venture/VentureGoals.jsx', import.meta.url), 'utf8')
  assert.ok(goals.includes("import { GoalSources } from './GoalSources'"))
  assert.equal(goals.includes('export function GoalSources'), false)
  for (const filename of ['EarlyWarningSignalsEditor.jsx', 'StrategyDecisionEditor.jsx']) {
    const source = readFileSync(new URL('../components/venture/' + filename, import.meta.url), 'utf8')
    assert.ok(source.includes("import { GoalSources } from './GoalSources'"))
    assert.equal(source.includes("from './VentureGoals'"), false)
  }
})
