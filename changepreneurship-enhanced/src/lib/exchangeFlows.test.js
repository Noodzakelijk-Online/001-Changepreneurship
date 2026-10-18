import test from 'node:test'
import assert from 'node:assert/strict'
import { exchangeFlowView, updateExchangeFlow, removeExchangeFlow } from './exchangeFlows.js'

test('missing flows are an empty optional draft and partial rows stay editable', () => {
  assert.deepEqual(exchangeFlowView(undefined), { flows: [], needsRepair: false })
  assert.deepEqual(exchangeFlowView([{ id: 'f' }]), { flows: [{ id: 'f', kind: 'unknown', from_party: '', to_party: '', description: '', condition: '', risk_owner: '' }], needsRepair: false })
})
test('malformed flow containers and unknown or duplicate rows stay preserved and cannot be edited', () => {
  for (const raw of [null, {}, 'legacy', [null], [{ id: 'x', kind: 'payment' }], [{ id: 'x', hidden: 'keep' }], [{ id: 'x', description: null }], [{ id: 'same' }, { id: 'same' }]]) {
    const before = structuredClone(raw)
    assert.equal(exchangeFlowView(raw).needsRepair, true)
    assert.equal(updateExchangeFlow(raw, 'x', 'description', 'Changed'), raw)
    assert.equal(removeExchangeFlow(raw, 'x'), raw)
    assert.deepEqual(raw, before)
  }
})
test('flow updates and explicit removal affect only the selected flow and never mutate the source', () => {
  const raw = [{ id: 'first', kind: 'money', from_party: 'Funder', to_party: 'Provider', description: 'Planned funding' }, { id: 'second', kind: 'resource' }]
  const edited = updateExchangeFlow(raw, 'first', 'condition', 'Approval pending')
  assert.equal(edited[0].condition, 'Approval pending')
  assert.deepEqual(edited[1], raw[1])
  assert.equal(raw[0].condition, undefined)
  assert.deepEqual(removeExchangeFlow(raw, 'first'), [raw[1]])
  assert.equal(updateExchangeFlow(raw, 'first', 'unknown_key', 'No'), raw)
  assert.equal(updateExchangeFlow(raw, 'first', 'kind', 'invalid'), raw)
})
test('flow limits and identity restrictions are fail closed', () => {
  assert.equal(exchangeFlowView(Array.from({ length: 50 }, (_, i) => ({ id: `f-${i}` }))).needsRepair, false)
  assert.equal(exchangeFlowView(Array.from({ length: 51 }, (_, i) => ({ id: `f-${i}` }))).needsRepair, true)
  for (const row of [{ id: '' }, { id: 'has space' }, { id: 'f', description: 'x'.repeat(2001) }, { id: 'f', kind: '' }]) assert.equal(exchangeFlowView([row]).needsRepair, true)
})
