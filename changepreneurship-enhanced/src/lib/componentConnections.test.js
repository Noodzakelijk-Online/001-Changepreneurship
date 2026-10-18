import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { applyConnectionsToAnalysis, connectionDraftFrom, connectionDraftDirty, connectionFailure, connectionPayloadValid, refreshConnectionDraft, writableConnection } from './componentConnections.js'

const relation = { id: 'r1', type: 'depends_on', target_component_id: 'customer_system', rationale: 'The group must be understood first.', review_on: '', reviewed_basis: 'a'.repeat(64), target_title: 'Customers', current_basis: 'a'.repeat(64), status: 'needs_review', issues: ['target_undefined'] }
const preview = { definition: 'The people served', applicability: 'unknown', maturity_level: 'unknown', confidence_level: 'low', current_state: null, desired_state: null, accountable_owner: null }
const payload = (changes = {}) => ({ component_id: 'economic_model', base_version: 3, writable: true,
  relations: [relation], targets: [{ component_id: 'customer_system', title: 'Customers', basis: 'a'.repeat(64), applicability: 'unknown', preview }], incoming: [],
  legacy_count: 0, malformed_count: 0, summary: { total: 1, needs_review: 1, current: 0 }, launch_authorized: false, ...changes })

test('connections response rejects malformed or wrong-owner-surface shapes without clearing a draft', () => {
  assert.equal(connectionPayloadValid(payload(), 'economic_model'), true)
  for (const value of [null, {}, payload({ component_id: 'customer_system' }), payload({ base_version: 0 }),
    payload({ launch_authorized: true }), payload({ relations: [null] }), payload({ relations: [relation, relation] }),
    payload({ relations: [{ ...relation, reviewed_basis: 'broken' }] }), payload({ targets: [{}] }), payload({ incoming: [null] }),
    payload({ relations: [{ ...relation, target_title: null, current_basis: null, issues: {} }] }),
    payload({ writable: 'yes' }), payload({ malformed_count: -1 })]) assert.equal(connectionPayloadValid(value, 'economic_model'), false)
})

test('acknowledgement requires an actual reviewable target snapshot rather than a title-only response', () => {
  for (const bad of [undefined, null, {}, [], { ...preview, current_state: 42 }, { ...preview, definition: '' }]) {
    const data = payload()
    data.targets[0].preview = bad
    assert.equal(connectionPayloadValid(data, 'economic_model'), false)
  }
})

test('writable projection keeps unavailable connections and excludes server-only data', () => {
  const row = { ...relation, target_title: null, current_basis: null, status: 'needs_review', issues: ['target_unavailable'] }
  assert.equal(connectionPayloadValid(payload({ relations: [row], targets: [] }), 'economic_model'), true)
  assert.deepEqual(Object.keys(writableConnection(row)).sort(), ['id', 'rationale', 'review_on', 'reviewed_basis', 'target_component_id', 'type'])
  assert.equal(writableConnection(row).target_component_id, 'customer_system')
})

test('connection drafts are detached and meaningful edits mark dirty', () => {
  const original = payload()
  const draft = connectionDraftFrom(original)
  assert.equal(connectionDraftDirty(draft), false)
  draft.relations[0].rationale = 'Local edit'
  assert.equal(connectionDraftDirty(draft), true)
  assert.equal(original.relations[0].rationale, relation.rationale)
  assert.equal(draft.savedRelations[0].rationale, relation.rationale)
})

test('refreshing targets preserves local relations and original base, detecting source conflicts', () => {
  const draft = connectionDraftFrom(payload())
  draft.relations[0].rationale = 'Unsaved answer'
  const refreshed = refreshConnectionDraft(draft, payload({ base_version: 4, relations: [] }))
  assert.equal(refreshed.baseVersion, 3)
  assert.equal(refreshed.relations[0].rationale, 'Unsaved answer')
  assert.equal(refreshed.stale, true)
  assert.equal(refreshConnectionDraft(refreshed, payload()).stale, true)
})

test('only explicit linked conflicts permit retry and none silently rebase', () => {
  const draft = connectionDraftFrom(payload())
  const linked = connectionFailure(draft, 409, 'linked_evidence')
  assert.equal(linked.stale, false)
  assert.equal(linked.baseVersion, 3)
  assert.deepEqual(linked.relations, draft.relations)
  for (const kind of [undefined, null, 'component', 'other', 'LINKED_EVIDENCE']) {
    assert.equal(connectionFailure(draft, 409, kind).stale, true)
  }
  assert.equal(connectionFailure({ ...draft, stale: true }, 409, 'linked_evidence').stale, true)
  assert.equal(connectionFailure(draft, 500).stale, false)
})

test('saving connections never replaces analysis answers and only advances an exactly matching base', () => {
  const draft = { baseVersion: 3, stale: false, values: { current_state: 'Unsaved situation', accountable_owner: 'Unsaved owner', problem_register: { items: [{ id: 'p', title: 'Unsaved case' }] } }, savedValues: {}, result: { old: true } }
  const component = { state: { version: 4 }, draft_inputs: { current_state: 'Saved situation', accountable_owner: 'Saved owner' } }
  const saved = applyConnectionsToAnalysis(draft, component, 3)
  assert.deepEqual(saved.values, draft.values)
  assert.equal(saved.baseVersion, 4)
  assert.equal(saved.stale, false)
  assert.equal(saved.result, null)
  for (const previous of [draft, { ...draft, stale: true }]) {
    const conflict = applyConnectionsToAnalysis(previous, component, 2)
    assert.equal(conflict.baseVersion, 3)
    assert.equal(conflict.stale, true)
    assert.deepEqual(conflict.values, draft.values)
  }
  assert.equal(applyConnectionsToAnalysis({ ...draft, stale: true }, component, 3).baseVersion, 3)
})

test('a saved relation change keeps the old result only with an explicit review marker', () => {
  const draft = { baseVersion: 3, stale: false, values: {}, savedValues: {}, result: { decision: 'Prior decision' } }
  const component = { state: { version: 4 }, draft_inputs: {},
    last_result: { decision: 'Prior decision' },
    analysis_review: { status: 'needs_review', changed_fields: ['dependencies'] } }
  const saved = applyConnectionsToAnalysis(draft, component, 3)
  assert.deepEqual(saved.result, component.last_result)
  assert.deepEqual(saved.analysisReview, component.analysis_review)
})

test('connections and history use distinct sibling keys so switching components remounts safely', () => {
  const source = readFileSync(new URL('../pages/VentureBuilderPage.jsx', import.meta.url), 'utf8')
  assert.ok(source.includes('VentureComponentConnections key={`connections-${selected.id}`}'))
  assert.equal(source.includes('VentureComponentConnections key={selected.id}'), false)
})
