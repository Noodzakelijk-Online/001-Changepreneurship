const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[a-zA-Z0-9_-]{1,80}$/.test(value)
const basis = value => typeof value === 'string' && /^[a-f0-9]{64}$/.test(value)
const OPTIONAL_OFFERING_FORMATS = new Set(['platforms', 'experiences', 'content', 'marketplaces', 'memberships', 'licences', 'data_products', 'physical_products', 'digital_products', 'hybrid_offerings'])
const OPTIONAL_PLATFORM_FIELDS = new Set(['platform_sides', 'network_effects', 'marketplace_mechanics'])
const OPTIONAL_STRATEGY_SCOPE = new Set(['target_market', 'beachhead_segment', 'geographic_scope', 'product_scope', 'customer_scope', 'position_in_value_chain'])
const OPTIONAL_ADVANTAGE_COMPARISON = new Set(['rival_availability', 'observed_difference'])
const OPTIONAL_ADVANTAGE_MECHANISMS = new Set(['scale_advantage', 'trust_advantage', 'location_advantage', 'learning_curves', 'switching_costs', 'network_effects', 'community', 'ecosystem_position', 'regulatory_advantage', 'capital_advantage'])
const OPTIONAL_ECONOMIC_USAGE = new Set(['usage_unit', 'metering_method', 'conversion_rule'])
const OPTIONAL_ECONOMIC_ADJUSTMENTS = new Set(['price_floors_and_ceilings', 'minimum_charge', 'free_allowances', 'discounts', 'commissions', 'commission_base', 'rebates', 'refunds'])
const OPTIONAL_BRAND_IDENTITY = new Set(['brand_identity', 'brand_architecture', 'name_and_visual_identity', 'narrative', 'tone_of_voice', 'employer_brand'])
const OPTIONAL_BRAND_REPUTATION = new Set(['reputation', 'trust_signals', 'credibility', 'thought_leadership', 'social_proof', 'testimonials', 'case_studies'])
const OPTIONAL_MARKETING_AUDIENCE = new Set(['market_research', 'segmentation', 'targeting'])
const OPTIONAL_MARKETING_CHANNELS = new Set(['search_and_discovery', 'advertising', 'public_relations', 'events', 'community_marketing', 'partnerships', 'referral_marketing', 'lifecycle_marketing'])
const OPTIONAL_OPERATIONS_SCOPE = new Set(['production', 'service_delivery', 'fulfilment', 'starts_on', 'ends_on'])
const OPTIONAL_OPERATIONS_QUANTITIES = new Set(['scheduling', 'capacity', 'demand_planning', 'resource_planning', 'work_allocation', 'facilities', 'equipment', 'inventory', 'logistics', 'demand_units', 'capacity_units', 'reporting_window', 'demand_basis', 'planning_assumptions'])
const OPTIONAL_OPERATIONS_CONTROLS = new Set(['operational_controls', 'control_state', 'control_scope', 'control_owner', 'control_method', 'control_condition', 'control_observation', 'control_observed_on', 'exception_handling', 'exception_trigger', 'exception_observation', 'response_plan', 'response_owner', 'operational_documentation', 'document_reference', 'version_label'])
const OPTIONAL_OPERATIONS_OBSERVED = new Set(['observed_output_units', 'observed_work_hours', 'measurement_method', 'observation_limits'])
const OPTIONAL_VALUE_STREAM_SCOPE = new Set(['process_category', 'variant_scope', 'end_to_end_value_streams', 'customer_facing_processes', 'management_processes', 'support_processes', 'process_owners'])
const OPTIONAL_VALUE_STREAM_FLOW = new Set(['inputs_and_outputs', 'input_acceptance', 'output_acceptance', 'hand_offs', 'handoff_condition'])
const OPTIONAL_VALUE_STREAM_DOCUMENT = new Set(['standard_operating_procedures', 'process_documentation', 'document_state', 'version_label', 'document_reference', 'document_owner', 'document_reviewer', 'review_basis', 'review_scope', 'document_reviewed_on', 'effective_on', 'ends_on'])
const OPTIONAL_VALUE_STREAM_AUTOMATION = new Set(['automation_scope', 'automation_system', 'prerequisite_permissions', 'human_review_boundary', 'failure_condition', 'fallback_owner'])
const OPTIONAL_CUSTOMER_ACCEPTANCE = new Set(['process_state', 'version_scope', 'customer_acceptance', 'acceptance_state', 'acceptance_criteria', 'acceptance_approver', 'acceptance_scope', 'acceptance_origin', 'acceptance_on', 'acceptance_until'])
const OPTIONAL_CUSTOMER_SETUP = new Set(['implementation', 'configuration', 'training', 'customer_education', 'implementation_steps', 'entry_conditions', 'exit_conditions', 'handoff_owner', 'handoff_context', 'activation_criteria', 'adoption_criteria'])
const OPTIONAL_CUSTOMER_RELATIONSHIP = new Set(['retention', 'churn_prevention', 'upselling_and_cross_selling', 'customer_advocacy', 'reference_customers'])
const OPTIONAL_SALES_FORMATS = new Set(['self_service_sales', 'inside_sales', 'field_sales', 'enterprise_sales', 'partner_sales'])
const OPTIONAL_SALES_PROCESS = new Set(['territories', 'quotas', 'sales_enablement'])
const OPTIONAL_CHANNEL_ROUTE = new Set(['awareness_channels', 'communication_channels', 'sales_channels', 'delivery_channels', 'support_channels'])
const OPTIONAL_CHANNEL_PARTNERS = new Set(['platforms_and_app_stores', 'resellers', 'distributors', 'affiliates', 'franchises', 'agents'])

export function discoverySectionFields(kind, section, item) {
  const optionalKeys = kind === 'operations' && section.key === 'scope_and_output' ? OPTIONAL_OPERATIONS_SCOPE
    : kind === 'operations' && section.key === 'resources_and_planning' ? OPTIONAL_OPERATIONS_QUANTITIES
    : kind === 'operations' && section.key === 'maintenance_and_controls' ? OPTIONAL_OPERATIONS_CONTROLS
    : kind === 'operations' && section.key === 'performance_and_improvement' ? OPTIONAL_OPERATIONS_OBSERVED
    : kind === 'value_streams' && section.key === 'scope_and_ownership' ? OPTIONAL_VALUE_STREAM_SCOPE
    : kind === 'value_streams' && section.key === 'flow_and_handoffs' ? OPTIONAL_VALUE_STREAM_FLOW
    : kind === 'value_streams' && section.key === 'controls_and_documentation' ? OPTIONAL_VALUE_STREAM_DOCUMENT
    : kind === 'value_streams' && section.key === 'automation_and_improvement' ? OPTIONAL_VALUE_STREAM_AUTOMATION
    : kind === 'customer_success' && section.key === 'record_and_scope' ? OPTIONAL_CUSTOMER_ACCEPTANCE
    : kind === 'customer_success' && section.key === 'onboarding_and_adoption' ? OPTIONAL_CUSTOMER_SETUP
    : kind === 'customer_success' && section.key === 'relationship_and_health' ? OPTIONAL_CUSTOMER_RELATIONSHIP
    : kind === 'sales' && section.key === 'record_and_scope' ? OPTIONAL_SALES_FORMATS
    : kind === 'sales' && section.key === 'process_and_progress' ? OPTIONAL_SALES_PROCESS
    : kind === 'offering' && section.key === 'offering_shapes' ? OPTIONAL_OFFERING_FORMATS
    : kind === 'business_model' && section.key === 'exchanges_and_platforms' ? OPTIONAL_PLATFORM_FIELDS
      : kind === 'strategy' && section.key === 'intent_and_scope' ? OPTIONAL_STRATEGY_SCOPE
        : kind === 'advantage' && section.key === 'benefit_and_comparison' ? OPTIONAL_ADVANTAGE_COMPARISON
          : kind === 'advantage' && section.key === 'advantage_mechanisms' ? OPTIONAL_ADVANTAGE_MECHANISMS
            : kind === 'economic' && section.key === 'pricing_and_usage' ? OPTIONAL_ECONOMIC_USAGE
              : kind === 'economic' && section.key === 'costs_and_adjustments' ? OPTIONAL_ECONOMIC_ADJUSTMENTS
                : kind === 'brand' && section.key === 'identity_and_audience' ? OPTIONAL_BRAND_IDENTITY
                  : kind === 'brand' && section.key === 'claims_and_reputation' ? OPTIONAL_BRAND_REPUTATION
                    : kind === 'marketing' && section.key === 'audience_and_objective' ? OPTIONAL_MARKETING_AUDIENCE
                      : kind === 'marketing' && section.key === 'activity_and_channels' ? OPTIONAL_MARKETING_CHANNELS
                        : kind === 'channels' && section.key === 'route_and_audience' ? OPTIONAL_CHANNEL_ROUTE
                          : kind === 'channels' && section.key === 'distribution_and_partners' ? OPTIONAL_CHANNEL_PARTNERS : null
  if (!optionalKeys) return { primary: section.fields, optional: [], showOptional: false }
  const optional = section.fields.filter(field => optionalKeys.has(field.key))
  return { primary: section.fields.filter(field => !optionalKeys.has(field.key)), optional,
    showOptional: optional.some(field => typeof item[field.key] === 'string' && item[field.key].trim()
      && !(['customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management'].includes(kind) && field.kind === 'select' && item[field.key] === 'unknown')) }
}

export function isDiscoverySchema(input) {
  return object(input) && ['problem', 'customer', 'value', 'offering', 'business_model', 'market', 'competition', 'environment', 'strategy', 'advantage', 'economic', 'brand', 'marketing', 'channels', 'sales', 'customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'stakeholders', 'external_relationships', 'governance_decisions', 'venture_identity'].includes(input.register_type)
    && Array.isArray(input.sections) && input.sections.length > 0
    && input.sections.every(section => object(section) && typeof section.key === 'string'
      && typeof section.label === 'string' && Array.isArray(section.fields)
      && section.fields.every(field => object(field) && typeof field.key === 'string' && typeof field.label === 'string'
        && isSupportedDiscoveryField(input.register_type, field)
        && (field.kind !== 'select' || (Array.isArray(field.options) && field.options.every(option => object(option)
          && typeof option.value === 'string' && typeof option.label === 'string')))))
}

// Display-only projection. Always edit the original item so unknown/malformed
// details remain recoverable; the backend decides whether a write is valid.
export function discoveryDraftView(value, input) {
  const register = object(value) ? value : { items: [] }
  const rawItems = Array.isArray(register.items) ? register.items : []
  let needsRepair = (value !== undefined && !object(value)) || !Array.isArray(register.items)
  const fields = (input.sections || []).flatMap(section => section.fields)
  const advantageKeys = ['advantage', 'economic', 'brand', 'marketing', 'channels', 'sales', 'customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'stakeholders', 'external_relationships', 'governance_decisions', 'venture_identity'].includes(input.register_type) ? new Set(['id', 'evidence_links', ...fields.map(field => field.key)]) : null
  const seen = new Set()
  const ambiguousIds = new Set()
  const invalidLinkFields = new Map()
  for (const raw of rawItems) {
    if (object(raw) && identity(raw.id)) {
      if (seen.has(raw.id)) ambiguousIds.add(raw.id)
      seen.add(raw.id)
    }
  }
  seen.clear()
  const items = rawItems.flatMap(raw => {
    if (!object(raw) || !identity(raw.id) || seen.has(raw.id)) { needsRepair = true; return [] }
    seen.add(raw.id)
    const item = { ...raw }
    if (advantageKeys && Object.keys(raw).some(key => !advantageKeys.has(key))) needsRepair = true
    for (const field of fields) {
      if (field.kind === 'scoped_evidence_links') continue
      if (['decision_options', 'decision_conditions'].includes(field.kind)) { if (strategyRowsView(raw[field.key], field.kind === 'decision_options' ? 'options' : 'conditions').needsRepair) needsRepair = true; continue }
      if (field.kind === 'decision_selection') { if (strategySelectionView(raw[field.key], raw.decision_options).needsRepair) needsRepair = true; continue }
      if (field.kind === 'component_relation_links') { if (raw[field.key] !== undefined && !strategyRelationIdsValid(raw[field.key])) needsRepair = true; continue }
      if (field.kind === 'exchange_flows') { if (exchangeFlowView(raw[field.key]).needsRepair) needsRepair = true; continue }
      if (field.kind === 'market_estimate') { if (marketEstimateView(raw[field.key]).needsRepair) needsRepair = true; continue }
      if (field.kind === 'alternative_comparisons') { if (comparisonView(raw[field.key]).needsRepair) needsRepair = true; continue }
      if (field.kind === 'early_warning_signals') { if (signalView(raw[field.key]).needsRepair) needsRepair = true; continue }
      if ((advantageKeys && raw[field.key] === null) || (raw[field.key] != null && (typeof raw[field.key] !== 'string'
        || (field.kind === 'select' && raw[field.key] !== '' && !field.options.some(option => option.value === raw[field.key]))))) {
        item[field.key] = ''; needsRepair = true
      }
    }
    if (typeof item.title !== 'string') { item.title = ''; if (raw.title != null) needsRepair = true }
    const scopedSourceFields = SCOPED_EVIDENCE_BY_TYPE[input.register_type] || []
    for (const name of ['evidence_links', 'problem_links', 'customer_links', 'value_links', 'offering_links', 'market_links', ...scopedSourceFields]) {
      const values = raw[name]
      const linkIds = new Set()
      const scopedSource = scopedSourceFields.includes(name)
      const valid = link => object(link) && Object.keys(link).every(key => ['id', 'basis'].includes(key)) && basis(link.basis) && (name === 'evidence_links' || scopedSource
        ? Number.isSafeInteger(link.id) && link.id > 0 && (!scopedSource || link.id <= 2147483647) : identity(link.id))
      item[name] = Array.isArray(values) ? values.filter(link => {
        if (!valid(link) || linkIds.has(link.id)) return false
        linkIds.add(link.id); return true
      }) : []
      if (Object.hasOwn(raw, name) && (!Array.isArray(values) || values.length !== item[name].length || (scopedSource && values.length > 20))) {
        needsRepair = true
        if (!invalidLinkFields.has(raw.id)) invalidLinkFields.set(raw.id, new Set())
        invalidLinkFields.get(raw.id).add(name)
      }
    }
    return [item]
  })
  return { register, rawItems, items, needsRepair, ambiguousIds, invalidLinkFields }
}

export function updateDiscoveryItem(register, id, field, value) {
  const index = register.items.findIndex(item => item?.id === id)
  return { ...register, items: register.items.map((item, position) => position === index ? { ...item, [field]: value } : item) }
}

export function isProblemOptions(value) {
  return Array.isArray(value) && value.every(option => object(option) && identity(option.id)
    && basis(option.basis) && typeof option.title === 'string' && typeof option.status === 'string')
    && new Set(value.map(option => option.id)).size === value.length
}
import { exchangeFlowView } from './exchangeFlows.js'
import { marketEstimateView } from './marketEstimate.js'
import { comparisonView } from './alternativeComparisons.js'
import { signalView } from './earlyWarningSignals.js'
import { strategyRowsView, strategySelectionView } from './strategyDraft.js'
import { strategyRelationIdsValid } from './strategyDependencies.js'
import { SUPPLY_CHAIN_SOURCE_FIELDS } from './supplyChainDraft.js'
import { QUALITY_SOURCE_FIELDS } from './qualityManagementDraft.js'
import { ORGANISATION_PEOPLE_SOURCE_FIELDS } from './organisationPeopleDraft.js'
import { CAPABILITIES_ASSETS_SOURCE_FIELDS } from './capabilitiesAssetsDraft.js'
import { TECHNOLOGY_ARCHITECTURE_SOURCE_FIELDS } from './technologyArchitectureDraft.js'
import { DATA_KNOWLEDGE_SOURCE_FIELDS } from './dataKnowledgeDraft.js'
import { IP_INNOVATION_SOURCE_FIELDS } from './ipInnovationDraft.js'
const STAKEHOLDER_SOURCE_FIELDS = ['group_and_effect_evidence_links', 'participation_plan_evidence_links', 'reported_engagement_evidence_links', 'follow_up_and_review_evidence_links']
const EXTERNAL_RELATIONSHIP_SOURCE_FIELDS = ['scope_and_objective_evidence_links', 'contributions_and_governance_evidence_links', 'arrangements_and_boundaries_evidence_links', 'dependence_and_responsible_conduct_evidence_links', 'review_and_transition_evidence_links']
const GOVERNANCE_SOURCE_FIELDS = ['scope_and_principles_evidence_links', 'authority_and_decisions_evidence_links', 'oversight_and_accountability_evidence_links', 'decision_record_evidence_links', 'implementation_observation_evidence_links', 'review_and_learning_evidence_links']

const COMPONENT_RELATION_TYPES = new Set(['strategy', 'advantage', 'economic', 'brand', 'marketing', 'channels', 'sales', 'customer_success', 'value_streams', 'operations', 'supply_chain', 'quality_management', 'performance_learning', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules', 'organisation_people', 'capabilities_assets', 'technology_architecture', 'data_knowledge', 'ip_innovation', 'stakeholders', 'external_relationships', 'governance_decisions'])
const SCOPED_EVIDENCE_BY_TYPE = {
  supply_chain: SUPPLY_CHAIN_SOURCE_FIELDS,
  quality_management: QUALITY_SOURCE_FIELDS,
  organisation_people: ORGANISATION_PEOPLE_SOURCE_FIELDS,
  capabilities_assets: CAPABILITIES_ASSETS_SOURCE_FIELDS,
  technology_architecture: TECHNOLOGY_ARCHITECTURE_SOURCE_FIELDS,
  data_knowledge: DATA_KNOWLEDGE_SOURCE_FIELDS,
  ip_innovation: IP_INNOVATION_SOURCE_FIELDS,
  stakeholders: STAKEHOLDER_SOURCE_FIELDS,
  external_relationships: EXTERNAL_RELATIONSHIP_SOURCE_FIELDS,
  governance_decisions: GOVERNANCE_SOURCE_FIELDS,
}

function isSupportedDiscoveryField(registerType, field) {
  if (['text', 'date', 'select'].includes(field.kind)) return true
  if (field.kind === 'component_relation_links') return COMPONENT_RELATION_TYPES.has(registerType) && field.key === 'dependency_relation_ids'
  if (field.kind === 'scoped_evidence_links') return SCOPED_EVIDENCE_BY_TYPE[registerType]?.includes(field.key) === true
  if (field.kind === 'decision_options' || field.kind === 'decision_conditions') return registerType === 'strategy' && field.key === field.kind
  if (field.kind === 'decision_selection') return registerType === 'strategy' && field.key === 'selected_option_id'
  if (field.kind === 'exchange_flows') return registerType === 'business_model' && field.key === 'exchange_flows'
  if (field.kind === 'market_estimate') return registerType === 'market' && field.key === 'market_estimate'
  if (field.kind === 'alternative_comparisons') return registerType === 'competition' && field.key === 'alternative_comparisons'
  if (field.kind === 'early_warning_signals') return registerType === 'environment' && field.key === 'early_warning_signals'
  return false
}
