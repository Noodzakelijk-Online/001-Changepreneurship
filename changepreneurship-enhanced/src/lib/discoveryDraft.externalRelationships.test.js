import assert from 'node:assert/strict'
import test from 'node:test'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'

const sourceFields = [
  'scope_and_objective_evidence_links', 'contributions_and_governance_evidence_links',
  'arrangements_and_boundaries_evidence_links', 'dependence_and_responsible_conduct_evidence_links',
  'review_and_transition_evidence_links',
]
const schema = {
  register_type: 'external_relationships',
  sections: [
    { key: 'scope_and_objective', label: 'Scope', fields: [
      { key: 'title', label: 'Title', kind: 'text' },
      { key: 'relationship_type', label: 'Type', kind: 'select', options: [{ value: 'unknown', label: 'Unknown' }, { value: 'research_or_education', label: 'Research or education' }] },
      { key: 'counterparty_context', label: 'Counterparty', kind: 'text' },
      { key: 'relationship_state', label: 'Status', kind: 'select', options: [{ value: 'unknown', label: 'Unknown' }, { value: 'proposed', label: 'Proposed' }] },
      { key: 'agreement_status', label: 'Arrangement', kind: 'select', options: [{ value: 'unknown', label: 'Unknown' }, { value: 'planned', label: 'Planned' }] },
      { key: 'agreement_on', label: 'Arrangement date', kind: 'date' },
    ] },
    { key: 'arrangements_and_boundaries', label: 'Arrangements', fields: [
      { key: 'agreement_observation', label: 'Reported arrangement', kind: 'text' },
      { key: 'alternative_if_no_agreement', label: 'If no agreement is reached, what is your best alternative?', kind: 'text' },
      { key: 'dependency_relation_ids', label: 'Related components', kind: 'component_relation_links' },
      ...sourceFields.map(key => ({ key, label: key, kind: 'scoped_evidence_links' })),
    ] },
  ],
}

test('external relationship schema accepts component connections and scoped source links', () => {
  assert.equal(isDiscoverySchema(schema), true)
  const unsupported = structuredClone(schema)
  unsupported.sections[1].fields.at(-1).kind = 'contract_upload'
  assert.equal(isDiscoverySchema(unsupported), false)
})

test('external relationship drafts preserve dated arrangement observations and source references', () => {
  const basis = 'a'.repeat(64)
  const original = { items: [{ id: 'partner-1', title: 'Regional university', relationship_type: 'research_or_education',
    relationship_state: 'proposed', agreement_status: 'planned', counterparty_context: 'Regional university',
    agreement_observation: 'A collaboration outline is being discussed', agreement_on: '2026-10-10', dependency_relation_ids: [],
    alternative_if_no_agreement: 'Use our existing internal research route.',
    arrangements_and_boundaries_evidence_links: [{ id: 12, basis }] }] }
  const draft = discoveryDraftView(original, schema)
  assert.equal(draft.needsRepair, false)
  assert.equal(draft.items[0].agreement_observation, original.items[0].agreement_observation)
  assert.equal(draft.items[0].alternative_if_no_agreement, original.items[0].alternative_if_no_agreement)
  assert.deepEqual(draft.items[0].arrangements_and_boundaries_evidence_links, [{ id: 12, basis }])
  const updated = updateDiscoveryItem(draft.register, 'partner-1', 'relationship_state', 'active_reported')
  assert.equal(updated.items[0].relationship_state, 'active_reported')
})

test('external relationship draft keeps the plain-language no-agreement alternative', () => {
  const original = { items: [{ id: 'partner-1', title: 'Regional university', alternative_if_no_agreement: 'Use our internal research route.' }] }
  const draft = discoveryDraftView(original, schema)
  assert.equal(draft.needsRepair, false)
  assert.equal(draft.items[0].alternative_if_no_agreement, original.items[0].alternative_if_no_agreement)
})

test('unsupported raw contract fields are flagged and kept recoverable for explicit repair', () => {
  const draft = discoveryDraftView({ items: [{ id: 'partner-1', title: 'Partner', contract_text: 'private terms' }] }, schema)
  assert.equal(draft.needsRepair, true)
  assert.equal(draft.items[0].contract_text, 'private terms')
})
