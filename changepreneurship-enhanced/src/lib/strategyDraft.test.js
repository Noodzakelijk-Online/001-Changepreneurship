import test from 'node:test'
import assert from 'node:assert/strict'
import { strategyRowsView, updateStrategyRow, removeStrategyRow, strategySelectionView, strategyEvidenceCount } from './strategyDraft.js'

test('optional options and conditions stay unselected partial drafts without inherited evidence', () => {
  assert.deepEqual(strategyRowsView(undefined, 'options'), { items: [], needsRepair: false })
  assert.deepEqual(strategyRowsView([{ id: 'partial' }], 'options').items[0].evidence_links, [])
  const condition = strategyRowsView([{ id: 'partial' }], 'conditions').items[0]
  assert.equal(condition.intended_decision, 'unknown')
  assert.equal(condition.reported_state, 'unknown')
  assert.deepEqual(strategySelectionView('', [{ id: 'one' }]), { selectedId: '', unavailable: false, needsRepair: false })
})
test('corrupt strategy rows and nested source data remain intact and refuse unsafe edits', () => {
  for (const kind of ['options', 'conditions']) for (const raw of [null, {}, 'legacy', [null], [{ id: 'same' }, { id: 'same' }], [{ id: 'one', unknown: 'keep' }], [{ id: 'one', title: null }], [{ id: 'one', evidence_links: null }], [{ id: 'one', evidence_links: [{ id: 1, basis: 'old' }] }]]) {
    assert.equal(strategyRowsView(raw, kind).needsRepair, true)
    assert.equal(updateStrategyRow(raw, 'one', 'title', 'Edited', kind), raw)
    assert.equal(removeStrategyRow(raw, 'one', kind), raw)
  }
})
test('option removal cannot silently change the explicit selection and unavailable IDs remain visible', () => {
  const rows = [{ id: 'one', title: 'First' }, { id: 'two', title: 'Second' }]
  assert.equal(removeStrategyRow(rows, 'one', 'options', 'one'), rows)
  assert.deepEqual(removeStrategyRow(rows, 'one', 'options', ''), [rows[1]])
  assert.deepEqual(strategySelectionView('missing', rows), { selectedId: 'missing', unavailable: true, needsRepair: false })
  assert.equal(strategySelectionView(null, rows).needsRepair, true)
  assert.equal(strategySelectionView('one', [{ id: 'one' }, { id: 'one' }]).needsRepair, true)
})
test('condition dates remain editable strings and row edits preserve other partial records', () => {
  const rows = [{ id: 'one' }, { id: 'two', source: 'Unfinished' }]
  const edited = updateStrategyRow(rows, 'one', 'observed_on', '2026-02-30', 'conditions')
  assert.equal(edited[0].observed_on, '2026-02-30')
  assert.equal(strategyRowsView(edited, 'conditions').needsRepair, false)
  assert.deepEqual(edited[1], rows[1])
  assert.equal(updateStrategyRow(rows, 'one', 'reported_state', 'approved', 'conditions'), rows)
  assert.equal(rows[0].observed_on, undefined)
})
test('strategy evidence limits count occurrences across account, options and conditions without deduplication', () => {
  const link = { id: 1, basis: 'a'.repeat(64) }
  const register = { items: [{ evidence_links: [link], decision_options: [{ evidence_links: [link] }], decision_conditions: [{ evidence_links: [link] }] }, { evidence_links: [link] }] }
  assert.equal(strategyEvidenceCount(register), 4)
})
