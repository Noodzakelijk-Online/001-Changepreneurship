import test from 'node:test'
import assert from 'node:assert/strict'
import { goalDraftView } from './goalDraft.js'

test('malformed nested goal fields have a safe display projection without modifying the source', () => {
  const source = { trade_off_rule: {}, goals: [{ id: 'first', title: {}, owner: {}, dependencies: {}, components: 'bad', evidence_links: 'bad' }] }
  const before = structuredClone(source)
  const view = goalDraftView(source)
  assert.equal(view.needsRepair, true)
  assert.equal(view.goals[0].title, '')
  assert.deepEqual(view.goals[0].evidence_links, [])
  assert.deepEqual(view.goals[0].components, [])
  assert.deepEqual(view.goals[0].dependencies, [])
  assert.equal(view.tradeOffRule, '')
  assert.equal(view.rawGoals, source.goals)
  assert.deepEqual(source, before)
})

test('valid goals are preserved, including source versions and unknown string fields', () => {
  const source = { trade_off_rule: 'Safety', goals: [{ id: 'first', title: 'Goal', dependencies: [], components: [], evidence_links: [{ id: 1, basis: 'version' }], custom: 'retained' }] }
  const view = goalDraftView(source)
  assert.equal(view.needsRepair, false)
  assert.deepEqual(view.goals, source.goals)
})

test('missing, invalid and repeated identities cannot crash the editor or mutate original entries', () => {
  assert.equal(goalDraftView(null).needsRepair, false)
  for (const value of ['bad', [], { goals: {} }, { goals: [null, {}, { id: 'a' }, { id: 'a' }] }]) {
    const before = structuredClone(value)
    assert.equal(goalDraftView(value).needsRepair, true)
    assert.deepEqual(value, before)
  }
})
