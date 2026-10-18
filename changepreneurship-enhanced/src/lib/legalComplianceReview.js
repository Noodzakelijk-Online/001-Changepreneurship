import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const recordTypes = new Set(['plan', 'reported_obligation', 'reported_review'])
const areas = new Set(['unknown', 'entity_and_registration', 'tax_and_accounting', 'employment_and_work', 'permits_and_sector_rules', 'products_and_consumers', 'contracts_and_partners', 'data_and_privacy', 'intellectual_property', 'environment_and_safety', 'trade_and_cross_border', 'governance_and_reporting', 'other'])
const applicability = new Set(['unknown', 'potentially_relevant', 'confirmed_by_responsible_human', 'not_applicable_by_responsible_human', 'disputed_or_unclear'])
const states = new Set(['unknown', 'researching', 'planned', 'in_progress', 'reported_complete', 'changed', 'overdue_reported', 'disputed'])

function validSource(value) {
  return exact(value, ['evidence_status', 'linked_evidence']) && EVIDENCE_STATUSES.includes(value.evidence_status)
    && isEvidenceRecords(value.linked_evidence, 20)
    && (value.evidence_status === 'unlinked' ? value.linked_evidence.length === 0 : value.evidence_status === 'unavailable' || value.linked_evidence.length > 0)
}

export function isLegalComplianceReview(value) {
  const keys = ['status', 'record_type', 'requirement_area', 'declared_applicability', 'declared_state', 'venture_scope_defined', 'jurisdiction_scope_defined', 'authority_or_source_recorded', 'obligation_question_recorded', 'response_described', 'accountable_role_defined', 'due_on', 'reported_obligation', 'observation_on', 'review_on', 'review_due', 'source_review', 'obligation_applicability_determined', 'compliance_verified', 'filing_submitted', 'permit_authorized', 'legal_advice_provided']
  const booleans = keys.filter(key => !['status', 'record_type', 'requirement_area', 'declared_applicability', 'declared_state', 'due_on', 'observation_on', 'review_on', 'source_review'].includes(key))
  const validDate = value => value === null || (typeof value === 'string' && validComparisonDate(value))
  return exact(value, keys) && ['needs_input', 'needs_review'].includes(value.status) && recordTypes.has(value.record_type)
    && areas.has(value.requirement_area) && applicability.has(value.declared_applicability) && states.has(value.declared_state)
    && booleans.every(key => typeof value[key] === 'boolean') && validDate(value.due_on) && validDate(value.observation_on) && validDate(value.review_on)
    && validSource(value.source_review) && value.reported_obligation === (value.record_type !== 'plan')
    && ['obligation_applicability_determined', 'compliance_verified', 'filing_submitted', 'permit_authorized', 'legal_advice_provided'].every(key => value[key] === false)
}

export function isLegalComplianceResult(value) {
  const wrapper = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
  const common = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status', 'linked_evidence', 'dependency_review', 'legal_compliance_review']
  return exact(value, wrapper) && value.kind === 'legal_compliance' && validComparisonDate(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row, common) && identity(row.id) && typeof row.title === 'string'
      && ['needs_input', 'needs_review'].includes(row.status) && typeof row.next_action === 'string'
      && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string') && object(row.field_errors)
      && Object.values(row.field_errors).every(error => typeof error === 'string')
      && validSource({ evidence_status: row.evidence_status, linked_evidence: row.linked_evidence })
      && isStrategyDependencyReview(row.dependency_review) && isLegalComplianceReview(row.legal_compliance_review))
}
