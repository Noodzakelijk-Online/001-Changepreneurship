import { isProblemOptions } from './discoveryDraft.js'
import { MARKET_CONTEXT, MARKET_AMOUNTS, marketEstimateView } from './marketEstimate.js'
import { validComparisonDate } from './alternativeComparisons.js'

export const MARKET_PREVIEW_FIELDS = ['title', 'market_definition', 'category_definition', 'market_boundaries', 'tam_scope', 'sam_scope', 'som_scope', 'market_segments', 'market_size', 'growth_rate', 'demand_drivers', 'demand_constraints', 'buying_frequency', 'market_maturity', 'seasonality', 'geographic_variation', 'customer_concentration', 'market_accessibility', 'route_to_market_availability', 'pricing_norms', 'market_standards', 'category_language', 'market_evidence', 'adoption_curve', 'emerging_opportunities', 'observed_demand', 'observation_method', 'observation_limits', 'finding', 'finding_reason', 'observed_on', 'review_on', 'applicability', 'evidence_status', 'customer_status']
export const MARKET_COMPONENT_CONTEXT = ['current_state', 'desired_state', 'accountable_owner', 'key_assumption']
export const MARKET_ESTIMATE_FIELDS = ['unit', ...MARKET_CONTEXT, ...MARKET_AMOUNTS]
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const ENUMS = {
  finding: ['unknown', 'supports', 'mixed', 'contradicts'],
  applicability: ['active_internally', 'partner_provided', 'outsourced', 'automated', 'planned', 'experimenting', 'deliberately_deferred', 'not_applicable', 'unknown'],
  evidence_status: ['unlinked', 'unavailable', 'stale', 'undated', 'weak', 'changed', 'current'], customer_status: ['unlinked', 'unavailable', 'changed', 'needs_review', 'current'],
}
const linksValid = (links, numeric) => Array.isArray(links) && links.length <= (numeric ? 20 : 50) && new Set(links.map(link => link?.id)).size === links.length
  && links.every(link => object(link) && Object.keys(link).every(key => ['id', 'basis'].includes(key)) && typeof link.basis === 'string' && /^[a-f0-9]{64}$/.test(link.basis)
    && (numeric ? Number.isSafeInteger(link.id) && link.id > 0 && link.id <= 2147483647 : typeof link.id === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(link.id)))
export function isMarketOptions(options) {
  return isProblemOptions(options) && options.length <= 50 && options.every(option => {
    if (!['current', 'needs_review'].includes(option.status) || !object(option.preview)) return false
    const preview = option.preview
    const estimate = marketEstimateView(preview.market_estimate)
    return preview.id === option.id && preview.title === option.title && MARKET_PREVIEW_FIELDS.every(key => typeof preview[key] === 'string' && preview[key].length <= 2000)
      && ['observed_on', 'review_on'].every(key => validComparisonDate(preview[key]))
      && Object.entries(ENUMS).every(([key, choices]) => choices.includes(preview[key]))
      && object(preview.component_context) && MARKET_COMPONENT_CONTEXT.every(key => typeof preview.component_context[key] === 'string')
      && object(preview.market_estimate) && !estimate.needsRepair && estimate.invalidFields.length === 0
      && (Object.keys(preview.market_estimate).length === 0 || MARKET_ESTIMATE_FIELDS.every(key => Object.hasOwn(preview.market_estimate, key)))
      && linksValid(preview.evidence_links, true) && linksValid(preview.customer_links, false)
  })
}
export function marketPreviewFacts(preview) {
  return [...MARKET_COMPONENT_CONTEXT.filter(key => typeof preview?.component_context?.[key] === 'string' && preview.component_context[key].trim()).map(key => [key, preview.component_context[key]]),
    ...MARKET_PREVIEW_FIELDS.filter(key => typeof preview?.[key] === 'string' && preview[key].trim()).map(key => [key, preview[key]])]
}
export function acknowledgeMarket(links, option) {
  if (!isMarketOptions([option])) return links
  const existing = links.some(link => link.id === option.id)
  if (!existing && links.length >= 50) return links
  const reference = { id: option.id, basis: option.basis }
  return existing ? links.map(link => link.id === option.id ? reference : link) : [...links, reference]
}
