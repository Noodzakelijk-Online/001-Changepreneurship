import { SUPPLY_CHAIN_AUXILIARY, SUPPLY_CHAIN_ENUMS } from './supplyChainCopy.js'
import { SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_AREA_TOPICS, SUPPLY_CHAIN_CONTEXT_FIELDS } from './supplyChainContract.js'
import { SUPPLY_CHAIN_SCOPES, SUPPLY_CHAIN_SOURCE_FIELDS } from './supplyChainDraft.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
import { isStrategyDependencyReview } from './strategyDependencies.js'
import { validComparisonDate } from './alternativeComparisons.js'

const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const exact = (value, keys) => object(value) && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key))
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const date = value => typeof value === 'string' && validComparisonDate(value)
const strings = (value, keys) => keys.every(key => typeof value[key] === 'string' && value[key].length <= 2000)
const areaKeys = ['selection','contract','onboarding','delivery','acceptance','offboarding','disruption','recovery','ethical','performance','risk']
const baseIssues = new Set(['dependency_unavailable','dependency_needs_review','dependency_structure_malformed','mixed_findings','contradiction_reported','finding_not_established','review_due','needs_evidence'])
const areaStateIssues = {
  selection:['rejected','withdrawn'], contract:['restricted','terminated'], onboarding:['blocked'],
  delivery:['failed','cancelled'], acceptance:['rejected','disputed'], offboarding:['disputed'],
  disruption:['observed','mixed'], recovery:['failed','mixed'],
}
const supplyIssues = new Set([
  'record_type_unknown','procurement_context_missing','outsourcing_context_missing','dependency_context_missing',
  'dependencies_unlinked','concentration_context_missing','inventory_context_missing','logistics_context_missing',
  'acceptance_delivery_review','recovery_disruption_review','onboarding_terms_review','review_before_event',
  'end_before_start','contract_expired','period_ended','review_due','review_date_missing',
  ...areaKeys.flatMap(area => [`${area}_context_missing`,`${area}_observation_missing`,`${area}_needs_evidence`,`${area}_future`,
    ...(areaStateIssues[area] || []).map(state => `${area}_${state}`)]),
])

function evidence(value, maximum = 20) {
  if (!EVIDENCE_STATUSES.includes(value?.evidence_status) || !isEvidenceRecords(value?.linked_evidence, maximum)) return false
  if (value.linked_evidence.some(row => !exact(row, ['id','basis','description','strength','condition','collected_at','stale_at']))) return false
  if (value.evidence_status === 'unlinked') return value.linked_evidence.length === 0
  if (value.evidence_status === 'unavailable') return true
  if (!value.linked_evidence.length) return false
  return value.evidence_status !== 'current' || value.linked_evidence.every(row => row.condition === 'current'
    && ['DIRECT','BEHAVIORAL'].includes(row.strength) && row.collected_at !== null && row.stale_at !== null)
}

function validArea(area, scope) {
  const contextKeys = [...SUPPLY_CHAIN_AREA_FIELDS[scope], ...SUPPLY_CHAIN_AREA_TOPICS[scope]]
  const keys = ['state','active','observed','observation','observed_on','context','evidence_status','linked_evidence']
  if (!exact(area, keys) || !(area.state === null || Object.hasOwn(SUPPLY_CHAIN_ENUMS[`${scope}_state`] || {}, area.state))
    || typeof area.active !== 'boolean' || typeof area.observed !== 'boolean'
    || typeof area.observed_on !== 'string' || !date(area.observed_on)
    || typeof area.observation !== 'string' || area.observation.length > 2000) return false
  return object(area.context) && Object.keys(area.context).length === contextKeys.length
    && strings(area.context, contextKeys) && contextKeys.every(key => Object.hasOwn(area.context, key)) && evidence(area)
}

function validData(data, row) {
  const dataKeys = ['record_type','starts_on','ends_on','contract_until','observed_on','review_on','finding','context','areas',
    'contract_expired','period_ended','review_due','purchase_executed','payment_executed','inventory_updated',
    'account_access_changed','credentials_revoked','certification_granted','launch_authorized']
  if (!exact(data, dataKeys) || !Object.hasOwn(SUPPLY_CHAIN_ENUMS.record_type, data.record_type)
    || !['starts_on','ends_on','contract_until','observed_on','review_on'].every(key => date(data[key]))
    || !['unknown','supports','mixed','contradicts'].includes(data.finding)
    || !object(data.context) || Object.keys(data.context).length !== SUPPLY_CHAIN_CONTEXT_FIELDS.length
    || !SUPPLY_CHAIN_CONTEXT_FIELDS.every(key => Object.hasOwn(data.context,key)) || !strings(data.context,SUPPLY_CHAIN_CONTEXT_FIELDS)
    || !exact(data.areas, SUPPLY_CHAIN_SCOPES) || !SUPPLY_CHAIN_SCOPES.every(scope => validArea(data.areas[scope], scope))) return false
  if (['contract_expired','period_ended','review_due'].some(key => typeof data[key] !== 'boolean')
    || ['purchase_executed','payment_executed','inventory_updated','account_access_changed','credentials_revoked','certification_granted','launch_authorized'].some(key => data[key] !== false)) return false
  if (data.contract_expired !== Boolean(data.contract_until && data.contract_until <= row.evaluated_on)
    || data.period_ended !== Boolean(data.ends_on && data.ends_on <= row.evaluated_on)
    || data.review_due !== Boolean(data.review_on && data.review_on <= row.evaluated_on)) return false
  return true
}

export function isSupplyChainReview(value) {
  const wrapperKeys = ['kind','items','evaluated_on','next_item_id','malformed','launch_authorized']
  const rowKeys = ['id','title','status','issues','field_errors','next_action','evidence_status','linked_evidence','dependency_review','supply_chain_review']
  const fields = new Set([...SUPPLY_CHAIN_AUXILIARY,'ethical_method','ethical_window','risk_window','evidence_links','dependency_relation_ids',...SUPPLY_CHAIN_SOURCE_FIELDS])
  return exact(value, wrapperKeys) && value.kind === 'supply_chain' && date(value.evaluated_on)
    && value.malformed === false && value.launch_authorized === false && Array.isArray(value.items) && value.items.length <= 50
    && new Set(value.items.map(row => row?.id)).size === value.items.length
    && (value.next_item_id === null || (identity(value.next_item_id) && value.items.some(row => row.id === value.next_item_id)))
    && value.items.every(row => exact(row, rowKeys) && identity(row.id) && typeof row.title === 'string' && row.title.length <= 2000
      && ['needs_input','needs_review'].includes(row.status) && typeof row.next_action === 'string' && row.next_action.length <= 2000
      && Array.isArray(row.issues) && row.issues.length <= 200 && new Set(row.issues).size === row.issues.length
      && row.issues.every(issue => baseIssues.has(issue) || (typeof issue === 'string' && issue.startsWith('supply_chain_') && supplyIssues.has(issue.slice(13))))
      && object(row.field_errors) && Object.entries(row.field_errors).every(([key,error]) => fields.has(key) && typeof error === 'string')
      && row.status === (Object.keys(row.field_errors).length ? 'needs_input' : 'needs_review')
      && evidence(row) && isStrategyDependencyReview(row.dependency_review)
      && validData(row.supply_chain_review, { evaluated_on:value.evaluated_on }))
}
