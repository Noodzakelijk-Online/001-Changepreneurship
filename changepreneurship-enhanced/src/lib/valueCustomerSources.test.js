import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { acknowledgeCustomer, customerPreviewFacts, isCustomerOptions, CUSTOMER_CONTEXT_FIELDS, CUSTOMER_PREVIEW_FIELDS } from './valueCustomerSources.js'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'

const option = {
  id: 'customer-1', title: 'Beneficiaries', basis: 'a'.repeat(64), status: 'needs_review',
  preview: { ...Object.fromEntries(CUSTOMER_PREVIEW_FIELDS.map(key => [key, ''])), id: 'customer-1', title: 'Beneficiaries', customer_segments: 'People receiving public support', evidence_status: 'unlinked', problem_status: 'needs_review',
    component_context: Object.fromEntries(CUSTOMER_CONTEXT_FIELDS.map(key => [key, ''])), applicability: 'active_internally', evidence_links: [], problem_links: [],
    finding: 'unknown', funding_model: 'unknown',
    jobs_to_be_done: 'Access support', pains: 'Long waits', gains: 'A clear next step' },
}
const topics = ['target_stakeholder', 'stakeholder_job', 'value_promise', 'functional_benefits', 'economic_benefits', 'emotional_benefits', 'social_benefits', 'impact_benefits',
  'pain_relievers', 'gain_creators', 'differentiators', 'points_of_parity', 'points_of_difference', 'reason_to_believe', 'supporting_proof', 'positioning_statement',
  'category_position', 'brand_promise', 'claims', 'claim_substantiation', 'value_proposition_tests']
const input = { register_type: 'value', sections: [{ key: 'starting_point', label: 'Promise', fields: topics.map(key => ({ key, label: key, kind: 'text' })) }] }

const canonicalEnums = {
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'],
  funding_model: ['unknown', 'commercial', 'noncommercial', 'mixed'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'],
  problem_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'],
}
for (const [field, allowed] of Object.entries(canonicalEnums)) {
  test(`customer snapshot ${field} accepts only canonical backend enum values`, () => {
    for (const value of allowed) assert.equal(isCustomerOptions([{ ...option, preview: { ...option.preview, [field]: value } }]), true, value)
    for (const value of ['', 'future_status', 'validated', 'CURRENT', null, 1, {}, []]) {
      const invalid = { ...option, preview: { ...option.preview, [field]: value } }
      assert.equal(isCustomerOptions([invalid]), false, `${field}: ${JSON.stringify(value)}`)
      const links = [{ id: 'keep', basis: 'b'.repeat(64) }]
      assert.equal(acknowledgeCustomer(links, invalid), links)
    }
  })
}

test('all 21 value topics remain separate editable text answers with partial drafts retained', () => {
  assert.equal(topics.length, 21)
  assert.equal(isDiscoverySchema(input), true)
  const original = { items: [{ id: 'v1', title: 'First', finding: 'unknown', test_stage: 'unknown', customer_links: [],
    ...Object.fromEntries(topics.map(key => [key, `Answer for ${key}`])) }, { id: 'v2', title: 'Partial', value_promise: 'Unfinished', custom: { keep: true } }] }
  const view = discoveryDraftView(original, input)
  assert.equal(view.needsRepair, false)
  const updated = updateDiscoveryItem(original, 'v1', 'value_promise', 'Edited promise')
  for (const key of topics.filter(key => key !== 'value_promise')) assert.equal(updated.items[0][key], original.items[0][key])
  assert.deepEqual(updated.items[1], original.items[1])
  assert.equal(original.items[0].value_promise, 'Answer for value_promise')
})

test('customer options need complete reviewable snapshots and reject malformed or duplicate identities', () => {
  assert.equal(isCustomerOptions([option]), true)
  assert.equal(isCustomerOptions([]), true)
  for (const bad of [null, {}, [option, option], [{ ...option, status: 'validated' }], [{ ...option, basis: 'old' }],
    [{ ...option, preview: null }], [{ ...option, preview: {} }], [{ ...option, preview: { ...option.preview, component_context: {} } }],
    [{ ...option, preview: { ...option.preview, customer_segments: 4 } }], [{ ...option, preview: { ...option.preview, evidence_links: null } }],
    [{ ...option, preview: { ...option.preview, problem_links: [{ id: 'p', basis: 'old' }] } }]]) {
    assert.equal(isCustomerOptions(bad), false, JSON.stringify(bad))
  }
  for (const key of CUSTOMER_PREVIEW_FIELDS) {
    const incomplete = structuredClone(option)
    delete incomplete.preview[key]
    assert.equal(isCustomerOptions([incomplete]), false, `Missing ${key} must not be reviewable`)
  }
})

test('initial and changed source acknowledgment is explicit and preserves other links', () => {
  const unavailable = { id: 'unavailable', basis: 'b'.repeat(64) }
  const original = [unavailable]
  const linked = acknowledgeCustomer(original, option)
  assert.deepEqual(original, [unavailable])
  assert.deepEqual(linked, [unavailable, { id: option.id, basis: option.basis }])
  const changed = { ...option, basis: 'c'.repeat(64) }
  assert.deepEqual(acknowledgeCustomer(linked, changed), [unavailable, { id: option.id, basis: changed.basis }])
  assert.equal(acknowledgeCustomer(linked, { ...changed, preview: {} }), linked)
  const full = Array.from({ length: 50 }, (_, index) => ({ id: `c-${index}`, basis: 'a'.repeat(64) }))
  assert.equal(acknowledgeCustomer(full, option), full)
})

test('malformed customer links are retained raw and locked independently from editable answers', () => {
  const link = { id: 'c', basis: 'a'.repeat(64) }
  for (const links of [null, 'legacy', [link, link], [{ ...link, extra: 'keep' }], [link, { id: 'bad', basis: 'bad' }]]) {
    const original = { items: [{ id: 'v', title: 'Promise', customer_links: links, evidence_links: [] }] }
    const view = discoveryDraftView(original, input)
    assert.equal(view.needsRepair, true)
    assert.equal(view.invalidLinkFields.get('v').has('customer_links'), true)
    const edited = updateDiscoveryItem(original, 'v', 'value_promise', 'Preserved')
    assert.deepEqual(edited.items[0].customer_links, links)
  }
})

test('preview renders only explicit public facts and includes digest-covered common context', () => {
  const preview = { ...option.preview, component_context: { ...option.preview.component_context, current_state: 'Current context', private_methods: 'hidden' },
    applied_frameworks: ['hidden'], private_brain: { hidden: true }, basis: 'opaque' }
  const facts = customerPreviewFacts(preview)
  assert.deepEqual(facts.find(([key]) => key === 'current_state'), ['current_state', 'Current context'])
  assert.ok(facts.some(([key]) => key === 'jobs_to_be_done'))
  assert.equal(JSON.stringify(facts).includes('hidden'), false)
  assert.equal(JSON.stringify(facts).includes('opaque'), false)
})

test('value UI keeps progressive topics, explicit review, canonical unknown and per-item request lifetime', () => {
  const discovery = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const picker = readFileSync(new URL('../components/venture/ValueCustomerLinks.jsx', import.meta.url), 'utf8')
  for (const key of [...topics, 'test_hypothesis', 'test_method', 'test_measure', 'test_decision_rule', 'observed_result']) assert.match(discovery, new RegExp(`${key}:`))
  assert.match(discovery, /created\.customer_links = \[\]; created\.test_stage = 'unknown'/)
  assert.match(discovery, /ValueCustomerLinks key=\{`customers-\$\{item.id\}`\}/)
  assert.match(discovery, /invalidLinkFields\.get\(item.id\)\?\.has\('customer_links'\)/)
  assert.match(discovery, /row\.customer_status/)
  assert.match(picker, /request\.current !== controller/)
  assert.match(picker, /useEffect\(\(\) => \(\) => request\.current\?\.abort\(\), \[\]\)/)
  assert.match(picker, /onClick=\{\(\) => onChange\(acknowledgeCustomer\(links, option\)\)\}/)
  assert.match(picker, /const locked = disabled \|\| loading \|\| error/)
  assert.match(picker, /data-testid=\{`customer-preview-\$\{option.id\}`\}/)
  for (const value of ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable']) assert.match(picker, new RegExp(`${value}:`))
})
