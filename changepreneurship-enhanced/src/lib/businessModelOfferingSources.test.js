import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { acknowledgeOffering, isOfferingOptions, offeringPreviewFacts, OFFERING_PREVIEW_FIELDS, OFFERING_CONTEXT_FIELDS } from './businessModelOfferingSources.js'

const option = { id: 'offering-1', title: 'Support service', basis: 'a'.repeat(64), status: 'needs_review', preview: {
  ...Object.fromEntries(OFFERING_PREVIEW_FIELDS.map(key => [key, ''])), id: 'offering-1', title: 'Support service', finding: 'unknown', lifecycle_stage: 'unknown',
  applicability: 'active_internally', evidence_status: 'unlinked', value_status: 'needs_review', evidence_links: [], value_links: [],
  component_context: Object.fromEntries(OFFERING_CONTEXT_FIELDS.map(key => [key, `Saved ${key}`])),
} }

test('business model offering review requires every normalized fact and all common context fields', () => {
  assert.equal(isOfferingOptions([option]), true)
  assert.equal(isOfferingOptions([]), true)
  for (const key of OFFERING_PREVIEW_FIELDS) {
    const missing = structuredClone(option); delete missing.preview[key]
    assert.equal(isOfferingOptions([missing]), false, key)
  }
  for (const key of OFFERING_CONTEXT_FIELDS) {
    const missing = structuredClone(option); delete missing.preview.component_context[key]
    assert.equal(isOfferingOptions([missing]), false, key)
  }
  for (const malformed of [null, {}, [option, option], [{ ...option, preview: {} }], [{ ...option, preview: null }], [{ ...option, status: 'approved' }],
    [{ ...option, preview: { ...option.preview, id: 'different' } }], [{ ...option, preview: { ...option.preview, title: 'different' } }]]) assert.equal(isOfferingOptions(malformed), false)
})

for (const [field, allowed] of Object.entries({
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'], lifecycle_stage: ['unknown', 'planned', 'pilot', 'active', 'deprecating', 'retired'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'],
  value_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'],
})) {
  test(`business model offering preview ${field} rejects unsupported values before acknowledgment`, () => {
    for (const value of allowed) assert.equal(isOfferingOptions([{ ...option, preview: { ...option.preview, [field]: value } }]), true)
    for (const value of ['', 'future_status', 'approved', 'CURRENT', null, 1, {}, []]) {
      const malformed = { ...option, preview: { ...option.preview, [field]: value } }
      assert.equal(isOfferingOptions([malformed]), false)
      const original = [{ id: 'keep', basis: 'b'.repeat(64) }]
      assert.equal(acknowledgeOffering(original, malformed), original)
    }
  })
}

test('retired and deprecating offerings never become current merely through acknowledgment', () => {
  for (const lifecycle_stage of ['deprecating', 'retired']) {
    const review = { ...option, preview: { ...option.preview, lifecycle_stage } }
    assert.equal(isOfferingOptions([review]), true)
    assert.equal(isOfferingOptions([{ ...review, status: 'current' }]), false)
    assert.deepEqual(acknowledgeOffering([], review), [{ id: option.id, basis: option.basis }])
    assert.equal(review.status, 'needs_review')
  }
})

test('offering previews require bounded unique typed evidence and value references', () => {
  for (const [key, id, maximum] of [['evidence_links', 1, 20], ['value_links', 'value', 50]]) {
    const link = { id, basis: 'b'.repeat(64) }
    assert.equal(isOfferingOptions([{ ...option, preview: { ...option.preview, [key]: [link] } }]), true)
    for (const bad of [null, 'old', [link, link], [{ ...link, basis: 'old' }], [{ ...link, hidden: true }], [{ ...link, id: key === 'evidence_links' ? '1' : 1 }],
      Array.from({ length: maximum + 1 }, (_, index) => ({ id: key === 'evidence_links' ? index + 1 : `v-${index}`, basis: 'b'.repeat(64) }))]) {
      assert.equal(isOfferingOptions([{ ...option, preview: { ...option.preview, [key]: bad } }]), false)
    }
  }
})

test('explicit offering acknowledgment updates only selected version while retaining unavailable links', () => {
  const old = [{ id: 'unavailable', basis: 'b'.repeat(64) }]
  const linked = acknowledgeOffering(old, option)
  assert.deepEqual(old, [{ id: 'unavailable', basis: 'b'.repeat(64) }])
  assert.deepEqual(linked, [...old, { id: option.id, basis: option.basis }])
  assert.deepEqual(acknowledgeOffering(linked, { ...option, basis: 'c'.repeat(64) }), [...old, { id: option.id, basis: 'c'.repeat(64) }])
  const full = Array.from({ length: 50 }, (_, index) => ({ id: `o-${index}`, basis: 'b'.repeat(64) }))
  assert.equal(acknowledgeOffering(full, option), full)
})

test('offering preview exposes founder facts without private methods or opaque hashes', () => {
  const facts = offeringPreviewFacts({ ...option.preview, products: 'Reported service', applied_concepts: ['hidden'], kernel_trace: { private: 'hidden' }, basis: 'opaque' })
  assert.deepEqual(facts.find(([key]) => key === 'products'), ['products', 'Reported service'])
  for (const key of OFFERING_CONTEXT_FIELDS) assert.ok(facts.some(([field]) => field === key))
  assert.equal(JSON.stringify(facts).includes('hidden'), false)
  assert.equal(JSON.stringify(facts).includes('opaque'), false)
})

test('business model picker fences stale responses and locks acknowledgment on unsafe refresh', () => {
  const editor = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const picker = readFileSync(new URL('../components/venture/BusinessModelOfferingLinks.jsx', import.meta.url), 'utf8')
  const flows = readFileSync(new URL('../components/venture/ExchangeFlowEditor.jsx', import.meta.url), 'utf8')
  assert.ok(editor.includes('BusinessModelOfferingLinks key={`offerings-${item.id}`}'))
  assert.ok(editor.includes("invalidLinkFields.get(item.id)?.has('offering_links')"))
  assert.ok(editor.includes('row.offering_status'))
  assert.ok(editor.includes('row.exchange_review'))
  assert.ok(picker.includes('request.current !== controller'))
  assert.ok(picker.includes('const locked = disabled || loading || error'))
  assert.ok(picker.includes('data-testid={`offering-preview-${option.id}`}'))
  assert.ok(picker.includes('onChange(acknowledgeOffering(links, option))'))
  assert.ok(picker.indexOf('offering-acknowledge-') < picker.indexOf('</details>'))
  assert.ok(flows.includes('needsRepair'))
  assert.equal(flows.includes('apiService'), false)
})
