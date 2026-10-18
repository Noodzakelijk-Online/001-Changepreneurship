import { isProblemOptions } from './discoveryDraft.js'

// Public saved facts only. Unknown/private keys never become reviewable evidence.
export const VALUE_PREVIEW_FIELDS = [
  'title', 'target_stakeholder', 'stakeholder_job', 'value_promise',
  'functional_benefits', 'economic_benefits', 'emotional_benefits', 'social_benefits', 'impact_benefits',
  'pain_relievers', 'gain_creators', 'differentiators', 'points_of_parity', 'points_of_difference',
  'reason_to_believe', 'supporting_proof', 'positioning_statement', 'category_position', 'brand_promise',
  'claims', 'claim_substantiation', 'value_proposition_tests', 'alternative_context', 'test_stage',
  'test_hypothesis', 'test_method', 'test_measure', 'test_decision_rule', 'observed_result',
  'finding', 'finding_reason', 'observed_on', 'review_on', 'applicability', 'evidence_status', 'customer_status',
]
export const VALUE_CONTEXT_FIELDS = ['current_state', 'desired_state', 'accountable_owner', 'key_assumption']
const ENUMS = {
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'],
  test_stage: ['unknown', 'planned', 'running', 'observed'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'],
  customer_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'],
}
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const validLinks = (links, numeric) => Array.isArray(links) && links.length <= (numeric ? 20 : 50)
  && links.every(link => object(link) && Object.keys(link).every(key => ['id', 'basis'].includes(key))
    && (numeric ? Number.isSafeInteger(link.id) && link.id > 0 && link.id <= 2_147_483_647 : typeof link.id === 'string' && /^[a-zA-Z0-9_-]{1,80}$/.test(link.id))
    && typeof link.basis === 'string' && /^[a-f0-9]{64}$/.test(link.basis))
  && new Set(links.map(link => link.id)).size === links.length

export function isValueOptions(options) {
  return isProblemOptions(options) && options.length <= 50 && options.every(option => ['current', 'needs_review'].includes(option.status)
    && object(option.preview) && option.preview.id === option.id && option.preview.title === option.title
    && VALUE_PREVIEW_FIELDS.every(key => typeof option.preview[key] === 'string')
    && Object.entries(ENUMS).every(([key, values]) => values.includes(option.preview[key]))
    && object(option.preview.component_context)
    && VALUE_CONTEXT_FIELDS.every(key => typeof option.preview.component_context[key] === 'string')
    && validLinks(option.preview.evidence_links, true) && validLinks(option.preview.customer_links, false))
}
export function valuePreviewFacts(preview) {
  return [...VALUE_CONTEXT_FIELDS.filter(key => typeof preview?.component_context?.[key] === 'string' && preview.component_context[key].trim())
    .map(key => [key, preview.component_context[key]]),
  ...VALUE_PREVIEW_FIELDS.filter(key => typeof preview?.[key] === 'string' && preview[key].trim()).map(key => [key, preview[key]])]
}
export function acknowledgeValue(links, option) {
  if (!isValueOptions([option])) return links
  const existing = links.some(link => link.id === option.id)
  if (!existing && links.length >= 50) return links
  const reviewed = { id: option.id, basis: option.basis }
  return existing ? links.map(link => link.id === option.id ? reviewed : link) : [...links, reviewed]
}
