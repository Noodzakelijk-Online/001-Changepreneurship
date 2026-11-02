import { QUALITY_AREAS } from './qualityManagementDraft.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const date = value => value === '' || validComparisonDate(value)
const states = new Set(['unknown','planned','reported_effective','needs_change','mixed','not_applicable'])
const evidence = row => exact(row, ['evidence_status','linked_evidence']) && EVIDENCE_STATUSES.includes(row.evidence_status)
  && isEvidenceRecords(row.linked_evidence, 20)
  && (row.evidence_status === 'unlinked' ? row.linked_evidence.length === 0
    : row.evidence_status === 'unavailable' ? true
      : row.linked_evidence.length > 0 && (row.evidence_status !== 'current' || row.linked_evidence.every(item =>
        item.condition === 'current' && ['DIRECT','BEHAVIORAL'].includes(item.strength) && item.collected_at !== null && item.stale_at !== null)))

function validArea(area) {
  return exact(area, ['status','reported_state','observation_on','source_review','execution_authorized','certification_claimed'])
    && ['planned','needs_review'].includes(area.status) && states.has(area.reported_state)
    && (area.observation_on === null || date(area.observation_on)) && evidence(area.source_review)
    && area.execution_authorized === false && area.certification_claimed === false
}
function validQuality(value) {
  const keys = ['status','areas','quality_scope','accountable_owner','observed_areas','quality_management_system_certified','requirements_confirmed','approval_or_release_authorized']
  return exact(value, keys) && ['not_provided','needs_input','needs_review'].includes(value.status)
    && object(value.areas) && Object.keys(value.areas).every(area => QUALITY_AREAS.includes(area) && validArea(value.areas[area]))
    && (value.quality_scope === null || typeof value.quality_scope === 'string')
    && (value.accountable_owner === null || typeof value.accountable_owner === 'string')
    && Array.isArray(value.observed_areas) && value.observed_areas.every(area => QUALITY_AREAS.includes(area))
    && new Set(value.observed_areas).size === value.observed_areas.length
    && value.quality_management_system_certified === false && value.requirements_confirmed === false && value.approval_or_release_authorized === false
}

export function isQualityManagementReview(value) {
  const wrapper = ['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
  const common = ['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','quality_management_review']
  return exact(value, wrapper) && value.kind === 'quality_management' && date(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row, common) && identity(row.id) && typeof row.title === 'string'
      && ['needs_input','needs_review'].includes(row.status) && typeof row.next_action === 'string'
      && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string')
      && object(row.field_errors) && Object.entries(row.field_errors).every(([key,error]) => /^[a-z_]+$/.test(key) && typeof error === 'string')
      && evidence({ evidence_status:row.evidence_status, linked_evidence:row.linked_evidence })
      && isStrategyDependencyReview(row.dependency_review) && validQuality(row.quality_management_review))
}
