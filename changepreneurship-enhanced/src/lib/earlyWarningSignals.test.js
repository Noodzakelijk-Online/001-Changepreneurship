import test from 'node:test'
import assert from 'node:assert/strict'
import { environmentEvidenceCount, isSignalReview, signalView, updateSignal, removeSignal } from './earlyWarningSignals.js'
import { readFileSync } from 'node:fs'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'

test('optional signal plans remain drafts without copied observations or account evidence', () => {
  assert.deepEqual(signalView(undefined), { items: [], needsRepair: false })
  const row = signalView([{ id: 'plan' }]).items[0]
  assert.equal(row.reported_state, 'unknown')
  assert.equal(row.observed_on, '')
  assert.deepEqual(row.evidence_links, [])
})
test('opaque nested signals and invalid source references remain intact and noneditable', () => {
  for (const raw of [null, {}, 'legacy', [null], [{ id: 'same' }, { id: 'same' }], [{ id: 's', hidden: 'keep' }], [{ id: 's', title: null }], [{ id: 's', reported_state: 'verified' }], [{ id: 's', evidence_links: null }], [{ id: 's', evidence_links: [{ id: 1, basis: 'bad' }] }]]) {
    assert.equal(signalView(raw).needsRepair, true)
    assert.equal(updateSignal(raw, 's', 'title', 'Edited'), raw)
    assert.equal(removeSignal(raw, 's'), raw)
  }
})
test('editing one signal preserves other signals and invalid date text remains correctable', () => {
  const raw = [{ id: 'one', title: 'Original' }, { id: 'two', source: 'Partial source' }]
  const changed = updateSignal(raw, 'one', 'observed_on', '2026-02-30')
  assert.equal(changed[0].observed_on, '2026-02-30')
  assert.equal(signalView(changed).needsRepair, false)
  assert.deepEqual(changed[1], raw[1])
  assert.equal(raw[0].observed_on, undefined)
  const links = [{ id: 1, basis: 'a'.repeat(64) }]
  assert.deepEqual(updateSignal(raw, 'one', 'evidence_links', links)[0].evidence_links, links)
  assert.equal(updateSignal(raw, 'one', 'evidence_links', [{ id: 1, basis: 'old' }]), raw)
  assert.deepEqual(removeSignal(raw, 'one'), [raw[1]])
})

const source = { id: 1, basis: 'a'.repeat(64), description: 'Dated research', strength: 'DESK_RESEARCH', condition: 'current', collected_at: '2026-09-20', stale_at: '2099-01-01T00:00:00+00:00' }
const report = { status: 'needs_review', items: [{ id: 'signal', title: 'Manual observation', reported_state: 'observed', status: 'needs_review', issues: ['signal_observed_reported'], field_errors: {}, review_due: false, evidence_status: 'current', linked_evidence: [source] }] }
test('signal reviews require valid states, their own inspectable source rows and consistent wrapper status', () => {
  assert.equal(isSignalReview(report), true)
  assert.equal(isSignalReview({ status: 'not_provided', items: [] }), true)
  for (const mutate of [r => { r.items[0].reported_state = 'verified' }, r => { r.items[0].review_due = 'true' }, r => { r.items[0].evidence_status = 'approved' }, r => { r.items[0].linked_evidence = [] }, r => { r.items[0].linked_evidence[0].basis = 'old' }, r => { r.items.push(r.items[0]) }, r => { r.status = 'not_provided' }, r => { r.items[0].field_errors = null }]) {
    const bad = structuredClone(report); mutate(bad); assert.equal(isSignalReview(bad), false)
  }
  const plan = { ...report.items[0], reported_state: 'unknown', evidence_status: 'unlinked', linked_evidence: [] }
  assert.equal(isSignalReview({ status: 'needs_review', items: [plan] }), true)
  assert.equal(isSignalReview({ status: 'needs_review', items: [{ ...plan, evidence_status: 'unavailable' }] }), true)
  assert.equal(isSignalReview({ status: 'needs_review', items: [{ ...plan, evidence_status: 'weak' }] }), false)
})

const topics = ['political_environment', 'economic_environment', 'social_and_demographic_change', 'technology_developments', 'environmental_conditions', 'legal_and_regulatory_developments', 'cultural_factors', 'macroeconomic_conditions', 'interest_rates_and_inflation', 'labour_market_conditions', 'geopolitical_risk', 'infrastructure', 'climate_risk', 'public_policy', 'industry_standards', 'social_attitudes', 'scenario_drivers', 'early_warning_indicators']
const schema = { register_type: 'environment', sections: [{ key: 'drivers_and_warning_signals', label: 'Signals', fields: [...topics.map(key => ({ key, label: key, kind: 'text' })), { key: 'early_warning_signals', label: 'Watch plans', kind: 'early_warning_signals' }] }] }
test('all18 environment topics survive full raw edits and nested corruption blocks unsafe parent removal', () => {
  assert.equal(topics.length, 18)
  assert.equal(isDiscoverySchema(schema), true)
  assert.equal(isDiscoverySchema({ ...schema, register_type: 'competition' }), false)
  for (const signals of [null, [{ id: 's', private_legacy: 'keep' }], [{ id: 's', evidence_links: [{ id: 1, basis: 'bad' }] }]]) {
    const saved = { items: [{ id: 'account', ...Object.fromEntries(topics.map(key => [key, `Reported ${key}`])), early_warning_signals: signals, old_field: { keep: true } }, { id: 'partial' }] }
    const view = discoveryDraftView(saved, schema)
    assert.equal(view.needsRepair, true)
    assert.deepEqual(view.items[0].early_warning_signals, signals)
    const changed = updateDiscoveryItem(saved, 'account', 'political_environment', 'Edited')
    for (const key of topics.slice(1)) assert.equal(changed.items[0][key], saved.items[0][key])
    assert.deepEqual(changed.items[0].early_warning_signals, signals)
    assert.deepEqual(changed.items[0].old_field, { keep: true })
    assert.deepEqual(changed.items[1], saved.items[1])
  }
})
test('environment reference counts include repeated IDs at every account and signal without deleting them', () => {
  const link = { id: 1, basis: 'a'.repeat(64) }
  const register = { items: [{ id: 'account', evidence_links: [link], early_warning_signals: Array.from({ length: 50 }, (_, i) => ({ id: `s-${i}`, evidence_links: Array.from({ length: 20 }, (_, j) => ({ ...link, id: j + 1 })) })) }] }
  assert.equal(environmentEvidenceCount(register), 1001)
  assert.equal(discoveryDraftView(register, schema).needsRepair, false)
  assert.equal(register.items[0].early_warning_signals.length, 50)
  assert.equal(environmentEvidenceCount({ items: [{ evidence_links: [link] }, { evidence_links: [link] }] }), 2)
})
test('signal editor isolates sources by selected row and keeps review-date and observation claims separate', () => {
  const editor = readFileSync(new URL('../components/venture/EarlyWarningSignalsEditor.jsx', import.meta.url), 'utf8')
  const discovery = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const picker = readFileSync(new URL('../components/venture/CompetitionMarketLinks.jsx', import.meta.url), 'utf8')
  for (const key of topics) assert.ok(discovery.includes(`${key}:`), key)
  assert.ok(editor.includes('links={selected.evidence_links}'))
  assert.ok(editor.includes('key={`signal-sources-${selected.id}`}'))
  assert.ok(editor.includes("update('evidence_links', links)"))
  assert.ok(editor.includes('this does not mean an event happened'))
  assert.ok(editor.includes('data-testid="signal-sources"'))
  assert.ok(discovery.includes('environmentEvidenceCount(register) > 1000'))
  assert.ok(picker.includes("context = 'competition'"))
  assert.ok(picker.includes("environment ? 'external_environment' : 'competition_ecosystem'"))
  assert.ok(picker.includes("environment ? 'environment_register' : 'competition_register'"))
})
