import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { MARKET_COMPONENT_CONTEXT, MARKET_ESTIMATE_FIELDS, MARKET_PREVIEW_FIELDS, acknowledgeMarket, isMarketOptions, marketPreviewFacts } from './competitionMarketSources.js'

const option = { id: 'market-1', title: 'Our market', basis: 'a'.repeat(64), status: 'needs_review', preview: {
  ...Object.fromEntries(MARKET_PREVIEW_FIELDS.map(key => [key, ''])), id: 'market-1', title: 'Our market', finding: 'unknown', applicability: 'active_internally', evidence_status: 'unlinked', customer_status: 'needs_review', evidence_links: [], customer_links: [], market_estimate: {}, component_context: Object.fromEntries(MARKET_COMPONENT_CONTEXT.map(key => [key, `Saved ${key}`])),
} }
test('market source review requires every normalized public field and all common context', () => {
  assert.equal(isMarketOptions([option]), true)
  assert.equal(isMarketOptions([]), true)
  for (const key of MARKET_PREVIEW_FIELDS) { const bad = structuredClone(option); delete bad.preview[key]; assert.equal(isMarketOptions([bad]), false, key) }
  for (const key of MARKET_COMPONENT_CONTEXT) { const bad = structuredClone(option); delete bad.preview.component_context[key]; assert.equal(isMarketOptions([bad]), false, key) }
  for (const bad of [null, {}, [option, option], [{ ...option, preview: null }], [{ ...option, status: 'verified' }], [{ ...option, preview: { ...option.preview, id: 'other' } }]]) assert.equal(isMarketOptions(bad), false)
  for (const [key, value] of [['observed_on', '2025-02-29'], ['review_on', '2026-02-30'], ['market_definition', 'x'.repeat(2001)]]) assert.equal(isMarketOptions([{ ...option, preview: { ...option.preview, [key]: value } }]), false)
})
for (const [key, values] of Object.entries({ finding: ['unknown', 'supports', 'mixed', 'contradicts'], applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'], evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'], customer_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'] })) {
  test(`market source ${key} rejects unsupported enum values`, () => {
    for (const value of values) assert.equal(isMarketOptions([{ ...option, preview: { ...option.preview, [key]: value } }]), true)
    for (const value of ['', 'validated', 'future', null, 1]) assert.equal(isMarketOptions([{ ...option, preview: { ...option.preview, [key]: value } }]), false)
  })
}
test('market estimate preview accepts optionalempty or complete normalized strings, never hidden or malformed payloads', () => {
  const estimate = { ...Object.fromEntries(MARKET_ESTIMATE_FIELDS.map(key => [key, ''])), unit: 'unknown' }
  assert.equal(isMarketOptions([{ ...option, preview: { ...option.preview, market_estimate: estimate } }]), true)
  for (const bad of [undefined, null, [], { unit: 'people' }, { ...estimate, tam: 1 }, { ...estimate, tam: '1e3' }, { ...estimate, tam: '01' }, { ...estimate, hidden: 'keep' }, { ...estimate, unit: 'unknown_new' }, { ...estimate, unit: 'currency', currency: 'eur' }]) assert.equal(isMarketOptions([{ ...option, preview: { ...option.preview, market_estimate: bad } }]), false)
})
test('market preview requires bounded typed source and customer references', () => {
  for (const [key, id, limit] of [['evidence_links', 1, 20], ['customer_links', 'customer', 50]]) {
    const ref = { id, basis: 'b'.repeat(64) }
    assert.equal(isMarketOptions([{ ...option, preview: { ...option.preview, [key]: [ref] } }]), true)
    for (const bad of [null, [ref, ref], [{ ...ref, basis: [ref.basis] }], [{ ...ref, hidden: true }], [{ ...ref, id: key === 'evidence_links' ? '1' : 1 }], Array.from({ length: limit + 1 }, (_, i) => ({ id: key === 'evidence_links' ? i + 1 : `id-${i}`, basis: ref.basis }))]) assert.equal(isMarketOptions([{ ...option, preview: { ...option.preview, [key]: bad } }]), false)
  }
})
test('market acknowledgment is explicit and selective while previews exclude private details', () => {
  const previous = [{ id: 'unavailable', basis: 'b'.repeat(64) }]
  const linked = acknowledgeMarket(previous, option)
  assert.deepEqual(linked, [...previous, { id: option.id, basis: option.basis }])
  assert.deepEqual(acknowledgeMarket(linked, { ...option, basis: 'c'.repeat(64) }), [...previous, { id: option.id, basis: 'c'.repeat(64) }])
  assert.equal(acknowledgeMarket(previous, { ...option, preview: {} }), previous)
  const facts = marketPreviewFacts({ ...option.preview, market_definition: 'Reported market', applied_concepts: ['hidden'], kernel_trace: 'hidden', basis: 'opaque' })
  assert.ok(facts.some(([key]) => key === 'market_definition'))
  for (const key of MARKET_COMPONENT_CONTEXT) assert.ok(facts.some(([field]) => field === key))
  assert.equal(JSON.stringify(facts).includes('hidden'), false)
  assert.equal(JSON.stringify(facts).includes('opaque'), false)
})
test('market source picker fences refreshes and puts explicit acknowledgment inside the inspectable snapshot', () => {
  const picker = readFileSync(new URL('../components/venture/CompetitionMarketLinks.jsx', import.meta.url), 'utf8')
  assert.ok(picker.includes("context = 'competition'"))
  assert.ok(picker.includes("environment ? 'external_environment' : 'competition_ecosystem'"))
  assert.ok(picker.includes("environment ? 'environment_register' : 'competition_register'"))
  assert.ok(picker.includes('request.current !== controller'))
  assert.ok(picker.includes('const locked = disabled || loading || error'))
  assert.ok(picker.includes('MARKET_ESTIMATE_FIELDS.filter'))
  assert.ok(picker.indexOf('market-acknowledge-') < picker.indexOf('</details>'))
  assert.ok(picker.includes('onChange(acknowledgeMarket(links, option))'))
})
