import test from 'node:test'
import assert from 'node:assert/strict'
import { isEthicsImpactReview, isEthicsImpactResult } from './ethicsImpactReview.js'

const rowReview = { status: 'needs_review', record_type: 'plan', focus_area: 'people_and_rights', declared_relevance: 'potentially_relevant', declared_state: 'planned',
  venture_scope_defined: true, affected_groups_described: true, effect_described: true, input_described: false, response_described: true,
  accountable_role_defined: true, intended_outcome_described: true, measure_described: false, reported_observation: false, observation_on: null,
  review_on: '2026-12-01', review_due: false, source_review: { evidence_status: 'unlinked', linked_evidence: [] }, impact_calculated: false,
  positive_impact_verified: false, rights_assessed: false, supplier_certified: false, consent_established: false }

test('ethics and impact contract rejects unsupported assessments or certification', () => {
  assert.equal(isEthicsImpactReview(rowReview), true)
  for (const key of ['impact_calculated', 'positive_impact_verified', 'rights_assessed', 'supplier_certified', 'consent_established']) {
    assert.equal(isEthicsImpactReview({ ...rowReview, [key]: true }), false, key)
  }
  assert.equal(isEthicsImpactReview({ ...rowReview, declared_relevance: 'verified' }), false)
})

test('ethics result envelope stays bounded to typed reports and founder-facing review', () => {
  const value = { kind: 'ethics_impact_sustainability', items: [{ id: 'access-plan', title: 'Review access', status: 'needs_review', issues: [], field_errors: {},
    next_action: 'Ask affected users what could make access safer.', evidence_status: 'unlinked', linked_evidence: [],
    dependency_review: { status: 'not_provided', items: [] }, ethics_impact_review: rowReview }], evaluated_on: '2026-10-14', next_item_id: 'access-plan', malformed: false, launch_authorized: false }
  assert.equal(isEthicsImpactResult(value), true)
  assert.equal(isEthicsImpactResult({ ...value, launch_authorized: true }), false)
  assert.equal(isEthicsImpactResult({ ...value, items: [{ ...value.items[0], ethics_impact_review: { ...rowReview, private_frameworks: ['hidden'] } }] }), false)
})
