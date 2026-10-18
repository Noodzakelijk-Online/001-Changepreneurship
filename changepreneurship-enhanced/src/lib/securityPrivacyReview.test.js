import test from 'node:test'
import assert from 'node:assert/strict'
import { isSecurityPrivacyReview, isSecurityPrivacyResult } from './securityPrivacyReview.js'

const review = {
  status: 'needs_review', record_type: 'plan', scope_defined: true, objective_declared: true,
  safeguards_described: true, accountable_role_declared: true, warning_signal_described: true,
  response_and_recovery_described: true, reported_observation: false, observation_on: null,
  review_on: '2026-12-01', source_review: { evidence_status: 'unlinked', linked_evidence: [] },
  control_effectiveness_verified: false, privacy_compliance_determined: false,
  incident_response_executed: false, recovery_test_verified: false, security_readiness_certified: false,
}

test('security and continuity review accepts descriptive plans with explicit human boundaries', () => {
  assert.equal(isSecurityPrivacyReview(review), true)
})

test('security and continuity review rejects unverified or executed claims', () => {
  for (const key of ['control_effectiveness_verified', 'privacy_compliance_determined', 'incident_response_executed', 'recovery_test_verified', 'security_readiness_certified']) {
    assert.equal(isSecurityPrivacyReview({ ...review, [key]: true }), false, key)
  }
})

test('security and continuity review rejects unknown record types and malformed evidence or dates', () => {
  assert.equal(isSecurityPrivacyReview({ ...review, record_type: 'breach_certified' }), false)
  assert.equal(isSecurityPrivacyReview({ ...review, review_on: 'next month' }), false)
  assert.equal(isSecurityPrivacyReview({ ...review, source_review: { evidence_status: 'current', linked_evidence: [] } }), false)
  assert.equal(isSecurityPrivacyReview({ ...review, unexpected: true }), false)
})

test('result projection rejects malformed rows and keeps the component identity exact', () => {
  const result = { kind: 'security_privacy_resilience', evaluated_on: '2026-10-14', next_item_id: 'scope', malformed: false, launch_authorized: false,
    items: [{ id: 'scope', title: 'Customer service', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review scope.',
      evidence_status: 'unlinked', linked_evidence: [], dependency_review: { status: 'not_provided', items: [] }, security_privacy_review: review }] }
  assert.equal(isSecurityPrivacyResult(result), true)
  assert.equal(isSecurityPrivacyResult({ ...result, kind: 'risk_control_audit' }), false)
  assert.equal(isSecurityPrivacyResult({ ...result, items: [{ ...result.items[0], issues: 'unsafe' }] }), false)
})
