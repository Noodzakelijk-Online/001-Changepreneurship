import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, existsSync } from 'node:fs'
import { resolve, dirname } from 'node:path'
import { fileURLToPath } from 'node:url'
import { createDiscoveryResource, getDiscoveryResource, validateDiscoveryModule } from '../components/venture/discoveryKinds.js'
import { SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_AREA_TOPICS } from './supplyChainContract.js'
import { QUALITY_AREA_FIELDS, QUALITY_AREA_TOPICS, QUALITY_AREA_LABELS } from './qualityManagementContract.js'
import { QUALITY_GROUP_FIELDS } from './qualityManagementCopy.js'
import { ORGANISATION_PEOPLE_AREA_LABELS, ORGANISATION_PEOPLE_AREAS, ORGANISATION_PEOPLE_ENUMS } from './organisationPeopleContract.js'
import { ORGANISATION_PEOPLE_GROUP_FIELDS } from './organisationPeopleCopy.js'
import { CAPABILITIES_ASSETS_AREA_LABELS, CAPABILITIES_ASSETS_AREAS, CAPABILITIES_ASSETS_ENUMS } from './capabilitiesAssetsContract.js'
import { CAPABILITIES_ASSETS_GROUP_FIELDS } from './capabilitiesAssetsCopy.js'
import { TECHNOLOGY_ARCHITECTURE_AREA_LABELS, TECHNOLOGY_ARCHITECTURE_AREAS, TECHNOLOGY_ARCHITECTURE_ENUMS } from './technologyArchitectureContract.js'
import { TECHNOLOGY_ARCHITECTURE_GROUP_FIELDS } from './technologyArchitectureCopy.js'
import { DATA_KNOWLEDGE_AREA_LABELS, DATA_KNOWLEDGE_AREAS, DATA_KNOWLEDGE_ENUMS } from './dataKnowledgeContract.js'
import { DATA_KNOWLEDGE_GROUP_FIELDS } from './dataKnowledgeCopy.js'
import { IP_INNOVATION_AREA_LABELS, IP_INNOVATION_AREAS, IP_INNOVATION_ENUMS } from './ipInnovationContract.js'
import { IP_INNOVATION_GROUP_FIELDS } from './ipInnovationCopy.js'
import { OWNERSHIP_RIGHTS_ENUMS } from './ownershipRightsCopy.js'
import { PHYSICAL_FOOTPRINT_ENUMS } from './physicalFootprintCopy.js'
import { SCALING_LIFECYCLE_ENUMS } from './scalingLifecycleCopy.js'
import { LEGAL_COMPLIANCE_ENUMS } from './legalComplianceCopy.js'
import { ETHICS_IMPACT_ENUMS } from './ethicsImpactCopy.js'
import { INDUSTRY_MODULE_ENUMS } from './industryModulesCopy.js'
const root = fileURLToPath(new URL('../components/venture/', import.meta.url))
const kinds = {
  operations: 'Operations', value_streams: 'ValueStreams', customer_success: 'CustomerSuccess', sales: 'Sales', channels: 'Channels',
  marketing: 'Marketing', brand: 'Brand', economic: 'Economic', advantage: 'Advantage', supply_chain: 'SupplyChain', quality_management: 'QualityManagement', performance_learning:'PerformanceLearning', risk_control_audit:'RiskControl', security_privacy_resilience:'SecurityPrivacy', ownership_rights: 'OwnershipRights', physical_footprint: 'PhysicalFootprint', scaling_lifecycle: 'ScalingLifecycle', legal_compliance: 'LegalCompliance', ethics_impact_sustainability: 'EthicsImpact', industry_modules: 'IndustryModules', organisation_people: 'OrganisationPeople', capabilities_assets: 'CapabilitiesAssets', technology_architecture: 'TechnologyArchitecture', data_knowledge: 'DataKnowledge', ip_innovation: 'IpInnovation', venture_identity: 'VentureIdentity', purpose_direction: 'Purpose', build_capacity: 'FounderReadiness',
}
const source = name => readFileSync(resolve(root, name), 'utf8')

test('every discovery loading boundary has exactly one literal fallback closure with the same export validation', () => {
  const registry = source('discoveryKinds.js')
  const imports = [...registry.matchAll(/import\('([^']+)'\)/g)].map(match => match[1])
  const entries = ['LegacyVentureDiscovery', ...Object.values(kinds).map(name => 'discoveryKinds/' + name + 'Kind')]
  assert.equal(imports.length, entries.length * 2)
  for (const entry of entries) {
    assert.equal(imports.filter(path => path === './' + entry).length, 1)
    assert.equal(imports.filter(path => path === './' + entry + '?builder-retry=1').length, 1)
  }
  assert.match(registry, /attempt === 0 \? primary\(\) : fallback\(\)/)
  assert.match(registry, /\.then\(validateDiscoveryModule\)/)
  assert.match(registry, /maxRetries: 1/)
  assert.doesNotMatch(registry, /location|window|eval\(|new Function|blob:|error\.message|error\.url|fetch\(/)
})

test('discovery registry is code-only, stable and literal with twenty-seven isolated resources and one explicit legacy boundary', () => {
  const resources = Object.keys(kinds).map(getDiscoveryResource)
  assert.equal(new Set(resources).size, 28)
  for (const kind of Object.keys(kinds)) {
    assert.equal(getDiscoveryResource(kind), getDiscoveryResource(kind))
    assert.equal(getDiscoveryResource(kind).getSnapshot().status, 'idle')
  }
  for (const kind of ['problem','customer','value','offering','business_model','market','competition','environment','strategy']) {
    assert.equal(getDiscoveryResource(kind), getDiscoveryResource('problem'))
    assert.ok(!resources.includes(getDiscoveryResource(kind)))
  }
  assert.equal(getDiscoveryResource('external_relationships'), getDiscoveryResource('problem'))
  assert.equal(getDiscoveryResource('governance_decisions'), getDiscoveryResource('problem'))
  for (const kind of [null, undefined, ['sales'], {}, '__proto__', 'constructor', 'unknown']) assert.equal(getDiscoveryResource(kind), null)
  assert.doesNotMatch(source('discoveryKinds.js'), /import\(`|apiService|localStorage|sessionStorage|fetch\(/)
})

test('incomplete module exports are rejected before a resource can become ready', () => {
  const valid = { default() {}, DiscoveryReview() {} }
  assert.equal(validateDiscoveryModule(valid), valid)
  for (const value of [null, {}, {default(){}}, {default:'editor',DiscoveryReview(){}}, {default(){},DiscoveryReview:{}}]) assert.throws(() => validateDiscoveryModule(value))
})

test('a failed primary import retries only the alternate closure and caches its validated exports', async () => {
  const calls = []
  const fallbackModule = { default() {}, DiscoveryReview() {} }
  const resource = createDiscoveryResource(
    async () => { calls.push('primary'); throw new Error('Primary chunk failed') },
    async () => { calls.push('fallback'); return fallbackModule },
  )
  await resource.load()
  assert.deepEqual(calls, ['primary'])
  assert.equal(resource.getSnapshot().status, 'error')
  await resource.retry()
  assert.deepEqual(calls, ['primary', 'fallback'])
  assert.equal(resource.getSnapshot().status, 'ready')
  assert.equal(resource.getSnapshot().module, fallbackModule)
  await resource.load(); await resource.retry()
  assert.deepEqual(calls, ['primary', 'fallback'])
})

test('malformed primary and alternate exports stay unavailable after the single bounded retry', async () => {
  const calls = []
  const resource = createDiscoveryResource(
    async () => { calls.push('primary'); return { default() {} } },
    async () => { calls.push('fallback'); return { DiscoveryReview() {} } },
  )
  await resource.load()
  assert.equal(resource.getSnapshot().status, 'error')
  await resource.retry()
  assert.equal(resource.getSnapshot().status, 'error')
  assert.equal(resource.getSnapshot().module, null)
  assert.equal(resource.getSnapshot().canRetry, false)
  await resource.retry(); await resource.load()
  assert.deepEqual(calls, ['primary', 'fallback'])
})

function staticGraph(entry, seen = new Set()) {
  if (seen.has(entry)) return seen
  seen.add(entry)
  const contents = readFileSync(entry, 'utf8')
  for (const match of contents.matchAll(/^import\s+.*?from\s+['"]([^'"]+)['"]/gm)) {
    if (!match[1].startsWith('.')) continue
    const target = resolve(dirname(entry), match[1])
    const found = ['', '.jsx', '.js'].map(ext => target + ext).find(existsSync)
    if (found && !found.endsWith('.css')) staticGraph(found, seen)
  }
  return seen
}

test('each migrated entry imports only its own kind copy and review, never the legacy monolith or another migrated kind', () => {
  for (const [kind, name] of Object.entries(kinds)) {
    const graph = [...staticGraph(resolve(root, 'discoveryKinds', name + 'Kind.jsx'))]
    assert.ok(graph.some(path => path.endsWith('DiscoveryRegisterShell.jsx')), kind)
    assert.ok(!graph.some(path => path.endsWith('LegacyVentureDiscovery.jsx') || path.endsWith('VentureDiscovery.jsx')), kind)
    for (const other of Object.values(kinds).filter(value => value !== name)) {
      const prefix = other[0].toLowerCase() + other.slice(1)
      assert.ok(!graph.some(path => path.endsWith(prefix + 'Copy.js') || path.endsWith(other + 'Review.jsx')), kind + ' must not eagerly import ' + other)
    }
  }
  const legacy = source('LegacyVentureDiscovery.jsx')
  for (const name of Object.values(kinds)) assert.doesNotMatch(legacy, new RegExp("from ['\"].*" + name[0].toLowerCase() + name.slice(1) + "Copy"))
})

test('kind descriptors preserve explicit-add defaults, localized labels and existing optional section selectors', async () => {
  for (const [kind, name] of Object.entries(kinds)) {
    const contents = source('discoveryKinds/' + name + 'Kind.jsx')
    const prefix = name[0].toLowerCase() + name.slice(1)
    const exports = { ...await import('./' + prefix + 'Copy.js') }
    if (kind === 'supply_chain') Object.assign(exports, {
      SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_AREA_TOPICS,
      areaFields: scope => [...SUPPLY_CHAIN_AREA_TOPICS[scope], ...(exports.SUPPLY_CHAIN_ENUMS[`${scope}_state`] ? [`${scope}_state`] : []),
        ...SUPPLY_CHAIN_AREA_FIELDS[scope], `${scope}_observation`, `${scope}_on`, `${scope}_evidence_links`],
      areaGroup: (key, en, nl, ...scopes) => ({ key, label: { en, nl }, fields: scopes.flatMap(scope =>
        [...SUPPLY_CHAIN_AREA_TOPICS[scope], ...(exports.SUPPLY_CHAIN_ENUMS[`${scope}_state`] ? [`${scope}_state`] : []),
          ...SUPPLY_CHAIN_AREA_FIELDS[scope], `${scope}_observation`, `${scope}_on`, `${scope}_evidence_links`]) }),
    })
    if (kind === 'quality_management') Object.assign(exports, {
      QUALITY_AREA_FIELDS, QUALITY_AREA_TOPICS, QUALITY_AREA_LABELS, QUALITY_GROUP_FIELDS,
    })
    if (kind === 'organisation_people') Object.assign(exports, {
      ORGANISATION_PEOPLE_ENUMS, ORGANISATION_PEOPLE_GROUP_FIELDS,
      ORGANISATION_PEOPLE_AREA_LABELS, ORGANISATION_PEOPLE_AREAS,
    })
    if (kind === 'capabilities_assets') Object.assign(exports, {
      CAPABILITIES_ASSETS_ENUMS,CAPABILITIES_ASSETS_GROUP_FIELDS,CAPABILITIES_ASSETS_AREA_LABELS,CAPABILITIES_ASSETS_AREAS,
    })
    if (kind === 'technology_architecture') Object.assign(exports, {
      TECHNOLOGY_ARCHITECTURE_ENUMS, TECHNOLOGY_ARCHITECTURE_GROUP_FIELDS,
      TECHNOLOGY_ARCHITECTURE_AREA_LABELS, TECHNOLOGY_ARCHITECTURE_AREAS,
    })
    if (kind === 'data_knowledge') Object.assign(exports, {
      DATA_KNOWLEDGE_ENUMS, DATA_KNOWLEDGE_GROUP_FIELDS,
      DATA_KNOWLEDGE_AREA_LABELS, DATA_KNOWLEDGE_AREAS,
    })
    if (kind === 'ip_innovation') Object.assign(exports, {
      IP_INNOVATION_ENUMS, IP_INNOVATION_GROUP_FIELDS,
      IP_INNOVATION_AREA_LABELS, IP_INNOVATION_AREAS,
    })
    if (kind === 'ownership_rights') Object.assign(exports, { OWNERSHIP_RIGHTS_ENUMS })
    if (kind === 'physical_footprint') Object.assign(exports, { PHYSICAL_FOOTPRINT_ENUMS })
    if (kind === 'scaling_lifecycle') Object.assign(exports, { SCALING_LIFECYCLE_ENUMS })
    if (kind === 'legal_compliance') Object.assign(exports, { LEGAL_COMPLIANCE_ENUMS })
    if (kind === 'ethics_impact_sustainability') Object.assign(exports, { ETHICS_IMPACT_ENUMS })
    if (kind === 'industry_modules') Object.assign(exports, { INDUSTRY_MODULE_ENUMS })
    const beginning = kind === 'advantage' ? contents.indexOf('const ADVANTAGE_COPY') : contents.indexOf('const descriptor')
    const declaration = contents.slice(beginning, contents.indexOf('const issueLabels'))
    const descriptor = Function(...Object.keys(exports), declaration + '; return descriptor')(...Object.values(exports))
    assert.equal(descriptor.kind, kind)
    assert.ok(Object.keys(descriptor.labels).length >= (['venture_identity', 'purpose_direction', 'build_capacity', 'risk_control_audit', 'security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'].includes(kind) ? 12 : 21))
    assert.ok(descriptor.copy.en.title && descriptor.copy.nl.title)
    for (const key of Object.keys(descriptor.enums)) assert.equal(descriptor.defaults[key], kind === 'brand' && key === 'record_kind' ? 'identity' : ['security_privacy_resilience', 'ownership_rights', 'physical_footprint', 'scaling_lifecycle', 'legal_compliance', 'ethics_impact_sustainability', 'industry_modules'].includes(kind) && key === 'record_type' ? 'plan' : 'unknown')
    assert.equal(descriptor.optionalId('record_and_scope'), kind === 'advantage' ? 'advantage-other-mechanisms' : kind === 'organisation_people' ? 'organisation-people-record_and_scope-details' : kind === 'capabilities_assets' ? 'capabilities-assets-record_and_scope-details' : kind === 'technology_architecture' ? 'technology-architecture-record_and_scope-details' : kind === 'data_knowledge' ? 'data-knowledge-record_and_scope-details' : kind === 'ip_innovation' ? 'ip-innovation-record_and_scope-details' : kind === 'venture_identity' ? 'venture-identity-record_and_scope-details' : kind === 'purpose_direction' ? 'venture-purpose-record_and_scope-details' : kind === 'build_capacity' ? 'founder-readiness-record_and_scope-details' : kind === 'security_privacy_resilience' ? 'security-privacy-record_and_scope-details' : kind === 'ownership_rights' ? 'ownership-rights-record_and_scope-details' : kind === 'physical_footprint' ? 'physical-footprint-record_and_scope-details' : kind === 'scaling_lifecycle' ? 'scaling-lifecycle-record_and_scope-details' : kind === 'legal_compliance' ? 'legal-compliance-record_and_scope-details' : kind === 'ethics_impact_sustainability' ? 'ethics-impact-record_and_scope-details' : kind === 'industry_modules' ? 'industry-modules-record_and_scope-details' : (kind === 'customer_success' ? 'customer-success' : kind === 'value_streams' ? 'value-streams' : kind === 'supply_chain' ? 'supply-chain' : kind === 'quality_management' ? 'quality-management' : kind === 'performance_learning' ? 'performance-learning' : kind) + '-record_and_scope-details')
  }
})

test('shared shell preserves owner drafts, malformed-data locks, source identity and explicit-only creation', () => {
  const shell = source('DiscoveryRegisterShell.jsx')
  assert.match(shell, /input.register_type !== descriptor.kind/)
  assert.match(shell, /discoveryDraftView\(value, input\)/)
  assert.match(shell, /updateDiscoveryItem\(register, item.id, field, answer\)/)
  assert.match(shell, /disabled=\{rawItems.length >= 50 \|\| needsRepair\}/)
  assert.match(shell, /disabled=\{needsRepair\}/)
  assert.match(shell, /key=\{`sources-\$\{item.id\}`\}/)
  assert.match(shell, /invalidLinkFields.get\(item.id\)\?\.has\('evidence_links'\)/)
  assert.match(shell, /context=\{descriptor.kind\}/)
  assert.match(shell, /const add = \(\) => \{[\s\S]*const created =[\s\S]*\.\.\.descriptor.defaults/)
  assert.doesNotMatch(shell, /useEffect|localStorage|sessionStorage/)
})

test('wrapper shares editor and review resources, rejects mismatched result kinds and keeps a local loading boundary', () => {
  const wrapper = source('VentureDiscovery.jsx')
  assert.match(wrapper, /kind !== review.kind/)
  assert.equal((wrapper.match(/resource=\{getDiscoveryResource\(kind\)\}/g) || []).length, 2)
  assert.match(wrapper, /<module.default \{\.\.\.props\} \/>/)
  assert.match(wrapper, /<module.DiscoveryReview review=\{review\} \/>/)
  assert.doesNotMatch(wrapper, /Copy|Review'|apiService|onChange\(/)
})
