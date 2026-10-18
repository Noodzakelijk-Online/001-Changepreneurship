import test from 'node:test'
import assert from 'node:assert/strict'
import { isBrandReview } from './brandReview.js'
const source = { id: 1, basis: 'a'.repeat(64), description: 'Record-specific observation', condition: 'current', strength: 'DIRECT', collected_at: '2026-09-01', stale_at: '2099-01-01T00:00:00Z' }
const conditions = { record_kind: 'identity', permission_status: 'unknown', permission_scope: '', permission_until: '', permission_expired: false, watch_state: 'unknown', watch_observed_on: '', watch_review_due: false, review_on: '', publication_authorized: false, monitoring_active: false }
const row = { id: 'identity', title: 'Brand identity', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review the intended perception.', evidence_status: 'current', linked_evidence: [source], dependency_review: { status: 'not_provided', items: [] }, brand_review: conditions }
const review = { kind: 'brand', malformed: false, launch_authorized: false, evaluated_on: '2026-09-20', next_item_id: 'identity', items: [row] }
const withConditions = (patch, rowPatch = {}) => ({ ...review, items: [{ ...row, ...rowPatch, brand_review: { ...conditions, ...patch } }] })

test('brand review accepts complete bounded records and partial drafts without approval', () => {
  assert.equal(isBrandReview(review), true)
  assert.equal(isBrandReview({ ...review, items: [], next_item_id: null }), true)
  assert.equal(isBrandReview(withConditions({}, { status: 'needs_input', field_errors: { audience_context: 'Describe it.' }, evidence_status: 'unlinked', linked_evidence: [] })), true)
  for (const key of Object.keys(conditions)) { const missing = { ...conditions }; delete missing[key]; assert.equal(isBrandReview({ ...review, items: [{ ...row, brand_review: missing }] }), false, key) }
})

test('brand review fails closed on unknown fields, invalid enums and attempted publication or monitoring approval', () => {
  for (const patch of [{ record_kind: 'automatic_campaign' }, { permission_status: 'approved' }, { watch_state: 'active' }, { publication_authorized: true }, { monitoring_active: true }, { hidden_score: 100 }]) assert.equal(isBrandReview(withConditions(patch)), false)
  assert.equal(isBrandReview({ ...review, internal_approval: true }), false)
  assert.equal(isBrandReview({ ...review, items: [{ ...row, internal_approval: true }] }), false)
  assert.equal(isBrandReview(withConditions({}, { status: 'ready_for_publication' })), false)
  assert.equal(isBrandReview(withConditions({}, { issues: ['brand_reputation_score'] })), false)
  assert.equal(isBrandReview(withConditions({ permission_until: null })), false)
  assert.equal(isBrandReview(withConditions({ permission_until: '2026-02-30' })), false)
})

test('reported permission remains bounded and expiry includes the stated end date', () => {
  assert.equal(isBrandReview(withConditions({ permission_status: 'reported_granted', permission_scope: 'One anonymised internal case only', permission_until: '2099-01-01' })), true)
  assert.equal(isBrandReview(withConditions({ permission_status: 'reported_granted', permission_scope: 'Continuing internal use', permission_until: '' })), true)
  const expired = { permission_status: 'reported_granted', permission_until: '2026-09-20', permission_expired: true }
  assert.equal(isBrandReview(withConditions(expired, { issues: ['brand_permission_expired'] })), true)
  assert.equal(isBrandReview(withConditions(expired)), false)
  assert.equal(isBrandReview(withConditions({ ...expired, permission_expired: false })), false)
  assert.equal(isBrandReview(withConditions({ permission_until: '2099-01-01', permission_expired: true }, { issues: ['brand_permission_expired'] })), false)
  assert.equal(isBrandReview(withConditions({ permission_status: 'withdrawn' }, { issues: ['brand_permission_withdrawn'] })), true)
  assert.equal(isBrandReview(withConditions({ permission_status: 'withdrawn' })), false)
  assert.equal(isBrandReview(withConditions({ permission_status: 'reported_granted' }, { issues: ['brand_permission_restricted'] })), false)
})

test('watch dates request review without changing the reported observation state', () => {
  const plan = { record_kind: 'watch_report', review_on: '2026-09-20', watch_review_due: true }
  assert.equal(isBrandReview(withConditions(plan, { issues: ['brand_watch_review_due'] })), true)
  assert.equal(isBrandReview(withConditions({ ...plan, watch_review_due: false })), false)
  assert.equal(isBrandReview(withConditions({ ...plan, review_on: '2099-01-01' }, { issues: ['brand_watch_review_due'] })), false)
  assert.equal(isBrandReview(withConditions({ watch_state: 'not_observed', watch_observed_on: '2026-09-01', review_on: '2099-01-01' })), true)
  assert.equal(isBrandReview(withConditions({ watch_state: 'observed' })), false)
  assert.equal(isBrandReview(withConditions({ watch_state: 'observed' }, { issues: ['brand_watch_observed_reported'] })), true)
  assert.equal(isBrandReview(withConditions({ watch_state: 'mixed' }, { issues: ['brand_watch_mixed_reported'] })), true)
})

test('future and reversed watch dates cannot be represented as a complete current observation', () => {
  const future = { watch_observed_on: '2099-01-01' }
  assert.equal(isBrandReview(withConditions(future)), false)
  assert.equal(isBrandReview(withConditions(future, { status: 'needs_input', field_errors: { watch_observed_on: 'Cannot be future.' }, issues: ['brand_watch_observation_future'] })), true)
  assert.equal(isBrandReview(withConditions(future, { issues: ['brand_watch_observation_future'] })), false)
  const reversed = { watch_observed_on: '2026-09-10', review_on: '2026-09-01', watch_review_due: true }
  assert.equal(isBrandReview(withConditions(reversed, { status: 'needs_input', field_errors: { review_on: 'Cannot precede observation.' }, issues: ['brand_watch_review_due', 'brand_watch_review_before_observation'] })), true)
  assert.equal(isBrandReview(withConditions(reversed, { issues: ['brand_watch_review_due'] })), false)
})

test('brand current evidence cannot hide weak, undated or stale source conditions', () => {
  for (const patch of [{ strength: 'DESK_RESEARCH' }, { condition: 'stale' }, { collected_at: null }, { stale_at: null }]) assert.equal(isBrandReview(withConditions({}, { linked_evidence: [{ ...source, ...patch }] })), false)
  assert.equal(isBrandReview(withConditions({}, { evidence_status: 'weak', linked_evidence: [{ ...source, strength: 'DESK_RESEARCH', condition: 'weak' }] })), true)
  assert.equal(isBrandReview(withConditions({}, { evidence_status: 'unlinked' })), false)
})

test('brand enums reject coercible singleton arrays, objects and numbers', () => {
  for (const [field, valid] of [['record_kind', 'identity'], ['permission_status', 'unknown'], ['watch_state', 'unknown']]) {
    for (const invalid of [[valid], { value: valid }, 0, null]) assert.equal(isBrandReview(withConditions({ [field]: invalid })), false, field)
  }
})
