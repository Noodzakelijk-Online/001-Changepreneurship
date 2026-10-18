import { validComparisonDate } from './alternativeComparisons.js'
export const STRATEGY_RELATION_TYPES = ['depends_on', 'informed_by', 'conflicts_with']
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const basis = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
const CONTEXTS = { capabilities_assets: { component: 'capabilities_assets', register: 'capabilities_assets_register' }, operations: { component: 'operations_delivery', register: 'operations_register' }, supply_chain: { component: 'supply_chain', register: 'supply_chain_register' }, quality_management: { component: 'quality_management', register: 'quality_management_register' }, organisation_people: { component: 'organisation_people', register: 'organisation_people_register' }, value_streams: { component: 'value_streams', register: 'value_streams_register' }, strategy: { component: 'strategic_choices', register: 'strategy_register' }, advantage: { component: 'competitive_advantage', register: 'advantage_register' }, economic: { component: 'economic_model', register: 'economic_register' }, brand: { component: 'brand_narrative', register: 'brand_register' }, marketing: { component: 'marketing_demand', register: 'marketing_register' }, channels: { component: 'channels_distribution', register: 'channels_register' }, sales: { component: 'sales_operations', register: 'sales_register' }, customer_success: { component: 'customer_success', register: 'customer_success_register' }, external_relationships: { component: 'external_relationships', register: 'external_relationship_register' }, governance_decisions: { component: 'governance_decisions', register: 'governance_decisions_register' }, security_privacy_resilience: { component: 'security_privacy_resilience', register: 'security_privacy_resilience_register' }, ownership_rights: { component: 'ownership_rights', register: 'ownership_rights_register' }, physical_footprint: { component: 'physical_footprint', register: 'physical_footprint_register' }, scaling_lifecycle: { component: 'scaling_lifecycle', register: 'scaling_lifecycle_register' }, legal_compliance: { component: 'legal_compliance', register: 'legal_compliance_register' }, ethics_impact_sustainability: { component: 'ethics_impact_sustainability', register: 'ethics_impact_register' }, industry_modules: { component: 'industry_modules', register: 'industry_modules_register' } }
export function dependencySourceContext(kind) { return Object.hasOwn(CONTEXTS, kind) ? CONTEXTS[kind] : null }
export function dependencyInputFromComponents(components, kind = 'strategy') {
  const context = dependencySourceContext(kind)
  if (!context || !Array.isArray(components)) return null
  const matches = components.filter(row => row?.id === context.component)
  const inputs = matches.length === 1 && matches[0].inputs
  const registers = Array.isArray(inputs) ? inputs.filter(row => row?.key === context.register) : []
  return registers.length === 1 && strategyDependencyOptionsValid(registers[0], kind) ? registers[0] : null
}
export function strategyRelationIdsValid(value) {
  return Array.isArray(value) && value.length <= 50 && value.every(identity) && new Set(value).size === value.length
}
export function strategyDependencyOptionsValid(input, kind = 'strategy') {
  const context = dependencySourceContext(kind)
  return !!context && object(input) && input.key === context.register && input.register_type === kind && typeof input.dependency_connections_writable === 'boolean'
    && Number.isSafeInteger(input.dependency_malformed_count) && input.dependency_malformed_count >= 0
    && Array.isArray(input.dependency_options) && input.dependency_options.length <= 50
    && new Set(input.dependency_options.map(row => row?.id)).size === input.dependency_options.length
    && input.dependency_options.every(row => object(row) && identity(row.id) && STRATEGY_RELATION_TYPES.includes(row.type)
      && identity(row.target_component_id) && row.target_component_id !== context.component
      && typeof row.rationale === 'string' && row.rationale.trim() && row.rationale.length <= 2000 && validComparisonDate(row.review_on)
      && basis(row.reviewed_basis) && (row.current_basis === null || basis(row.current_basis))
      && ['current', 'needs_review'].includes(row.status) && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string')
      && (row.current_basis === null ? row.target_title === null && row.status === 'needs_review' && row.issues.includes('target_unavailable') : typeof row.target_title === 'string')
      && (row.type !== 'conflicts_with' || (row.status === 'needs_review' && row.issues.includes('reported_conflict')))
      && (row.status !== 'current' || (row.current_basis === row.reviewed_basis && row.issues.length === 0)))
}
export function toggleStrategyDependency(ids, id, selected) {
  if (!strategyRelationIdsValid(ids) || !identity(id)) return ids
  if (selected) return ids.includes(id) || ids.length >= 50 ? ids : [...ids, id]
  return ids.filter(value => value !== id)
}
export function isStrategyDependencyReview(value) {
  return object(value) && ['not_provided', 'needs_review'].includes(value.status) && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && value.status === (value.items.length ? 'needs_review' : 'not_provided')
    && value.items.every(row => object(row) && identity(row.id) && ['current', 'needs_review', 'unavailable'].includes(row.status)
      && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string')
      && (row.status !== 'current' || (row.issues.length === 0 && typeof row.target_title === 'string' && row.type !== 'conflicts_with'))
      && (row.type !== 'conflicts_with' || (row.status === 'needs_review' && row.issues.includes('reported_conflict')))
      && (row.status === 'unavailable' ? row.type === null && row.target_component_id === null && row.target_title === null && row.issues.includes('dependency_unavailable')
        : STRATEGY_RELATION_TYPES.includes(row.type) && identity(row.target_component_id) && (typeof row.target_title === 'string' || row.target_title === null)))
}
