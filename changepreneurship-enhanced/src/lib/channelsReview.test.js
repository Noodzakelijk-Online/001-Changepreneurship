import test from 'node:test'
import assert from 'node:assert/strict'
import { isChannelsReview } from './channelsReview.js'
const source = { id: 1, basis: 'a'.repeat(64), description: 'Arrangement-specific observation', condition: 'current', strength: 'DIRECT', collected_at: '2026-09-01', stale_at: '2099-01-01T00:00:00Z' }
const conditions = { route_state: 'planned', distribution_mode: 'direct', access_status: 'reported_basis', availability_state: 'planned', conflict_state: 'unknown', starts_on: '2026-09-01', ends_on: '', observed_on: '', access_until: '2099-01-01', conflict_observed_on: '', review_on: '2099-01-01', access_basis: 'Reported own arrangement', access_scope: 'One route', access_origin: 'Owner statement', availability_scope: '', capacity_limits: '', access_needs: '', alternative_access: '', planned_costs: 'EUR 1,000 plan', reported_costs: 'USD 300 report', cost_scope: 'Separate reported contexts', reported_performance: '', conflict_observation: '', access_expired: false, review_due: false, connection_authorized: false, distribution_executed: false, monitoring_active: false }
const row = { id: 'route', title: 'Proposed route', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review the arrangement.', evidence_status: 'current', linked_evidence: [source], dependency_review: { status: 'not_provided', items: [] }, channels_review: conditions }
const review = { kind: 'channels', malformed: false, launch_authorized: false, evaluated_on: '2026-09-20', next_item_id: 'route', items: [row] }
const withConditions = (patch, rowPatch = {}) => ({ ...review, items: [{ ...row, ...rowPatch, channels_review: { ...conditions, ...patch } }] })

test('channels review accepts complete bounded projections and saveable partial input without execution', () => {
  assert.equal(Object.keys(conditions).length, 28)
  assert.equal(isChannelsReview(review), true)
  assert.equal(isChannelsReview({ ...review, items: [], next_item_id: null }), true)
  assert.equal(isChannelsReview(withConditions({}, { status: 'needs_input', field_errors: { route_purpose: 'Describe it.' }, evidence_status: 'unlinked', linked_evidence: [] })), true)
  for (const key of Object.keys(conditions)) { const missing = { ...conditions }; delete missing[key]; assert.equal(isChannelsReview({ ...review, items: [{ ...row, channels_review: missing }] }), false, key) }
})

test('channels rejects extra fields, forged execution flags and all five coercible enum values', () => {
  for (const patch of [{ connection_authorized: true }, { distribution_executed: true }, { monitoring_active: true }, { access_expired: 'false' }, { reported_costs: 300 }, { access_basis: null }, { private_score: 100 }]) assert.equal(isChannelsReview(withConditions(patch)), false)
  for (const [field, valid] of [['route_state', 'planned'], ['distribution_mode', 'direct'], ['access_status', 'reported_basis'], ['availability_state', 'planned'], ['conflict_state', 'unknown']]) {
    for (const invalid of [[valid], { value: valid }, 0, null, 'unrecognized']) assert.equal(isChannelsReview(withConditions({ [field]: invalid })), false, field)
  }
  assert.equal(isChannelsReview({ ...review, private_score: 100 }), false)
  assert.equal(isChannelsReview({ ...review, items: [{ ...row, private_score: 100 }] }), false)
})

test('reported access rights remain separate from availability and expiry includes the end date', () => {
  const available = { availability_state: 'reported_available', access_status: 'withdrawn' }
  assert.equal(isChannelsReview(withConditions(available, { issues: ['channels_access_withdrawn'] })), true)
  assert.equal(isChannelsReview(withConditions(available)), false)
  assert.equal(isChannelsReview(withConditions({ access_status: 'restricted' }, { issues: ['channels_access_restricted'] })), true)
  assert.equal(isChannelsReview(withConditions({ access_status: 'unknown' })), false)
  const expired = { access_until: '2026-09-20', access_expired: true }
  assert.equal(isChannelsReview(withConditions(expired, { issues: ['channels_access_expired'] })), true)
  assert.equal(isChannelsReview(withConditions(expired)), false)
  assert.equal(isChannelsReview(withConditions({ ...expired, access_expired: false })), false)
  assert.equal(isChannelsReview(withConditions({ distribution_mode: 'indirect', access_status: 'not_applicable' })), false)
  assert.equal(isChannelsReview(withConditions({ distribution_mode: 'indirect', access_status: 'not_applicable' }, { issues: ['channels_access_status_incompatible'] })), true)
  assert.equal(available.availability_state, 'reported_available')
})

test('suspended or retired routes and limited availability retain explicit review conditions', () => {
  assert.equal(isChannelsReview(withConditions({ route_state: 'suspended' })), false)
  assert.equal(isChannelsReview(withConditions({ route_state: 'suspended' }, { issues: ['channels_route_suspended'] })), true)
  assert.equal(isChannelsReview(withConditions({ route_state: 'retired' }, { issues: ['channels_route_retired'] })), true)
  assert.equal(isChannelsReview(withConditions({ availability_state: 'limited' }, { issues: ['channels_availability_limited'] })), true)
  assert.equal(isChannelsReview(withConditions({ availability_state: 'limited' })), false)
  assert.equal(isChannelsReview(withConditions({ availability_state: 'unavailable' }, { issues: ['channels_availability_unavailable'] })), true)
})

test('channel end dates remain optional while reversed windows require correctable input errors', () => {
  assert.equal(isChannelsReview(withConditions({ ends_on: '' })), true)
  assert.equal(isChannelsReview(withConditions({ starts_on: '' })), false)
  assert.equal(isChannelsReview(withConditions({ starts_on: '' }, { issues: ['channels_start_missing'] })), true)
  assert.equal(isChannelsReview(withConditions({ ends_on: '2026-08-31' })), false)
  assert.equal(isChannelsReview(withConditions({ ends_on: '2026-08-31' }, { status: 'needs_input', field_errors: { ends_on: 'Cannot precede start.' }, issues: ['channels_window_reversed'] })), true)
  assert.equal(isChannelsReview(withConditions({ starts_on: '2026-02-30' })), false)
})

test('reported observations outside the route window remain saveable timing reviews without inferred hidden findings', () => {
  const before = { observed_on: '2026-08-01' }
  assert.equal(isChannelsReview(withConditions(before)), false)
  assert.equal(isChannelsReview(withConditions(before, { issues: ['channels_observation_before_start'] })), true)
  const after = { ends_on: '2026-09-05', observed_on: '2026-09-10' }
  assert.equal(isChannelsReview(withConditions(after)), false)
  assert.equal(isChannelsReview(withConditions(after, { issues: ['channels_observation_after_end'] })), true)
  assert.equal(isChannelsReview(withConditions({}, { issues: ['channels_observation_before_start'] })), false)
  const hidden = { ...before, reported_costs: '' }
  assert.equal(isChannelsReview(withConditions(hidden)), true)
  assert.equal(isChannelsReview(withConditions(hidden, { issues: ['channels_observation_before_start'] })), true)
})

test('future observations and reversed review dates cannot hide behind a current evidence label', () => {
  assert.equal(isChannelsReview(withConditions({ observed_on: '2099-01-01' })), false)
  assert.equal(isChannelsReview(withConditions({ observed_on: '2099-01-01' }, { status: 'needs_input', field_errors: { observed_on: 'Cannot be future.' } })), true)
  const dates = { observed_on: '2026-09-10', review_on: '2026-09-01', review_due: true }
  assert.equal(isChannelsReview(withConditions(dates, { issues: ['review_due', 'channels_review_due'] })), false)
  assert.equal(isChannelsReview(withConditions(dates, { status: 'needs_input', field_errors: { review_on: 'Cannot precede observation.' }, issues: ['review_due', 'channels_review_due'] })), true)
})

test('conflict observations need their own dates and evidence even if the reported state remains unknown', () => {
  assert.equal(isChannelsReview(withConditions({ conflict_observation: 'Reported tension' })), false)
  assert.equal(isChannelsReview(withConditions({ conflict_observation: 'Reported tension' }, { issues: ['channels_conflict_observation_missing'] })), true)
  const conflict = { conflict_observation: 'Reported tension', conflict_observed_on: '2026-09-01', conflict_state: 'observed' }
  assert.equal(isChannelsReview(withConditions(conflict, { issues: ['channels_conflict_observed_reported'] })), true)
  assert.equal(isChannelsReview(withConditions(conflict)), false)
  assert.equal(isChannelsReview(withConditions(conflict, { issues: ['channels_conflict_observed_reported'], evidence_status: 'unlinked', linked_evidence: [] })), false)
  assert.equal(isChannelsReview(withConditions(conflict, { issues: ['channels_conflict_observed_reported', 'channels_conflict_needs_evidence'], evidence_status: 'unlinked', linked_evidence: [] })), true)
  const future = { conflict_observation: 'Reported tension', conflict_observed_on: '2099-01-01' }
  assert.equal(isChannelsReview(withConditions(future)), false)
  assert.equal(isChannelsReview(withConditions(future, { status: 'needs_input', field_errors: { conflict_observed_on: 'Cannot be future.' }, issues: ['channels_conflict_observation_future'] })), true)
})

test('channels current source status rejects weak, undated and stale sources without doing financial arithmetic', () => {
  for (const patch of [{ strength: 'DESK_RESEARCH' }, { condition: 'stale' }, { collected_at: null }, { stale_at: null }]) assert.equal(isChannelsReview(withConditions({}, { linked_evidence: [{ ...source, ...patch }] })), false)
  assert.equal(isChannelsReview(withConditions({}, { evidence_status: 'weak', linked_evidence: [{ ...source, strength: 'DESK_RESEARCH', condition: 'weak' }] })), true)
  assert.equal(conditions.planned_costs, 'EUR 1,000 plan')
  assert.equal(conditions.reported_costs, 'USD 300 report')
})
