import { isProblemOptions } from './discoveryDraft.js'

// Only founder-owned facts are displayed. Unknown/private response keys are
// never promoted into source evidence or rendered as framework instructions.
export const CUSTOMER_PREVIEW_FIELDS = [
  'title', 'customer_segments', 'ideal_customer_profiles', 'users', 'beneficiaries', 'personas',
  'buyers', 'decision_makers', 'economic_buyers', 'budget_holders', 'payers', 'funding_model', 'funding_logic',
  'willingness_to_pay', 'ability_to_pay', 'influencers', 'gatekeepers', 'blockers', 'referrers',
  'jobs_to_be_done', 'needs', 'pains', 'gains', 'behaviour_patterns', 'customer_context',
  'decision_criteria', 'purchase_process', 'adoption_barriers', 'switching_costs', 'customer_journey',
  'accessibility_requirements', 'customer_rights', 'segment_attractiveness', 'segment_priority',
  'finding', 'finding_reason', 'observed_on', 'review_on', 'evidence_status', 'problem_status', 'applicability',
]
export const CUSTOMER_CONTEXT_FIELDS = ['current_state', 'desired_state', 'accountable_owner', 'key_assumption']
// Match normalized backend coverage, discovery and evidence-review contracts.
// Unknown schema values are not equivalent to the canonical 'unknown' choice.
const PREVIEW_ENUMS = {
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'],
  funding_model: ['unknown', 'commercial', 'noncommercial', 'mixed'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'],
  problem_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'],
}
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const linksValid = (values, numeric) => Array.isArray(values) && values.every(link => object(link)
  && Object.keys(link).every(key => ['id', 'basis'].includes(key))
  && (numeric ? Number.isSafeInteger(link.id) && link.id > 0 : typeof link.id === 'string' && /^[a-zA-Z0-9_-]{1,80}$/.test(link.id))
  && typeof link.basis === 'string' && /^[a-f0-9]{64}$/.test(link.basis))
  && new Set(values.map(link => link.id)).size === values.length
export function isCustomerOptions(value) {
  return isProblemOptions(value) && value.every(option => ['needs_input', 'needs_review', 'current'].includes(option.status)
    && object(option.preview)
    && option.preview.id === option.id && option.preview.title === option.title
    && ['title', 'customer_segments', 'evidence_status', 'problem_status'].every(key => typeof option.preview[key] === 'string')
    && object(option.preview.component_context)
    && CUSTOMER_CONTEXT_FIELDS.every(key => typeof option.preview.component_context[key] === 'string')
    && typeof option.preview.applicability === 'string'
    && linksValid(option.preview.evidence_links, true) && linksValid(option.preview.problem_links, false)
    && Object.entries(PREVIEW_ENUMS).every(([key, allowed]) => allowed.includes(option.preview[key]))
    && CUSTOMER_PREVIEW_FIELDS.every(key => typeof option.preview[key] === 'string'))
}
export function customerPreviewFacts(preview) {
  return [...CUSTOMER_CONTEXT_FIELDS.filter(key => typeof preview?.component_context?.[key] === 'string' && preview.component_context[key].trim())
    .map(key => [key, preview.component_context[key]]),
  ...CUSTOMER_PREVIEW_FIELDS.filter(key => typeof preview?.[key] === 'string' && preview[key].trim()).map(key => [key, preview[key]])]
}
export function acknowledgeCustomer(links, option) {
  if (!isCustomerOptions([option])) return links
  const existing = links.some(link => link.id === option.id)
  if (!existing && links.length >= 50) return links
  const current = { id: option.id, basis: option.basis }
  return existing ? links.map(link => link.id === option.id ? current : link) : [...links, current]
}
