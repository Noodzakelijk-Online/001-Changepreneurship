import assert from 'node:assert/strict'
import test from 'node:test'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'

const evidenceFields = [
  'scope_and_principles_evidence_links', 'authority_and_decisions_evidence_links',
  'oversight_and_accountability_evidence_links', 'decision_record_evidence_links',
  'implementation_observation_evidence_links', 'review_and_learning_evidence_links',
]
const schema = {
  register_type: 'governance_decisions',
  sections: [
    { key: 'decision_record', label: 'A decision record', fields: [
      { key: 'title', label: 'Title', kind: 'text' },
      { key: 'decision_status', label: 'Reported state', kind: 'select', options: [
        { value: 'unknown', label: 'Unknown' }, { value: 'made_reported', label: 'Reported made' },
      ] },
      { key: 'decision_record_observation', label: 'Decision report', kind: 'text' },
      { key: 'dependency_relation_ids', label: 'Related components', kind: 'component_relation_links' },
      ...evidenceFields.map(key => ({ key, label: key, kind: 'scoped_evidence_links' })),
    ] },
    { key: 'implementation_observation', label: 'Implementation observations', fields: [
      { key: 'implementation_observation', label: 'Observed implementation', kind: 'text' },
      { key: 'implementation_observation_on', label: 'Observation date', kind: 'date' },
    ] },
  ],
}

test('governance discovery accepts only explicit source links and component relations', () => {
  assert.equal(isDiscoverySchema(schema), true)
  const unsupported = structuredClone(schema)
  unsupported.sections[0].fields.at(-1).key = 'personal_profile_evidence_links'
  assert.equal(isDiscoverySchema(unsupported), false)
  const wrongKind = structuredClone(schema)
  wrongKind.sections[0].fields[2].kind = 'freeform_relations'
  assert.equal(isDiscoverySchema(wrongKind), false)
})

test('governance drafts retain dated implementation reports and each scoped source group', () => {
  const basis = 'a'.repeat(64)
  const original = { items: [{ id: 'decision-1', title: 'Pilot decision', decision_status: 'made_reported',
    decision_record_observation: 'A limited pilot was reported', implementation_observation: 'Pilot began',
    implementation_observation_on: '2026-10-10', dependency_relation_ids: ['component-1'],
    decision_record_evidence_links: [{ id: 12, basis }] }] }
  const draft = discoveryDraftView(original, schema)
  assert.equal(draft.needsRepair, false)
  assert.equal(draft.items[0].implementation_observation, 'Pilot began')
  assert.deepEqual(draft.items[0].decision_record_evidence_links, [{ id: 12, basis }])
  assert.deepEqual(updateDiscoveryItem(draft.register, 'decision-1', 'decision_status', 'proposed').items[0].dependency_relation_ids, ['component-1'])
})

test('unrecognized authority or privacy fields remain recoverable and block silent rewrite', () => {
  const draft = discoveryDraftView({ items: [{ id: 'decision-1', personal_profile: 'private data', legal_validity: 'yes' }] }, schema)
  assert.equal(draft.needsRepair, true)
  assert.equal(draft.items[0].personal_profile, 'private data')
  assert.equal(draft.items[0].legal_validity, 'yes')
})
