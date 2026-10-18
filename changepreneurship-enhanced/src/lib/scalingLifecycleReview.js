import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const validDate = value => value === null || (typeof value === 'string' && validComparisonDate(value))
const recordTypes = new Set(['plan', 'reported_transition', 'reported_review'])
const phases = new Set(['unknown', 'exploring', 'starting', 'operating', 'growing', 'established', 'adapting', 'pausing', 'transitioning', 'winding_down'])
const intents = new Set(['unknown', 'grow', 'maintain', 'pivot', 'pause', 'recover', 'transfer_or_succeed', 'wind_down', 'close_or_exit', 'not_applicable'])
const states = new Set(['unknown', 'considering', 'proposed', 'planned', 'reported_in_progress', 'reported_completed', 'reported_deferred', 'reported_cancelled'])

function validSource(value) {
  return exact(value, ['evidence_status', 'linked_evidence']) && EVIDENCE_STATUSES.includes(value.evidence_status)
    && isEvidenceRecords(value.linked_evidence, 20)
    && (value.evidence_status === 'unlinked' ? value.linked_evidence.length === 0 : value.evidence_status === 'unavailable' || value.linked_evidence.length > 0)
}

export function isScalingLifecycleReview(value) {
  const keys = ['status', 'record_type', 'lifecycle_phase', 'transition_intent', 'transition_state', 'scope_defined', 'decision_conditions_described', 'sequence_described', 'capacity_considered', 'operating_model_change_described', 'guardrails_described', 'continuity_described', 'reported_transition', 'observation_on', 'review_on', 'review_due', 'source_review', 'growth_rate_calculated', 'lifecycle_stage_assigned', 'transition_recommended', 'transition_executed', 'exit_authorized', 'outcome_verified']
  const booleans = keys.filter(key => !['status', 'record_type', 'lifecycle_phase', 'transition_intent', 'transition_state', 'observation_on', 'review_on', 'source_review'].includes(key))
  return exact(value, keys) && ['needs_input', 'needs_review'].includes(value.status) && recordTypes.has(value.record_type)
    && phases.has(value.lifecycle_phase) && intents.has(value.transition_intent) && states.has(value.transition_state)
    && booleans.every(key => typeof value[key] === 'boolean') && validDate(value.observation_on) && validDate(value.review_on)
    && validSource(value.source_review) && value.reported_transition === (value.record_type !== 'plan')
    && ['growth_rate_calculated', 'lifecycle_stage_assigned', 'transition_recommended', 'transition_executed', 'exit_authorized', 'outcome_verified'].every(key => value[key] === false)
}

export function isScalingLifecycleResult(value) {
  const wrapper = ['kind', 'items', 'evaluated_on', 'next_item_id', 'malformed', 'launch_authorized']
  const common = ['id', 'title', 'status', 'issues', 'field_errors', 'next_action', 'evidence_status', 'linked_evidence', 'dependency_review', 'scaling_lifecycle_review']
  return exact(value, wrapper) && value.kind === 'scaling_lifecycle' && validComparisonDate(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row, common) && identity(row.id) && typeof row.title === 'string'
      && ['needs_input', 'needs_review'].includes(row.status) && typeof row.next_action === 'string'
      && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string') && object(row.field_errors)
      && Object.values(row.field_errors).every(error => typeof error === 'string')
      && validSource({ evidence_status: row.evidence_status, linked_evidence: row.linked_evidence })
      && isStrategyDependencyReview(row.dependency_review) && isScalingLifecycleReview(row.scaling_lifecycle_review))
}
