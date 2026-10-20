import assert from 'node:assert/strict'
import test from 'node:test'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'

const sourceFields = [
  'group_and_effect_evidence_links', 'participation_plan_evidence_links',
  'reported_engagement_evidence_links', 'follow_up_and_review_evidence_links',
]
const schema = {
  register_type: 'stakeholders',
  sections: [{ key: 'group_and_effect', label: 'Group and effect', fields: [
    { key: 'title', label: 'Title', kind: 'text' },
    { key: 'stakeholder_group', label: 'Stakeholder group', kind: 'text' },
  ] }, { key: 'reported_engagement', label: 'Reported input', fields: [
    { key: 'engagement_state', label: 'Engagement', kind: 'select', options: [
      { value: 'unknown', label: 'Unknown' }, { value: 'planned', label: 'Planned' },
      { value: 'reported', label: 'Reported' },
    ] },
    { key: 'dependency_relation_ids', label: 'Related components', kind: 'component_relation_links' },
    ...sourceFields.map(key => ({ key, label: key, kind: 'scoped_evidence_links' })),
  ] }],
}

test('stakeholder schema accepts component connections and scoped evidence fields', () => {
  assert.equal(isDiscoverySchema(schema), true)
  const unsupported = structuredClone(schema)
  unsupported.sections[0].fields.at(-1).kind = 'external_contact_list'
  assert.equal(isDiscoverySchema(unsupported), false)
})

test('stakeholder drafts preserve group answers and scoped source references', () => {
  const basis = 'a'.repeat(64)
  const original = { items: [{ id: 'group-1', title: 'Residents', stakeholder_group: 'Local residents',
    engagement_state: 'planned', dependency_relation_ids: [],
    reported_engagement_evidence_links: [{ id: 12, basis }] }] }
  const draft = discoveryDraftView(original, schema)
  assert.equal(draft.needsRepair, false)
  assert.equal(draft.items[0].stakeholder_group, 'Local residents')
  assert.deepEqual(draft.items[0].reported_engagement_evidence_links, [{ id: 12, basis }])
  const updated = updateDiscoveryItem(draft.register, 'group-1', 'engagement_state', 'reported')
  assert.equal(updated.items[0].engagement_state, 'reported')
})
