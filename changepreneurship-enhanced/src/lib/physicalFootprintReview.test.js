import test from 'node:test'
import assert from 'node:assert/strict'
import { isPhysicalFootprintReview, isPhysicalFootprintResult } from './physicalFootprintReview.js'

const source = { evidence_status: 'unlinked', linked_evidence: [] }
const rowReview = {
  status: 'needs_review', record_type: 'plan', footprint_state: 'planned', setting_type: 'remote_or_distributed',
  scope_defined: true, geographic_scope_declared: true, site_reference_declared: false, control_context_declared: true,
  work_pattern_described: true, access_considered: true, resources_considered: true, continuity_context_described: true,
  reported_observation: false, observation_on: null, review_on: '2026-12-01', review_due: false, source_review: source,
  footprint_calculated: false, emissions_calculated: false, safety_verified: false,
  environmental_compliance_determined: false, site_address_collected: false,
}

test('physical footprint review accepts only a bounded non-certifying summary', () => {
  assert.equal(isPhysicalFootprintReview(rowReview), true)
  for (const key of ['footprint_calculated', 'emissions_calculated', 'safety_verified', 'environmental_compliance_determined', 'site_address_collected']) {
    assert.equal(isPhysicalFootprintReview({ ...rowReview, [key]: true }), false, key)
  }
  assert.equal(isPhysicalFootprintReview({ ...rowReview, reported_observation: true }), false)
  assert.equal(isPhysicalFootprintReview({ ...rowReview, private_address: 'unexpected' }), false)
})

test('physical footprint result validates exact public envelope and relation/source contracts', () => {
  const value = { kind: 'physical_footprint', items: [{ id: 'site', title: 'Distributed setup', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review the plan.',
    evidence_status: 'unlinked', linked_evidence: [], dependency_review: { status: 'not_provided', items: [] }, physical_footprint_review: rowReview }],
    evaluated_on: '2026-10-14', next_item_id: 'site', malformed: false, launch_authorized: false }
  assert.equal(isPhysicalFootprintResult(value), true)
  assert.equal(isPhysicalFootprintResult({ ...value, launch_authorized: true }), false)
  assert.equal(isPhysicalFootprintResult({ ...value, private_context: { concept_ids: ['secret'] } }), false)
})
