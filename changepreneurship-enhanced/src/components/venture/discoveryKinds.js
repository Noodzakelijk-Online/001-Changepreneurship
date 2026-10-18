import { createModuleResource } from '../../lib/moduleResource.js'

export function validateDiscoveryModule(module) {
  if (!module || typeof module.default !== 'function' || typeof module.DiscoveryReview !== 'function') throw new Error('The discovery module is incomplete.')
  return module
}

// Both paths are build-time literals. The alternate closure bypasses a cached
// failed module URL without reloading the document or storing founder drafts.
export function createDiscoveryResource(primary, fallback) {
  return createModuleResource(attempt => (attempt === 0 ? primary() : fallback()).then(validateDiscoveryModule), { maxRetries: 1 })
}

// Code-only caches: no schemas, founder answers, versions or results are stored.
// Earlier structured kinds deliberately retain one lazy legacy boundary.
const legacy = createDiscoveryResource(() => import('./LegacyVentureDiscovery'), () => import('./LegacyVentureDiscovery?builder-retry=1'))
const resources = Object.freeze({
  operations: createDiscoveryResource(() => import('./discoveryKinds/OperationsKind'), () => import('./discoveryKinds/OperationsKind?builder-retry=1')),
  supply_chain: createDiscoveryResource(() => import('./discoveryKinds/SupplyChainKind'), () => import('./discoveryKinds/SupplyChainKind?builder-retry=1')),
  quality_management: createDiscoveryResource(() => import('./discoveryKinds/QualityManagementKind'), () => import('./discoveryKinds/QualityManagementKind?builder-retry=1')),
  performance_learning: createDiscoveryResource(() => import('./discoveryKinds/PerformanceLearningKind'), () => import('./discoveryKinds/PerformanceLearningKind?builder-retry=1')),
  risk_control_audit: createDiscoveryResource(() => import('./discoveryKinds/RiskControlKind'), () => import('./discoveryKinds/RiskControlKind?builder-retry=1')),
  security_privacy_resilience: createDiscoveryResource(() => import('./discoveryKinds/SecurityPrivacyKind'), () => import('./discoveryKinds/SecurityPrivacyKind?builder-retry=1')),
  ownership_rights: createDiscoveryResource(() => import('./discoveryKinds/OwnershipRightsKind'), () => import('./discoveryKinds/OwnershipRightsKind?builder-retry=1')),
  physical_footprint: createDiscoveryResource(() => import('./discoveryKinds/PhysicalFootprintKind'), () => import('./discoveryKinds/PhysicalFootprintKind?builder-retry=1')),
  scaling_lifecycle: createDiscoveryResource(() => import('./discoveryKinds/ScalingLifecycleKind'), () => import('./discoveryKinds/ScalingLifecycleKind?builder-retry=1')),
  legal_compliance: createDiscoveryResource(() => import('./discoveryKinds/LegalComplianceKind'), () => import('./discoveryKinds/LegalComplianceKind?builder-retry=1')),
  ethics_impact_sustainability: createDiscoveryResource(() => import('./discoveryKinds/EthicsImpactKind'), () => import('./discoveryKinds/EthicsImpactKind?builder-retry=1')),
  industry_modules: createDiscoveryResource(() => import('./discoveryKinds/IndustryModulesKind'), () => import('./discoveryKinds/IndustryModulesKind?builder-retry=1')),
  organisation_people: createDiscoveryResource(() => import('./discoveryKinds/OrganisationPeopleKind'), () => import('./discoveryKinds/OrganisationPeopleKind?builder-retry=1')),
  capabilities_assets: createDiscoveryResource(() => import('./discoveryKinds/CapabilitiesAssetsKind'), () => import('./discoveryKinds/CapabilitiesAssetsKind?builder-retry=1')),
  technology_architecture: createDiscoveryResource(() => import('./discoveryKinds/TechnologyArchitectureKind'), () => import('./discoveryKinds/TechnologyArchitectureKind?builder-retry=1')),
  data_knowledge: createDiscoveryResource(() => import('./discoveryKinds/DataKnowledgeKind'), () => import('./discoveryKinds/DataKnowledgeKind?builder-retry=1')),
  ip_innovation: createDiscoveryResource(() => import('./discoveryKinds/IpInnovationKind'), () => import('./discoveryKinds/IpInnovationKind?builder-retry=1')),
  venture_identity: createDiscoveryResource(() => import('./discoveryKinds/VentureIdentityKind'), () => import('./discoveryKinds/VentureIdentityKind?builder-retry=1')),
  purpose_direction: createDiscoveryResource(() => import('./discoveryKinds/PurposeKind'), () => import('./discoveryKinds/PurposeKind?builder-retry=1')),
  build_capacity: createDiscoveryResource(() => import('./discoveryKinds/FounderReadinessKind'), () => import('./discoveryKinds/FounderReadinessKind?builder-retry=1')),
  value_streams: createDiscoveryResource(() => import('./discoveryKinds/ValueStreamsKind'), () => import('./discoveryKinds/ValueStreamsKind?builder-retry=1')),
  customer_success: createDiscoveryResource(() => import('./discoveryKinds/CustomerSuccessKind'), () => import('./discoveryKinds/CustomerSuccessKind?builder-retry=1')),
  sales: createDiscoveryResource(() => import('./discoveryKinds/SalesKind'), () => import('./discoveryKinds/SalesKind?builder-retry=1')),
  channels: createDiscoveryResource(() => import('./discoveryKinds/ChannelsKind'), () => import('./discoveryKinds/ChannelsKind?builder-retry=1')),
  marketing: createDiscoveryResource(() => import('./discoveryKinds/MarketingKind'), () => import('./discoveryKinds/MarketingKind?builder-retry=1')),
  brand: createDiscoveryResource(() => import('./discoveryKinds/BrandKind'), () => import('./discoveryKinds/BrandKind?builder-retry=1')),
  economic: createDiscoveryResource(() => import('./discoveryKinds/EconomicKind'), () => import('./discoveryKinds/EconomicKind?builder-retry=1')),
  advantage: createDiscoveryResource(() => import('./discoveryKinds/AdvantageKind'), () => import('./discoveryKinds/AdvantageKind?builder-retry=1')),
  problem: legacy, customer: legacy, value: legacy, offering: legacy,
  business_model: legacy, market: legacy, competition: legacy, environment: legacy, strategy: legacy,
  stakeholders: legacy, external_relationships: legacy, governance_decisions: legacy,
})

export function getDiscoveryResource(kind) {
  return typeof kind === 'string' && Object.hasOwn(resources, kind) ? resources[kind] : null
}
