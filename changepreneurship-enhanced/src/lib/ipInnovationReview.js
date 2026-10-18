import { IP_INNOVATION_AREAS } from './ipInnovationContract.js'

export function isIpInnovationReview(value) {
  return Boolean(value && typeof value === 'object' && !Array.isArray(value)
    && ['not_provided', 'needs_review', 'needs_input'].includes(value.status)
    && value.areas && typeof value.areas === 'object' && !Array.isArray(value.areas)
    && Object.keys(value.areas).every(key => IP_INNOVATION_AREAS.includes(key))
    && Object.values(value.areas).every(area => area && typeof area === 'object'
      && ['planned', 'needs_review'].includes(area.status)
      && ['unknown', 'planned', 'reported_in_place', 'needs_change', 'mixed', 'not_applicable'].includes(area.reported_state)
      && area.source_review && typeof area.source_review.evidence_status === 'string'
      && Array.isArray(area.source_review.linked_evidence)
      && ['ownership_or_rights_determined', 'patentability_or_clearance_assessed', 'legal_advice_provided', 'filing_or_commercial_action_executed'].every(key => area[key] === false))
    && ['ownership_or_rights_determined', 'patentability_or_clearance_assessed', 'legal_advice_provided', 'filing_or_commercial_action_executed'].every(key => value[key] === false))
}
