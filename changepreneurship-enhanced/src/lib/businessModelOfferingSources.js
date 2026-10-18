import { isProblemOptions } from './discoveryDraft.js'

export const OFFERING_PREVIEW_FIELDS = [
  'title', 'products', 'services', 'platforms', 'experiences', 'content', 'marketplaces', 'memberships', 'licences', 'data_products',
  'physical_products', 'digital_products', 'hybrid_offerings', 'product_variants', 'service_packages', 'features', 'capabilities', 'deliverables', 'skus', 'bundles',
  'service_levels', 'warranties', 'guarantees', 'documentation', 'accessibility', 'localisation', 'product_lifecycle', 'product_roadmap', 'versioning', 'deprecation_and_retirement',
  'lifecycle_stage', 'release_version', 'acceptance_criteria', 'delivery_constraints', 'support_plan', 'transition_plan', 'retirement_on',
  'finding', 'finding_reason', 'observed_on', 'review_on', 'applicability', 'evidence_status', 'value_status',
]
export const OFFERING_CONTEXT_FIELDS = ['current_state', 'desired_state', 'accountable_owner', 'key_assumption']
const ENUMS = {
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  finding: ['unknown', 'supports', 'mixed', 'contradicts'], lifecycle_stage: ['unknown', 'planned', 'pilot', 'active', 'deprecating', 'retired'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'], value_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'],
}
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const validLinks = (links, numeric) => Array.isArray(links) && links.length <= (numeric ? 20 : 50)
  && links.every(link => object(link) && Object.keys(link).every(key => ['id', 'basis'].includes(key))
    && (numeric ? Number.isSafeInteger(link.id) && link.id > 0 && link.id <= 2_147_483_647 : typeof link.id === 'string' && /^[a-zA-Z0-9_-]{1,80}$/.test(link.id))
    && typeof link.basis === 'string' && /^[a-f0-9]{64}$/.test(link.basis))
  && new Set(links.map(link => link.id)).size === links.length
export function isOfferingOptions(options) {
  return isProblemOptions(options) && options.length <= 50 && options.every(option => ['current', 'needs_review'].includes(option.status)
    && object(option.preview) && option.preview.id === option.id && option.preview.title === option.title
    && OFFERING_PREVIEW_FIELDS.every(key => typeof option.preview[key] === 'string')
    && Object.entries(ENUMS).every(([key, values]) => values.includes(option.preview[key]))
    && object(option.preview.component_context) && OFFERING_CONTEXT_FIELDS.every(key => typeof option.preview.component_context[key] === 'string')
    && validLinks(option.preview.evidence_links, true) && validLinks(option.preview.value_links, false)
    && (!['deprecating', 'retired'].includes(option.preview.lifecycle_stage) || option.status === 'needs_review'))
}
export function offeringPreviewFacts(preview) {
  return [...OFFERING_CONTEXT_FIELDS.filter(key => typeof preview?.component_context?.[key] === 'string' && preview.component_context[key].trim()).map(key => [key, preview.component_context[key]]),
    ...OFFERING_PREVIEW_FIELDS.filter(key => typeof preview?.[key] === 'string' && preview[key].trim()).map(key => [key, preview[key]])]
}
export function acknowledgeOffering(links, option) {
  if (!isOfferingOptions([option])) return links
  const existing = links.some(link => link.id === option.id)
  if (!existing && links.length >= 50) return links
  const reviewed = { id: option.id, basis: option.basis }
  return existing ? links.map(link => link.id === option.id ? reviewed : link) : [...links, reviewed]
}
