import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const validDate = value => value === null || (typeof value === 'string' && validComparisonDate(value))
const recordTypes = new Set(['plan', 'reported_arrangement', 'reported_change'])
const states = new Set(['unknown', 'being_discussed', 'proposed', 'reported_agreed', 'under_review', 'disputed', 'ended'])

function validSource(value) {
  return exact(value, ['evidence_status', 'linked_evidence']) && EVIDENCE_STATUSES.includes(value.evidence_status)
    && isEvidenceRecords(value.linked_evidence, 20)
    && (value.evidence_status === 'unlinked' ? value.linked_evidence.length === 0
      : value.evidence_status === 'unavailable' || value.linked_evidence.length > 0)
}

export function isOwnershipRightsReview(value) {
  const keys = ['status', 'record_type', 'ownership_state', 'scope_defined', 'contributions_described',
    'economic_rights_described', 'decision_rights_described', 'change_terms_described',
    'reported_observation', 'observation_on', 'review_on', 'review_due', 'source_review',
    'legal_title_verified', 'agreement_execution_verified', 'cap_table_calculated', 'legal_entitlement_determined']
  const booleans = keys.filter(key => !['status', 'record_type', 'ownership_state', 'observation_on', 'review_on', 'source_review'].includes(key))
  return exact(value, keys) && ['needs_input', 'needs_review'].includes(value.status) && recordTypes.has(value.record_type)
    && states.has(value.ownership_state) && booleans.every(key => typeof value[key] === 'boolean')
    && validDate(value.observation_on) && validDate(value.review_on) && validSource(value.source_review)
    && value.legal_title_verified === false && value.agreement_execution_verified === false
    && value.cap_table_calculated === false && value.legal_entitlement_determined === false
    && value.reported_observation === (value.record_type !== 'plan')
}

export function isOwnershipRightsResult(value) {
  const wrapper = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
  const common = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status',
    'linked_evidence', 'dependency_review', 'ownership_review']
  return exact(value, wrapper) && value.kind === 'ownership_rights' && validComparisonDate(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row, common) && identity(row.id) && typeof row.title === 'string'
      && ['needs_input', 'needs_review'].includes(row.status) && typeof row.next_action === 'string'
      && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string')
      && object(row.field_errors) && Object.values(row.field_errors).every(error => typeof error === 'string')
      && validSource({ evidence_status: row.evidence_status, linked_evidence: row.linked_evidence })
      && isStrategyDependencyReview(row.dependency_review) && isOwnershipRightsReview(row.ownership_review))
}
