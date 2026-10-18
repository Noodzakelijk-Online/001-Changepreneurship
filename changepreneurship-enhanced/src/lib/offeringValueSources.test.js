import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { acknowledgeValue, isValueOptions, valuePreviewFacts, VALUE_PREVIEW_FIELDS, VALUE_CONTEXT_FIELDS } from './offeringValueSources.js'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'

const option = { id: 'promise-1', title: 'Useful support', basis: 'a'.repeat(64), status: 'needs_review', preview: {
  ...Object.fromEntries(VALUE_PREVIEW_FIELDS.map(key => [key, ''])), id: 'promise-1', title: 'Useful support', finding: 'unknown', test_stage: 'unknown',
  applicability: 'active_internally', evidence_status: 'unlinked', customer_status: 'needs_review', evidence_links: [], customer_links: [],
  component_context: Object.fromEntries(VALUE_CONTEXT_FIELDS.map(key => [key, `Saved ${key}`])),
} }
const topics = ['products', 'services', 'platforms', 'experiences', 'content', 'marketplaces', 'memberships', 'licences', 'data_products',
  'physical_products', 'digital_products', 'hybrid_offerings', 'product_variants', 'service_packages', 'features', 'capabilities', 'deliverables',
  'skus', 'bundles', 'service_levels', 'warranties', 'guarantees', 'documentation', 'accessibility', 'localisation', 'product_lifecycle', 'product_roadmap', 'versioning', 'deprecation_and_retirement']

test('offering retains all 29 separately addressable topics and partial rows', () => {
  const input = { register_type: 'offering', sections: [{ key: 'offering_shapes', label: 'Offering', fields: topics.map(key => ({ key, label: key, kind: 'text' })) }] }
  assert.equal(topics.length, 29)
  assert.equal(isDiscoverySchema(input), true)
  const original = { items: [{ id: 'one', title: 'First', lifecycle_stage: 'unknown', value_links: [], ...Object.fromEntries(topics.map(key => [key, `Reported ${key}`])) },
    { id: 'partial', title: 'Second', products: 'Unfinished', extra: { preserve: true } }] }
  const view = discoveryDraftView(original, input)
  assert.equal(view.needsRepair, false)
  const edited = updateDiscoveryItem(original, 'one', 'products', 'Edited')
  for (const key of topics.filter(key => key !== 'products')) assert.equal(edited.items[0][key], original.items[0][key])
  assert.deepEqual(edited.items[1], original.items[1])
})

test('offering source review requires the complete normalized promise and four common context fields', () => {
  assert.equal(isValueOptions([option]), true)
  assert.equal(isValueOptions([]), true)
  for (const key of VALUE_PREVIEW_FIELDS) {
    const missing = structuredClone(option); delete missing.preview[key]
    assert.equal(isValueOptions([missing]), false, key)
  }
  for (const key of VALUE_CONTEXT_FIELDS) {
    const missing = structuredClone(option); delete missing.preview.component_context[key]
    assert.equal(isValueOptions([missing]), false, key)
  }
  for (const malformed of [null, {}, [option, option], [{ ...option, preview: {} }], [{ ...option, preview: null }], [{ ...option, status: 'validated' }],
    [{ ...option, preview: { ...option.preview, id: 'different' } }], [{ ...option, preview: { ...option.preview, title: 'different' } }]]) assert.equal(isValueOptions(malformed), false)
})

for (const [field, allowed] of Object.entries({
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'], test_stage: ['unknown', 'planned', 'running', 'observed'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'],
  customer_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'],
})) {
  test(`offering promise preview ${field} fails closed on unsupported enum values`, () => {
    for (const value of allowed) assert.equal(isValueOptions([{ ...option, preview: { ...option.preview, [field]: value } }]), true)
    for (const value of ['', 'future_status', 'validated', 'CURRENT', null, 1, {}, []]) {
      const malformed = { ...option, preview: { ...option.preview, [field]: value } }
      assert.equal(isValueOptions([malformed]), false)
      const original = [{ id: 'keep', basis: 'b'.repeat(64) }]
      assert.equal(acknowledgeValue(original, malformed), original)
    }
  })
}

test('promise previews require bounded typed unique evidence and customer links', () => {
  for (const [key, id, maximum] of [['evidence_links', 1, 20], ['customer_links', 'customer', 50]]) {
    const link = { id, basis: 'b'.repeat(64) }
    assert.equal(isValueOptions([{ ...option, preview: { ...option.preview, [key]: [link] } }]), true)
    for (const bad of [null, 'old', [link, link], [{ ...link, basis: 'old' }], [{ ...link, hidden: true }], [{ ...link, id: key === 'evidence_links' ? '1' : 1 }],
      Array.from({ length: maximum + 1 }, (_, index) => ({ id: key === 'evidence_links' ? index + 1 : `c-${index}`, basis: 'b'.repeat(64) }))]) {
      assert.equal(isValueOptions([{ ...option, preview: { ...option.preview, [key]: bad } }]), false)
    }
  }
})

test('explicit promise acknowledgment updates only the selected version and retains unavailable links', () => {
  const old = [{ id: 'unavailable', basis: 'b'.repeat(64) }]
  const linked = acknowledgeValue(old, option)
  assert.deepEqual(old, [{ id: 'unavailable', basis: 'b'.repeat(64) }])
  assert.deepEqual(linked, [...old, { id: option.id, basis: option.basis }])
  assert.deepEqual(acknowledgeValue(linked, { ...option, basis: 'c'.repeat(64) }), [...old, { id: option.id, basis: 'c'.repeat(64) }])
  const full = Array.from({ length: 50 }, (_, index) => ({ id: `v-${index}`, basis: 'b'.repeat(64) }))
  assert.equal(acknowledgeValue(full, option), full)
})

test('promise facts are inspectable without private methods or opaque hashes', () => {
  const preview = { ...option.preview, value_promise: 'Support people', applied_concepts: ['hidden'], kernel_trace: { private: 'hidden' }, basis: 'opaque' }
  const facts = valuePreviewFacts(preview)
  assert.deepEqual(facts.find(([key]) => key === 'value_promise'), ['value_promise', 'Support people'])
  for (const key of VALUE_CONTEXT_FIELDS) assert.ok(facts.some(([field]) => field === key))
  assert.equal(JSON.stringify(facts).includes('hidden'), false)
  assert.equal(JSON.stringify(facts).includes('opaque'), false)
})

test('offering editor integrates 29 translated topics, lifecycle choices and safe per-row source review', () => {
  const editor = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const picker = readFileSync(new URL('../components/venture/OfferingValueLinks.jsx', import.meta.url), 'utf8')
  for (const key of [...topics, 'release_version', 'acceptance_criteria', 'delivery_constraints', 'support_plan', 'transition_plan', 'retirement_on']) assert.match(editor, new RegExp(`${key}:`))
  assert.match(editor, /created\.value_links = \[\]; created\.lifecycle_stage = 'unknown'/)
  assert.match(editor, /OfferingValueLinks key=\{`values-\$\{item.id\}`\}/)
  assert.match(editor, /invalidLinkFields\.get\(item.id\)\?\.has\('value_links'\)/)
  assert.match(editor, /row\.value_status/)
  assert.match(picker, /request\.current !== controller/)
  assert.match(picker, /const locked = disabled \|\| loading \|\| error/)
  assert.match(picker, /data-testid=\{`value-preview-\$\{option.id\}`\}/)
  assert.match(picker, /onClick=\{\(\) => onChange\(acknowledgeValue\(links, option\)\)\}/)
})
