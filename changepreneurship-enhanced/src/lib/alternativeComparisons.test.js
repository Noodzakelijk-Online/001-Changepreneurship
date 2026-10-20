import test from 'node:test'
import assert from 'node:assert/strict'
import { ALTERNATIVE_KINDS, comparisonView, isComparisonReview, updateComparison, removeComparison, validComparisonDate } from './alternativeComparisons.js'
import { discoveryDraftView, isDiscoverySchema, updateDiscoveryItem } from './discoveryDraft.js'
import { readFileSync } from 'node:fs'

test('comparison dates are blank or real ISO calendar dates', () => {
  for (const value of ['', '2024-02-29', '2026-09-20']) assert.equal(validComparisonDate(value), true)
  for (const value of ['2025-02-29', '2026-02-30', '0000-01-01', '20-09-2026', '2026-1-01', null]) assert.equal(validComparisonDate(value), false)
})
test('optional and partial comparisons are drafts without inventing a result', () => {
  assert.deepEqual(comparisonView(undefined), { items: [], needsRepair: false })
  const view = comparisonView([{ id: 'partial' }])
  assert.equal(view.needsRepair, false)
  assert.equal(view.items[0].kind, 'unknown')
  assert.equal(view.items[0].comparison, 'unknown')
  assert.equal(view.items[0].observed_on, '')
})
test('malformed comparison containers and ambiguous rows remain intact and noneditable', () => {
  for (const original of [null, 'legacy', {}, [null], [{ id: 'one', hidden: 'keep' }], [{ id: 'one', source: null }], [{ id: 'same' }, { id: 'same' }], [{ id: 'bad', kind: 'winner' }], [{ id: 'bad', comparison: 'best' }]]) {
    assert.equal(comparisonView(original).needsRepair, true)
    assert.equal(updateComparison(original, 'one', 'name', 'Edited'), original)
    assert.equal(removeComparison(original, 'one'), original)
  }
})
test('selected comparison edits and explicit removal preserve all other raw drafts', () => {
  const original = [{ id: 'one', name: 'First' }, { id: 'two', source: 'Unfinished' }]
  const edited = updateComparison(original, 'one', 'observed_on', '2026-02-30')
  assert.equal(edited[0].observed_on, '2026-02-30')
  assert.equal(comparisonView(edited).needsRepair, false)
  assert.deepEqual(edited[1], original[1])
  assert.equal(original[0].observed_on, undefined)
  assert.deepEqual(removeComparison(edited, 'one'), [original[1]])
  assert.equal(updateComparison(original, 'one', 'comparison', 'winner'), original)
})

test('comparison record counts must match exact kinds and unique records without score-like extras', () => {
  const counts = Object.fromEntries(ALTERNATIVE_KINDS.map(kind => [kind, kind === 'direct' ? 1 : 0]))
  const good = { status: 'needs_review', counts, items: [{ id: 'one', kind: 'direct', status: 'needs_review', issues: [] }] }
  assert.equal(isComparisonReview(good), true)
  assert.equal(isComparisonReview({ status: 'not_provided', counts: { ...counts, direct: 0 }, items: [] }), true)
  for (const mutate of [r => { r.counts.hidden = 99 }, r => { r.counts.direct = 2 }, r => { r.counts.direct = '1' }, r => { r.counts.direct = -1 }, r => { r.items.push(r.items[0]); r.counts.direct = 2 }, r => { r.items[0].kind = 'winner' }, r => { r.items[0].status = 'validated' }, r => { r.items[0].issues = [null] }, r => { r.status = 'not_provided' }, r => { r.items[0].status = 'needs_input' }]) {
    const bad = structuredClone(good); mutate(bad); assert.equal(isComparisonReview(bad), false)
  }
  assert.equal(isComparisonReview({ ...good, status: 'needs_input', items: [{ ...good.items[0], status: 'needs_input' }] }), true)
})

const topics = ['direct_competitors', 'indirect_competitors', 'substitutes', 'internal_customer_solutions', 'do_nothing_alternative', 'complementors', 'platforms', 'ecosystem_actors', 'competitive_groups', 'competitor_positioning', 'competitor_capabilities', 'competitor_economics', 'competitor_strengths_and_weaknesses', 'market_shares', 'entry_barriers', 'exit_barriers', 'switching_costs', 'network_effects', 'supplier_power', 'buyer_power', 'rivalry', 'threat_of_entry', 'competitive_responses', 'white_spaces']
const schema = { register_type: 'competition', sections: [{ key: 'competitor_context', label: 'Context', fields: [...topics.map(key => ({ key, label: key, kind: 'text' })), { key: 'alternative_comparisons', label: 'Comparisons', kind: 'alternative_comparisons' }] }] }
test('competition preserves all24 original topics, partial comparisons and opaque legacy details', () => {
  assert.equal(topics.length, 24)
  assert.equal(isDiscoverySchema(schema), true)
  assert.equal(isDiscoverySchema({ ...schema, register_type: 'market' }), false)
  const saved = { items: [{ id: 'context', ...Object.fromEntries(topics.map(key => [key, `Reported ${key}`])), alternative_comparisons: [{ id: 'one', hidden: 'keep' }], market_links: [{ id: 'market', basis: 'bad' }] }, { id: 'partial', title: 'Later' }] }
  const view = discoveryDraftView(saved, schema)
  assert.equal(view.needsRepair, true)
  assert.deepEqual(view.items[0].alternative_comparisons, saved.items[0].alternative_comparisons)
  assert.equal(view.invalidLinkFields.get('context').has('market_links'), true)
  const edited = updateDiscoveryItem(saved, 'context', 'direct_competitors', 'Edited')
  for (const key of topics.slice(1)) assert.equal(edited.items[0][key], saved.items[0][key])
  assert.deepEqual(edited.items[1], saved.items[1])
  assert.deepEqual(edited.items[0].alternative_comparisons, saved.items[0].alternative_comparisons)
  assert.equal(discoveryDraftView({ items: [{ id: 'draft', alternative_comparisons: [{ id: 'partial' }] }] }, schema).needsRepair, false)
})
test('competition component exposes topics, draft guard and whitelisted review counts', () => {
  const editor = readFileSync(new URL('../components/venture/LegacyVentureDiscovery.jsx', import.meta.url), 'utf8')
  const comparisons = readFileSync(new URL('../components/venture/AlternativeComparisonsEditor.jsx', import.meta.url), 'utf8')
  for (const key of topics) assert.ok(editor.includes(`${key}:`), key)
  assert.ok(editor.includes("invalidLinkFields.get(item.id)?.has('market_links')"))
  assert.ok(editor.includes('disabled={needsRepair}'))
  assert.ok(comparisons.includes('ALTERNATIVE_KINDS.filter'))
  assert.equal(comparisons.includes('Object.entries(value.counts)'), false)
  assert.ok(comparisons.includes('Number of records by type — not market share'))
  assert.ok(comparisons.includes('data-testid={`comparison-row-${selected.id}`}'))
  assert.equal(comparisons.includes('apiService'), false)
})
