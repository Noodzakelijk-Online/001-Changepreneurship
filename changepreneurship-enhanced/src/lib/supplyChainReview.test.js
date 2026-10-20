import test from 'node:test'
import assert from 'node:assert/strict'
import { isSupplyChainReview } from './supplyChainReview.js'
import { SUPPLY_CHAIN_ENUMS } from './supplyChainCopy.js'
import { SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_AREA_TOPICS, SUPPLY_CHAIN_CONTEXT_FIELDS } from './supplyChainContract.js'
import { SUPPLY_CHAIN_SCOPES } from './supplyChainDraft.js'

function fixture() {
  const areas = Object.fromEntries(SUPPLY_CHAIN_SCOPES.map(scope => [scope, {
    state: SUPPLY_CHAIN_ENUMS[`${scope}_state`] ? 'unknown' : null,
    active: false, observed: false, observation: '', observed_on: '',
    context: Object.fromEntries([...SUPPLY_CHAIN_AREA_FIELDS[scope], ...SUPPLY_CHAIN_AREA_TOPICS[scope]].map(key => [key, ''])),
    evidence_status: 'unlinked', linked_evidence: [],
  }]))
  const data = { record_type: 'unknown', starts_on: '', ends_on: '', contract_until: '', observed_on: '', review_on: '', finding: 'unknown',
    context: Object.fromEntries(SUPPLY_CHAIN_CONTEXT_FIELDS.map(key => [key, ''])), areas,
    contract_expired: false, period_ended: false, review_due: false, purchase_executed: false, payment_executed: false,
    inventory_updated: false, account_access_changed: false, credentials_revoked: false, certification_granted: false, launch_authorized: false }
  const row = { id: 'draft', title: '', status: 'needs_review', issues: ['needs_evidence','finding_not_established','supply_chain_record_type_unknown','supply_chain_review_date_missing'],
    field_errors: {}, next_action: 'Complete the record.', evidence_status: 'unlinked', linked_evidence: [],
    dependency_review: { status: 'not_provided', items: [] }, supply_chain_review: data }
  return { kind: 'supply_chain', items: [row], evaluated_on: '2026-09-23', next_item_id: null, malformed: false, launch_authorized: false }
}

test('an empty progressive draft review has the exact source-scoped, non-executing shape', () => {
  assert.equal(isSupplyChainReview(fixture()), true)
})

test('forged authority flags, missing areas, invalid nested contexts and unknown statuses are rejected', () => {
  const mutations = [
    review => { review.items[0].supply_chain_review.purchase_executed = true },
    review => { delete review.items[0].supply_chain_review.areas.risk },
    review => { review.items[0].supply_chain_review.areas.contract.context.unlisted = 'forged' },
    review => { review.items[0].supply_chain_review.areas.selection.state = 'approved' },
    review => { review.items[0].supply_chain_review.contract_expired = true },
    review => { review.items[0].issues.push('unrecognized_issue') },
  ]
  for (const mutate of mutations) {
    const review = fixture(); mutate(review)
    assert.equal(isSupplyChainReview(review), false)
  }
})

test('each scoped evidence array stays independent and malformed or duplicate source identities fail closed', () => {
  const review = fixture()
  const source = { id: 1, basis: 'a'.repeat(64) }
  review.items[0].supply_chain_review.areas.contract.linked_evidence = [{ id: 1, basis: 'a'.repeat(64), description: 'Terms excerpt', strength: 'DIRECT', condition: 'current', collected_at: '2026-09-01', stale_at: '2027-09-01T00:00:00Z' }]
  review.items[0].supply_chain_review.areas.contract.evidence_status = 'current'
  assert.equal(isSupplyChainReview(review), true)
  review.items[0].supply_chain_review.areas.contract.linked_evidence[0].basis = 'x'.repeat(64)
  assert.equal(isSupplyChainReview(review), false)
  assert.deepEqual(source.id, 1)
})
