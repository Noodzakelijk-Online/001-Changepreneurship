import test from 'node:test'
import assert from 'node:assert/strict'
import { isAdvantageReview } from './advantageReview.js'
const source = { id: 1, basis: 'a'.repeat(64), description: 'Reported comparison', condition: 'current', strength: 'DIRECT', collected_at: '2026-09-01', stale_at: '2099-01-01T00:00:00Z' }
const row = { id: 'claim', title: 'A reported benefit', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review this claim.', evidence_status: 'current', linked_evidence: [source], dependency_review: { status: 'not_provided', items: [] } }
const review = { kind: 'advantage', malformed: false, launch_authorized: false, evaluated_on: '2026-09-20', next_item_id: 'claim', items: [row] }
test('advantage review accepts actual bounded conditions and requires complete public fields', () => {
  assert.equal(isAdvantageReview(review), true)
  for (const key of Object.keys(review)) { const missing = { ...review }; delete missing[key]; assert.equal(isAdvantageReview(missing), false, key) }
  for (const key of Object.keys(row)) { const missing = { ...row }; delete missing[key]; assert.equal(isAdvantageReview({ ...review, items: [missing] }), false, key) }
  assert.equal(isAdvantageReview({ ...review, next_item_id: null, items: [] }), true)
  assert.equal(isAdvantageReview({ ...review, items: [{ ...row, status: 'needs_input', field_errors: { claimed_benefit: 'Describe it.' }, evidence_status: 'unlinked', linked_evidence: [] }] }), true)
})
test('malformed review cannot promote weak or stale sources to current evidence', () => {
  for (const patch of [{ condition: 'stale' }, { condition: 'undated' }, { condition: 'weak' }, { strength: 'DESK_RESEARCH' }, { strength: 'AI_RESEARCH' }, { strength: 'INDIRECT' }]) assert.equal(isAdvantageReview({ ...review, items: [{ ...row, linked_evidence: [{ ...source, ...patch }] }] }), false)
  assert.equal(isAdvantageReview({ ...review, items: [{ ...row, linked_evidence: [{ ...source, strength: 'BEHAVIORAL' }] }] }), true)
  assert.equal(isAdvantageReview({ ...review, items: [{ ...row, evidence_status: 'weak', linked_evidence: [{ ...source, strength: 'DESK_RESEARCH', condition: 'weak' }] }] }), true)
})
test('current advantage evidence requires an actual observation date', () => {
  assert.equal(isAdvantageReview({ ...review, items: [{ ...row, linked_evidence: [{ ...source, collected_at: null }] }] }), false)
})
test('current advantage evidence requires an actual expiry date', () => {
  assert.equal(isAdvantageReview({ ...review, items: [{ ...row, linked_evidence: [{ ...source, stale_at: null }] }] }), false)
})
test('advantage review rejects scores, impossible statuses, unknown fields and incoherent dependency reviews', () => {
  for (const patch of [{ status: 'validated' }, { status: 'needs_input' }, { evidence_status: 'approved' }, { issues: ['private_method'] }, { field_errors: { private_method: 'hidden' } }, { dependency_review: { status: 'not_provided', items: [{ id: 'x' }] } }]) assert.equal(isAdvantageReview({ ...review, items: [{ ...row, ...patch }] }), false)
  for (const patch of [{ kind: 'strategy' }, { malformed: true }, { launch_authorized: true }, { evaluated_on: '2026-02-30' }, { next_item_id: 'missing' }, { items: [row, row] }, { items: null }]) assert.equal(isAdvantageReview({ ...review, ...patch }), false)
  assert.equal(isAdvantageReview({ ...review, items: [{ ...row, private_kernel: { score: 100 } }] }), true, 'extra data is never selected for rendering')
})
