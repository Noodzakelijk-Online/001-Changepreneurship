import { validComparisonDate } from './alternativeComparisons.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const states = new Set(['unknown', 'potentially_relevant', 'needs_specialist_review', 'routed_to_legal_or_risk', 'not_relevant_by_responsible_human', 'disputed_or_unclear'])
const validDate = value => value === null || (typeof value === 'string' && validComparisonDate(value))
const validSource = value => exact(value, ['evidence_status', 'linked_evidence']) && EVIDENCE_STATUSES.includes(value.evidence_status)
  && isEvidenceRecords(value.linked_evidence, 20)
  && (value.evidence_status === 'unlinked' ? value.linked_evidence.length === 0 : value.evidence_status === 'unavailable' || value.linked_evidence.length > 0)

export function isIndustryModulesReview(value) {
  const keys = ['status', 'record_type', 'declared_state', 'industry_scope_defined', 'geography_scope_defined', 'activity_scope_defined', 'specialist_question_defined', 'source_recorded', 'accountable_role_defined', 'specialist_role_recorded', 'reported_review', 'observation_on', 'review_on', 'review_due', 'source_review', 'sector_requirements_determined', 'legal_compliance_verified', 'safety_assessed', 'operation_authorized']
  const flags = keys.filter(key => !['status', 'record_type', 'declared_state', 'observation_on', 'review_on', 'source_review'].includes(key))
  return exact(value, keys) && ['needs_input', 'needs_review'].includes(value.status)
    && ['plan', 'reported_review'].includes(value.record_type) && states.has(value.declared_state)
    && flags.every(key => typeof value[key] === 'boolean') && validDate(value.observation_on) && validDate(value.review_on) && validSource(value.source_review)
    && value.reported_review === (value.record_type === 'reported_review')
    && ['sector_requirements_determined', 'legal_compliance_verified', 'safety_assessed', 'operation_authorized'].every(key => value[key] === false)
}

export function isIndustryModulesResult(value) {
  const wrapper = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
  const rowKeys = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status', 'linked_evidence', 'dependency_review', 'industry_modules_review']
  return exact(value, wrapper) && value.kind === 'industry_modules' && validComparisonDate(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row, rowKeys) && identity(row.id) && typeof row.title === 'string'
      && ['needs_input', 'needs_review'].includes(row.status) && typeof row.next_action === 'string'
      && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string') && object(row.field_errors)
      && Object.values(row.field_errors).every(error => typeof error === 'string')
      && isStrategyDependencyReview(row.dependency_review) && isIndustryModulesReview(row.industry_modules_review))
}
