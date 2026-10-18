import { ORGANISATION_PEOPLE_AREAS } from './organisationPeopleContract.js'
import { validComparisonDate } from './alternativeComparisons.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const states = new Set(['unknown','planned','reported_in_place','needs_change','mixed','not_applicable'])
const evidence = row => exact(row, ['evidence_status','linked_evidence']) && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence, 20)
  && (row.evidence_status === 'unlinked' ? row.linked_evidence.length === 0 : row.evidence_status === 'unavailable' ? true : row.linked_evidence.length > 0)
function validArea(area) { return exact(area, ['status','reported_state','observation_on','source_review','individual_records_processed','employment_classification_made','automated_people_decision_made'])
  && ['planned','needs_review'].includes(area.status) && states.has(area.reported_state) && (area.observation_on === null || validComparisonDate(area.observation_on)) && evidence(area.source_review)
  && area.individual_records_processed === false && area.employment_classification_made === false && area.automated_people_decision_made === false }
function validReview(value) { return exact(value, ['status','areas','organisation_scope','accountable_role','review_on','individual_records_processed','employment_classification_made','automated_people_decision_made','quantitative_people_metrics_calculated'])
  && ['not_provided','needs_input','needs_review'].includes(value.status) && object(value.areas) && Object.keys(value.areas).every(area => ORGANISATION_PEOPLE_AREAS.includes(area) && validArea(value.areas[area]))
  && (value.organisation_scope === null || typeof value.organisation_scope === 'string') && (value.accountable_role === null || typeof value.accountable_role === 'string')
  && (value.review_on === null || validComparisonDate(value.review_on)) && value.individual_records_processed === false && value.employment_classification_made === false
  && value.automated_people_decision_made === false && value.quantitative_people_metrics_calculated === false }
export function isOrganisationPeopleReview(value) {
  const wrapper = ['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
  const common = ['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','organisation_people_review']
  return exact(value, wrapper) && value.kind === 'organisation_people' && (value.evaluated_on === null || validComparisonDate(value.evaluated_on))
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length && (value.next_item_id === null || value.items.some(row => row.id === value.next_item_id))
    && value.items.every(row => exact(row, common) && typeof row.id === 'string' && typeof row.title === 'string' && ['needs_input','needs_review'].includes(row.status)
      && typeof row.next_action === 'string' && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string') && object(row.field_errors)
      && evidence({ evidence_status:row.evidence_status, linked_evidence:row.linked_evidence }) && isStrategyDependencyReview(row.dependency_review) && validReview(row.organisation_people_review))
}
