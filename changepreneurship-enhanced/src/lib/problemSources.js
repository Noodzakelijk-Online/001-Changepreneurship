import { isProblemOptions } from './discoveryDraft.js'

export const PROBLEM_PREVIEW_FIELDS = [
  'title', 'problem_statement', 'opportunity_statement', 'affected_population', 'problem_owners',
  'root_causes', 'symptoms', 'problem_frequency', 'problem_severity', 'economic_consequences', 'social_consequences',
  'existing_coping_mechanisms', 'current_alternatives', 'unmet_needs', 'trigger_events', 'urgency', 'willingness_to_change',
  'barriers_to_resolution', 'opportunity_window', 'opportunity_opens_on', 'opportunity_closes_on',
  'evidence_of_problem', 'problem_assumptions', 'problem_solution_fit', 'finding', 'finding_reason', 'observed_on', 'review_on',
  'applicability', 'evidence_status',
]
export const PROBLEM_CONTEXT_FIELDS = ['current_state', 'desired_state', 'accountable_owner', 'key_assumption']
const ENUMS = {
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'],
}
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
export function isReviewableProblemOptions(options) {
  return isProblemOptions(options) && options.every(option => ['needs_review', 'current'].includes(option.status)
    && object(option.preview) && option.preview.id === option.id && option.preview.title === option.title
    && PROBLEM_PREVIEW_FIELDS.every(key => typeof option.preview[key] === 'string')
    && Object.entries(ENUMS).every(([key, values]) => values.includes(option.preview[key]))
    && object(option.preview.component_context)
    && PROBLEM_CONTEXT_FIELDS.every(key => typeof option.preview.component_context[key] === 'string')
    && Array.isArray(option.preview.evidence_links) && option.preview.evidence_links.length <= 20
    && option.preview.evidence_links.every(link => object(link) && Object.keys(link).every(key => ['id', 'basis'].includes(key))
      && Number.isSafeInteger(link.id) && link.id > 0 && link.id <= 2_147_483_647
      && typeof link.basis === 'string' && /^[a-f0-9]{64}$/.test(link.basis))
    && new Set(option.preview.evidence_links.map(link => link.id)).size === option.preview.evidence_links.length)
}
export function problemPreviewFacts(preview) {
  return [...PROBLEM_CONTEXT_FIELDS.filter(key => typeof preview?.component_context?.[key] === 'string' && preview.component_context[key].trim())
    .map(key => [key, preview.component_context[key]]),
  ...PROBLEM_PREVIEW_FIELDS.filter(key => typeof preview?.[key] === 'string' && preview[key].trim()).map(key => [key, preview[key]])]
}
