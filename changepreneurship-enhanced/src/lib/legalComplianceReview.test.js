import test from 'node:test'
import assert from 'node:assert/strict'
import { isLegalComplianceReview, isLegalComplianceResult } from './legalComplianceReview.js'

const source = { evidence_status: 'unlinked', linked_evidence: [] }
const rowReview = {
  status: 'needs_review', record_type: 'plan', requirement_area: 'permits_and_sector_rules', declared_applicability: 'unknown', declared_state: 'researching',
  venture_scope_defined: true, jurisdiction_scope_defined: true, authority_or_source_recorded: true, obligation_question_recorded: true,
  response_described: false, accountable_role_defined: true, due_on: null, reported_obligation: false, observation_on: null,
  review_on: '2026-12-01', review_due: false, source_review: source, obligation_applicability_determined: false,
  compliance_verified: false, filing_submitted: false, permit_authorized: false, legal_advice_provided: false,
}

test('legal review accepts declared scope but rejects fabricated legal determinations', () => {
  assert.equal(isLegalComplianceReview(rowReview), true)
  for (const key of ['obligation_applicability_determined', 'compliance_verified', 'filing_submitted', 'permit_authorized', 'legal_advice_provided']) {
    assert.equal(isLegalComplianceReview({ ...rowReview, [key]: true }), false, key)
  }
  assert.equal(isLegalComplianceReview({ ...rowReview, declared_applicability: 'legally_required' }), false)
  assert.equal(isLegalComplianceReview({ ...rowReview, private_legal_advice: 'secret' }), false)
})

test('legal result is exactly bounded and keeps typed source/relation contracts', () => {
  const value = { kind: 'legal_compliance', items: [{ id: 'permit-question', title: 'Check activity requirements', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Ask the responsible role to check the official source.', evidence_status: 'unlinked', linked_evidence: [], dependency_review: { status: 'not_provided', items: [] }, legal_compliance_review: rowReview }], evaluated_on: '2026-10-14', next_item_id: 'permit-question', malformed: false, launch_authorized: false }
  assert.equal(isLegalComplianceResult(value), true)
  assert.equal(isLegalComplianceResult({ ...value, launch_authorized: true }), false)
  assert.equal(isLegalComplianceResult({ ...value, private_context: { legal_frameworks: ['hidden'] } }), false)
})
