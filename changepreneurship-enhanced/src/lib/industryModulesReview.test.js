import test from 'node:test'
import assert from 'node:assert/strict'
import { isIndustryModulesReview, isIndustryModulesResult } from './industryModulesReview.js'
import { INDUSTRY_COMPONENT_PRESENTATION } from './industryModulesCopy.js'

test('industry component presentation follows the selected language', () => {
  assert.match(INDUSTRY_COMPONENT_PRESENTATION.en.title, /Industry/)
  assert.match(INDUSTRY_COMPONENT_PRESENTATION.nl.title, /Branche/)
  assert.notEqual(INDUSTRY_COMPONENT_PRESENTATION.en.outcome, INDUSTRY_COMPONENT_PRESENTATION.nl.outcome)
})

const industryReview = {
  status: 'needs_review', record_type: 'plan', declared_state: 'needs_specialist_review',
  industry_scope_defined: true, geography_scope_defined: true, activity_scope_defined: true,
  specialist_question_defined: true, source_recorded: true, accountable_role_defined: true,
  specialist_role_recorded: false, reported_review: false, observation_on: null, review_on: '2026-12-01',
  review_due: false, source_review: { evidence_status: 'unlinked', linked_evidence: [] }, sector_requirements_determined: false, legal_compliance_verified: false,
  safety_assessed: false, operation_authorized: false,
}

test('industry review accepts routed questions but never sector determinations', () => {
  assert.equal(isIndustryModulesReview(industryReview), true)
  for (const key of ['sector_requirements_determined', 'legal_compliance_verified', 'safety_assessed', 'operation_authorized']) {
    assert.equal(isIndustryModulesReview({ ...industryReview, [key]: true }), false, key)
  }
  assert.equal(isIndustryModulesReview({ ...industryReview, declared_state: 'compliant' }), false)
})

test('industry review result keeps relation, identity, and report contracts bounded', () => {
  const value = { kind: 'industry_modules', items: [{ id: 'sector-review', title: 'Specialist review', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Ask the responsible specialist.', evidence_status: 'unlinked', linked_evidence: [], dependency_review: { status: 'not_provided', items: [] }, industry_modules_review: industryReview }], evaluated_on: '2026-10-14', next_item_id: 'sector-review', malformed: false, launch_authorized: false }
  assert.equal(isIndustryModulesResult(value), true)
  assert.equal(isIndustryModulesResult({ ...value, launch_authorized: true }), false)
  assert.equal(isIndustryModulesResult({ ...value, private_sector_rulebook: ['secret'] }), false)
})
