import test from 'node:test'
import assert from 'node:assert/strict'
import { isMarketingReview } from './marketingReview.js'
const source = { id: 1, basis: 'a'.repeat(64), description: 'Activity-specific observation', condition: 'current', strength: 'DIRECT', collected_at: '2026-09-01', stale_at: '2099-01-01T00:00:00Z' }
const conditions = { activity_state: 'planned', communication_mode: 'public_audience', contact_status: 'not_applicable', stop_state: 'unknown', starts_on: '2026-09-01', ends_on: '2026-09-30', observed_on: '', contact_until: '', stop_observed_on: '', review_on: '2099-01-01', contact_basis: '', contact_scope: 'Public information only', contact_origin: '', planned_budget: 'EUR 1,000 forecast', reported_spend: 'USD 300 reported', budget_scope: 'Separate reported contexts; no conversion', stop_observation: '', contact_expired: false, review_due: false, send_authorized: false, monitoring_active: false, budget_executed: false }
const row = { id: 'activity', title: 'Proposed activity', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review the proposed activity.', evidence_status: 'current', linked_evidence: [source], dependency_review: { status: 'not_provided', items: [] }, marketing_review: conditions }
const review = { kind: 'marketing', malformed: false, launch_authorized: false, evaluated_on: '2026-09-20', next_item_id: 'activity', items: [row] }
const withConditions = (patch, rowPatch = {}) => ({ ...review, items: [{ ...row, ...rowPatch, marketing_review: { ...conditions, ...patch } }] })

test('marketing review accepts bounded plans and partial drafts without executing money or contact', () => {
  assert.equal(Object.keys(conditions).length, 22)
  assert.equal(isMarketingReview(review), true)
  assert.equal(isMarketingReview({ ...review, items: [], next_item_id: null }), true)
  assert.equal(isMarketingReview(withConditions({}, { status: 'needs_input', field_errors: { objective: 'Describe it.' }, evidence_status: 'unlinked', linked_evidence: [] })), true)
  for (const key of Object.keys(conditions)) { const missing = { ...conditions }; delete missing[key]; assert.equal(isMarketingReview({ ...review, items: [{ ...row, marketing_review: missing }] }), false, key) }
  assert.equal(conditions.planned_budget, 'EUR 1,000 forecast')
  assert.equal(conditions.reported_spend, 'USD 300 reported')
})

test('marketing successful responses reject extra keys and attempted sending, budget or monitoring authority', () => {
  for (const patch of [{ send_authorized: true }, { monitoring_active: true }, { budget_executed: true }, { publication_authorized: true }, { contact_expired: 'false' }, { reported_spend: 300 }, { contact_basis: null }]) assert.equal(isMarketingReview(withConditions(patch)), false)
  assert.equal(isMarketingReview({ ...review, hidden_score: 100 }), false)
  assert.equal(isMarketingReview({ ...review, items: [{ ...row, hidden_score: 100 }] }), false)
  assert.equal(isMarketingReview(withConditions({}, { status: 'approved' })), false)
  assert.equal(isMarketingReview(withConditions({}, { issues: ['automatic_send'] })), false)
})

test('all four marketing enums require actual strings and reject coercible arrays', () => {
  for (const [field, valid] of [['activity_state', 'planned'], ['communication_mode', 'public_audience'], ['contact_status', 'not_applicable'], ['stop_state', 'unknown']]) {
    for (const invalid of [[valid], { value: valid }, 0, null, 'unrecognized']) assert.equal(isMarketingReview(withConditions({ [field]: invalid })), false, field)
  }
})

test('contact restrictions, withdrawal and expiry cannot disappear behind current source status', () => {
  assert.equal(isMarketingReview(withConditions({ contact_status: 'reported_basis', contact_basis: 'Reported participant choice', contact_origin: 'Recorded request' })), true)
  assert.equal(isMarketingReview(withConditions({ contact_status: 'withdrawn' }, { issues: ['marketing_contact_withdrawn'] })), true)
  assert.equal(isMarketingReview(withConditions({ contact_status: 'withdrawn' })), false)
  assert.equal(isMarketingReview(withConditions({ contact_status: 'restricted' }, { issues: ['marketing_contact_restricted'] })), true)
  assert.equal(isMarketingReview(withConditions({ contact_status: 'restricted' })), false)
  const expired = { contact_until: '2026-09-20', contact_expired: true }
  assert.equal(isMarketingReview(withConditions(expired, { issues: ['marketing_contact_expired'] })), true)
  assert.equal(isMarketingReview(withConditions({ ...expired, contact_expired: false })), false)
  assert.equal(isMarketingReview(withConditions(expired)), false)
  assert.equal(isMarketingReview(withConditions({ communication_mode: 'direct_contact' })), false)
  assert.equal(isMarketingReview(withConditions({ communication_mode: 'direct_contact' }, { issues: ['marketing_contact_status_incompatible'] })), true)
})

test('marketing planned windows reject reversed or missing dates without the matching review conditions', () => {
  assert.equal(isMarketingReview(withConditions({ ends_on: '2026-08-31' })), false)
  assert.equal(isMarketingReview(withConditions({ ends_on: '2026-08-31' }, { status: 'needs_input', field_errors: { ends_on: 'Cannot precede start.' }, issues: ['marketing_window_reversed'] })), true)
  assert.equal(isMarketingReview(withConditions({ ends_on: '' }, { issues: ['marketing_window_missing'] })), true)
  assert.equal(isMarketingReview(withConditions({ ends_on: '' })), false)
  assert.equal(isMarketingReview(withConditions({ starts_on: '2026-02-30' })), false)
})

test('future reported results and review dates before results remain input errors', () => {
  assert.equal(isMarketingReview(withConditions({ observed_on: '2099-01-01' })), false)
  assert.equal(isMarketingReview(withConditions({ observed_on: '2099-01-01' }, { status: 'needs_input', field_errors: { observed_on: 'Cannot be future.' } })), true)
  const dates = { observed_on: '2026-09-10', review_on: '2026-09-01', review_due: true }
  assert.equal(isMarketingReview(withConditions(dates, { issues: ['review_due', 'marketing_review_due'] })), false)
  assert.equal(isMarketingReview(withConditions(dates, { status: 'needs_input', field_errors: { review_on: 'Cannot precede observation.' }, issues: ['review_due', 'marketing_review_due'] })), true)
})

test('stop observations and due dates request review without automatically completing or pausing an activity', () => {
  const due = { review_on: '2026-09-20', review_due: true }
  assert.equal(isMarketingReview(withConditions(due, { issues: ['marketing_review_due', 'review_due'] })), true)
  assert.equal(isMarketingReview(withConditions(due)), false)
  assert.equal(isMarketingReview(withConditions({ ...due, review_due: false })), false)
  assert.equal(isMarketingReview(withConditions({ stop_state: 'observed' })), false)
  assert.equal(isMarketingReview(withConditions({ stop_state: 'observed' }, { issues: ['marketing_stop_observed_reported'] })), true)
  const future = { stop_observed_on: '2099-01-01' }
  assert.equal(isMarketingReview(withConditions(future)), false)
  assert.equal(isMarketingReview(withConditions(future, { status: 'needs_input', field_errors: { stop_observed_on: 'Cannot be future.' }, issues: ['marketing_stop_observation_future'] })), true)
  const reversed = { stop_observed_on: '2026-09-10', review_on: '2026-09-01', review_due: true }
  assert.equal(isMarketingReview(withConditions(reversed, { status: 'needs_input', field_errors: { review_on: 'Cannot precede observation.' }, issues: ['marketing_review_due', 'review_due', 'marketing_stop_review_before_observation'] })), true)
  assert.equal(conditions.activity_state, 'planned')
})

test('marketing current evidence requires direct dated current sources for this activity', () => {
  for (const patch of [{ strength: 'DESK_RESEARCH' }, { condition: 'stale' }, { collected_at: null }, { stale_at: null }]) assert.equal(isMarketingReview(withConditions({}, { linked_evidence: [{ ...source, ...patch }] })), false)
  assert.equal(isMarketingReview(withConditions({}, { evidence_status: 'weak', linked_evidence: [{ ...source, strength: 'DESK_RESEARCH', condition: 'weak' }] })), true)
  assert.equal(isMarketingReview(withConditions({}, { evidence_status: 'unlinked' })), false)
})

test('direct contact cannot conceal an unconfirmed reported basis in a successful response', () => {
  const unknown = { communication_mode: 'direct_contact', contact_status: 'unknown' }
  assert.equal(isMarketingReview(withConditions(unknown)), false)
  assert.equal(isMarketingReview(withConditions(unknown, { issues: ['marketing_contact_basis_unconfirmed'] })), true)
  assert.equal(isMarketingReview(withConditions({}, { issues: ['marketing_contact_basis_unconfirmed'] })), false)
})

test('results before planned activity dates remain reviewable without rewriting timing or status', () => {
  const dates = { starts_on: '2026-09-21', ends_on: '2026-09-30', observed_on: '2026-09-01' }
  assert.equal(isMarketingReview(withConditions(dates)), false)
  assert.equal(isMarketingReview(withConditions(dates, { issues: ['marketing_result_before_start'] })), true)
  assert.equal(isMarketingReview(withConditions({ ...dates, activity_state: 'reported_completed' }, { issues: ['marketing_result_before_start', 'marketing_completion_before_end'] })), true)
  assert.equal(isMarketingReview(withConditions({ ...dates, activity_state: 'reported_completed' }, { issues: ['marketing_result_before_start'] })), false)
  assert.equal(isMarketingReview(withConditions({}, { issues: ['marketing_result_before_start'] })), false)
  assert.equal(isMarketingReview(withConditions({}, { issues: ['marketing_completion_before_end'] })), false)
  const hiddenResult = { ...dates, reported_spend: '' }
  assert.equal(isMarketingReview(withConditions(hiddenResult)), true, 'a date alone cannot invent a hidden reported result')
  assert.equal(isMarketingReview(withConditions(hiddenResult, { issues: ['marketing_result_before_start'] })), true, 'the saved result or finding may activate the check without appearing in this projection')
  assert.equal(dates.starts_on, '2026-09-21')
})
