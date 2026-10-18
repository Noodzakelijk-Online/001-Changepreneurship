import test from 'node:test'
import assert from 'node:assert/strict'
import { isEconomicArrangementReview } from './economicReview.js'
const source = { id: 1, basis: 'a'.repeat(64), description: 'Recorded observation', condition: 'current', strength: 'DIRECT', collected_at: '2026-09-01', stale_at: '2099-01-01T00:00:00Z' }
const row = { id: 'arrangement', title: 'Reported arrangement', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review this arrangement.', evidence_status: 'current', linked_evidence: [source], dependency_review: { status: 'not_provided', items: [] } }
const review = { kind: 'economic', malformed: false, launch_authorized: false, evaluated_on: '2026-09-20', next_item_id: 'arrangement', items: [row] }

test('economic review requires a complete public projection and retains partial arrangement status', () => {
  assert.equal(isEconomicArrangementReview(review), true)
  for (const key of Object.keys(review)) { const value = { ...review }; delete value[key]; assert.equal(isEconomicArrangementReview(value), false, key) }
  for (const key of Object.keys(row)) { const value = { ...row }; delete value[key]; assert.equal(isEconomicArrangementReview({ ...review, items: [value] }), false, key) }
  assert.equal(isEconomicArrangementReview({ ...review, next_item_id: null, items: [] }), true)
  assert.equal(isEconomicArrangementReview({ ...review, items: [{ ...row, status: 'needs_input', field_errors: { pricing_basis: 'Describe it.' }, evidence_status: 'unlinked', linked_evidence: [] }] }), true)
})

test('economic current-source status cannot conceal stale, weak or undated evidence', () => {
  for (const patch of [{ condition: 'stale' }, { strength: 'DESK_RESEARCH' }, { strength: 'AI_RESEARCH' }, { collected_at: null }, { stale_at: null }]) assert.equal(isEconomicArrangementReview({ ...review, items: [{ ...row, linked_evidence: [{ ...source, ...patch }] }] }), false)
  assert.equal(isEconomicArrangementReview({ ...review, items: [{ ...row, evidence_status: 'weak', linked_evidence: [{ ...source, strength: 'DESK_RESEARCH', condition: 'weak' }] }] }), true)
})

test('economic review fails closed on fabricated approval, unknown issues and incoherent dependency status', () => {
  for (const patch of [{ status: 'validated' }, { status: 'needs_input' }, { evidence_status: 'approved' }, { issues: ['automatic_payment'] }, { field_errors: { private_formula: 'hidden' } }, { dependency_review: { status: 'not_provided', items: [{ id: 'x' }] } }]) assert.equal(isEconomicArrangementReview({ ...review, items: [{ ...row, ...patch }] }), false)
  for (const patch of [{ kind: 'advantage' }, { launch_authorized: true }, { evaluated_on: '2026-02-30' }, { items: [row, row] }]) assert.equal(isEconomicArrangementReview({ ...review, ...patch }), false)
})
