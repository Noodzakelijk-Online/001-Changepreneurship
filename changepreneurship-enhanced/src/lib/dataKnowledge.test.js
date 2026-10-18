import test from 'node:test'
import assert from 'node:assert/strict'
import { DATA_KNOWLEDGE_AREAS, DATA_KNOWLEDGE_AREA_LABELS, DATA_KNOWLEDGE_ENUMS } from './dataKnowledgeContract.js'
import { DATA_KNOWLEDGE_GROUP_FIELDS, DATA_KNOWLEDGE_SECTIONS, DATA_KNOWLEDGE_SECTIONS_NL } from './dataKnowledgeCopy.js'
import { DATA_KNOWLEDGE_SOURCE_FIELDS, dataKnowledgeEvidenceOccurrences } from './dataKnowledgeDraft.js'
import { isDataKnowledgeReview } from './dataKnowledgeReview.js'

test('data planning has five bilingual groups with 24 descriptive prompts', () => {
  assert.equal(DATA_KNOWLEDGE_AREAS.length, 5)
  assert.deepEqual(Object.keys(DATA_KNOWLEDGE_SECTIONS), DATA_KNOWLEDGE_AREAS)
  assert.deepEqual(Object.keys(DATA_KNOWLEDGE_SECTIONS_NL), DATA_KNOWLEDGE_AREAS)
  assert.equal(Object.values(DATA_KNOWLEDGE_GROUP_FIELDS).flat().filter(key => !key.endsWith('_state') && !key.endsWith('_observation') && !key.endsWith('_on') && !key.endsWith('_evidence_links') && key !== 'reviewed_on').length, 24)
  assert.equal(DATA_KNOWLEDGE_AREA_LABELS.ownership_and_stewardship[1], 'Eigenaarschap en beheer')
  assert.equal(DATA_KNOWLEDGE_ENUMS.quality_and_traceability_state.planned[1], 'Gepland')
})

test('source evidence is counted across scopes without reading founder data', () => {
  assert.equal(DATA_KNOWLEDGE_SOURCE_FIELDS.length, 5)
  assert.equal(dataKnowledgeEvidenceOccurrences({ items: [{ evidence_links: [1], purpose_and_boundaries_evidence_links: [2], lifecycle_and_review_evidence_links: [3, 4] }] }), 4)
  assert.equal(dataKnowledgeEvidenceOccurrences({ items: null }), 0)
})

test('strict review projection refuses data inspection, certification or executed retention claims', () => {
  const row = { id: 'plan', title: 'Data plan', status: 'needs_review', issues: [], field_errors: {}, next_action: 'Review the plan.', evidence_status: 'unlinked', linked_evidence: [], dependency_review: { status: 'not_provided', items: [] }, data_knowledge_review: { status: 'not_provided', areas: {}, venture_scope: null, accountable_role: null, review_on: null, dataset_or_personal_data_inspected: false, privacy_or_security_compliance_certified: false, data_quality_score_calculated: false, access_or_retention_action_executed: false } }
  const response = { kind: 'data_knowledge', items: [row], evaluated_on: '2026-09-23', next_item_id: 'plan', malformed: false, launch_authorized: false }
  assert.equal(isDataKnowledgeReview(response), true)
  assert.equal(isDataKnowledgeReview({ ...response, items: [{ ...row, data_knowledge_review: { ...row.data_knowledge_review, dataset_or_personal_data_inspected: true } }] }), false)
})
