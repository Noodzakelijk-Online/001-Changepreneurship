import test from 'node:test'
import assert from 'node:assert/strict'
import { IP_INNOVATION_AREAS } from './ipInnovationContract.js'
import { IP_INNOVATION_SOURCE_FIELDS, ipInnovationEvidenceOccurrences } from './ipInnovationDraft.js'
import { isIpInnovationReview } from './ipInnovationReview.js'

test('IP innovation scope has five progressive areas and independent evidence fields', () => {
  assert.equal(IP_INNOVATION_AREAS.length, 5)
  assert.deepEqual(IP_INNOVATION_SOURCE_FIELDS, IP_INNOVATION_AREAS.map(area => `${area}_evidence_links`))
  assert.equal(ipInnovationEvidenceOccurrences({ items: [{ evidence_links: [1], knowledge_and_rights_evidence_links: [2, 3] }] }), 3)
  assert.equal(ipInnovationEvidenceOccurrences({ items: null }), 0)
})

test('review contract rejects legal determinations and malformed areas', () => {
  const review = { status: 'needs_review', areas: { innovation_direction: { status: 'planned', reported_state: 'planned', source_review: { evidence_status: 'unlinked', linked_evidence: [] }, ownership_or_rights_determined: false, patentability_or_clearance_assessed: false, legal_advice_provided: false, filing_or_commercial_action_executed: false } }, ownership_or_rights_determined: false, patentability_or_clearance_assessed: false, legal_advice_provided: false, filing_or_commercial_action_executed: false }
  assert.equal(isIpInnovationReview(review), true)
  assert.equal(isIpInnovationReview({ ...review, patentability_or_clearance_assessed: true }), false)
  assert.equal(isIpInnovationReview({ ...review, areas: { invented: review.areas.innovation_direction } }), false)
})
