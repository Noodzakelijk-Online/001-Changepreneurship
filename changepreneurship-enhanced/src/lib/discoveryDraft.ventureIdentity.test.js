import assert from 'node:assert/strict'
import test from 'node:test'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { VENTURE_IDENTITY_COPY, VENTURE_IDENTITY_LABELS, VENTURE_IDENTITY_SECTIONS } from './ventureIdentityCopy.js'

const fields = [
  ['venture_description', 'text'], ['intended_beneficiaries', 'text'], ['intended_outcome', 'text'],
  ['included_scope', 'text'], ['excluded_scope', 'text'], ['geographic_scope', 'text'],
  ['operating_context', 'text'], ['finding', 'select'], ['finding_reason', 'text'],
  ['observed_on', 'date'], ['review_on', 'date'],
].map(([key, kind]) => ({ key, label: key, kind, ...(kind === 'select' ? { options: [{ value: 'unknown', label: 'Not established' }] } : {}) }))
const schema = {
  register_type: 'venture_identity',
  sections: Object.entries(VENTURE_IDENTITY_SECTIONS.en).map(([key, label]) => ({
    key, label, fields: key === 'venture_description' ? [{ key: 'title', label: 'Working name', kind: 'text' }, ...fields.slice(0, 3)]
      : key === 'venture_boundaries' ? fields.slice(3, 7) : fields.slice(7),
  })),
}

test('venture identity uses a validated bilingual register schema', () => {
  assert.equal(isDiscoverySchema(schema), true)
  assert.ok(VENTURE_IDENTITY_COPY.en.title && VENTURE_IDENTITY_COPY.nl.title)
  assert.ok(VENTURE_IDENTITY_LABELS.venture_description[0] && VENTURE_IDENTITY_LABELS.venture_description[1])
  assert.deepEqual(Object.keys(VENTURE_IDENTITY_SECTIONS.en), Object.keys(VENTURE_IDENTITY_SECTIONS.nl))
  assert.equal(isDiscoverySchema({ ...schema, register_type: 'legal_entity' }), false)
})

test('identity drafts preserve typed fields and block silent edits to unknown private details', () => {
  const original = { items: [{ id: 'venture-1', title: 'Changepreneurship', venture_description: 'Venture-building tool',
    included_scope: 'Guided development', excluded_scope: 'Legal advice', evidence_links: [], private_unknown: 'keep me' }] }
  const view = discoveryDraftView(original, schema)
  assert.equal(view.needsRepair, true)
  assert.equal(view.items[0].private_unknown, 'keep me')
  assert.deepEqual(updateDiscoveryItem(view.register, 'venture-1', 'included_scope', 'Guided venture-building').items[0].evidence_links, [])
})
