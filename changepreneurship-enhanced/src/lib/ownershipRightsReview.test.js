import test from 'node:test'
import assert from 'node:assert/strict'
import { isOwnershipRightsReview, isOwnershipRightsResult } from './ownershipRightsReview.js'

const review = {
  status: 'needs_review', record_type: 'plan', ownership_state: 'proposed', scope_defined: true,
  contributions_described: true, economic_rights_described: true, decision_rights_described: true,
  change_terms_described: true, reported_observation: false, observation_on: null,
  review_on: '2026-12-01', review_due: false,
  source_review: { evidence_status: 'unlinked', linked_evidence: [] },
  legal_title_verified: false, agreement_execution_verified: false,
  cap_table_calculated: false, legal_entitlement_determined: false,
}

test('ownership review accepts a descriptive plan while making non-determination explicit', () => {
  assert.equal(isOwnershipRightsReview(review), true)
})

test('ownership review rejects legal, signature, cap-table or entitlement claims', () => {
  for (const key of ['legal_title_verified', 'agreement_execution_verified', 'cap_table_calculated', 'legal_entitlement_determined']) {
    assert.equal(isOwnershipRightsReview({ ...review, [key]: true }), false, key)
  }
})

test('ownership review rejects malformed report state, evidence and dates', () => {
  assert.equal(isOwnershipRightsReview({ ...review, record_type: 'certified' }), false)
  assert.equal(isOwnershipRightsReview({ ...review, ownership_state: 'verified' }), false)
  assert.equal(isOwnershipRightsReview({ ...review, reported_observation: true }), false)
  assert.equal(isOwnershipRightsReview({ ...review, review_on: 'not a date' }), false)
  assert.equal(isOwnershipRightsReview({ ...review, source_review: { evidence_status: 'current', linked_evidence: [] } }), false)
  assert.equal(isOwnershipRightsReview({ ...review, unknown: true }), false)
})

test('ownership result projection preserves component identity and strictly validates rows', () => {
  const result = { kind: 'ownership_rights', evaluated_on: '2026-10-14', next_item_id: 'founders', malformed: false, launch_authorized: false,
    items: [{ id: 'founders', title: 'Founder arrangement', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review the scope.',
      evidence_status: 'unlinked', linked_evidence: [], dependency_review: { status: 'not_provided', items: [] }, ownership_review: review }] }
  assert.equal(isOwnershipRightsResult(result), true)
  assert.equal(isOwnershipRightsResult({ ...result, kind: 'governance_decisions' }), false)
  assert.equal(isOwnershipRightsResult({ ...result, items: [{ ...result.items[0], issues: 'unsafe' }] }), false)
})
