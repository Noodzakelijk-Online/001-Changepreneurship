import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const recordTypes = new Set(['plan', 'reported_concern', 'reported_review', 'reported_outcome'])
const areas = new Set(['unknown', 'people_and_rights', 'environment_and_community', 'products_and_services', 'suppliers_and_partners', 'access_and_inclusion', 'claims_and_measurement', 'other'])
const relevance = new Set(['unknown', 'potentially_relevant', 'declared_by_responsible_human', 'disputed_or_unclear'])
const states = new Set(['unknown', 'planned', 'in_progress', 'reported_addressed', 'changed', 'unresolved', 'mixed'])
const source = value => exact(value, ['evidence_status', 'linked_evidence']) && EVIDENCE_STATUSES.includes(value.evidence_status)
  && isEvidenceRecords(value.linked_evidence, 20) && (value.evidence_status === 'unlinked' ? value.linked_evidence.length === 0 : value.evidence_status === 'unavailable' || value.linked_evidence.length > 0)

export function isEthicsImpactReview(value) {
  const keys = ['status', 'record_type', 'focus_area', 'declared_relevance', 'declared_state', 'venture_scope_defined', 'affected_groups_described', 'effect_described', 'input_described', 'response_described', 'accountable_role_defined', 'intended_outcome_described', 'measure_described', 'reported_observation', 'observation_on', 'review_on', 'review_due', 'source_review', 'impact_calculated', 'positive_impact_verified', 'rights_assessed', 'supplier_certified', 'consent_established']
  return exact(value, keys) && ['needs_input', 'needs_review'].includes(value.status) && recordTypes.has(value.record_type) && areas.has(value.focus_area)
    && relevance.has(value.declared_relevance) && states.has(value.declared_state)
    && keys.filter(key => !['status', 'record_type', 'focus_area', 'declared_relevance', 'declared_state', 'observation_on', 'review_on', 'source_review'].includes(key)).every(key => typeof value[key] === 'boolean')
    && [value.observation_on, value.review_on].every(date => date === null || validComparisonDate(date)) && source(value.source_review)
    && ['impact_calculated', 'positive_impact_verified', 'rights_assessed', 'supplier_certified', 'consent_established'].every(key => value[key] === false)
}

export function isEthicsImpactResult(value) {
  const wrapper = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
  const rowKeys = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status', 'linked_evidence', 'dependency_review', 'ethics_impact_review']
  return exact(value, wrapper) && value.kind === 'ethics_impact_sustainability' && validComparisonDate(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (typeof value.next_item_id === 'string' && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row, rowKeys) && typeof row.id === 'string' && typeof row.title === 'string'
      && ['needs_input', 'needs_review'].includes(row.status) && typeof row.next_action === 'string' && Array.isArray(row.issues)
      && object(row.field_errors) && source({ evidence_status: row.evidence_status, linked_evidence: row.linked_evidence })
      && isStrategyDependencyReview(row.dependency_review) && isEthicsImpactReview(row.ethics_impact_review))
}
