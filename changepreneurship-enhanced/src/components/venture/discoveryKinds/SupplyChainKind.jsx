import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import SupplyChainReview from '../SupplyChainReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { SUPPLY_CHAIN_COPY, SUPPLY_CHAIN_ENUMS, SUPPLY_CHAIN_LABELS, SUPPLY_CHAIN_SECTIONS, SUPPLY_CHAIN_SECTIONS_EN } from '../../../lib/supplyChainCopy'
import { SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_AREA_TOPICS } from '../../../lib/supplyChainContract'
import { SUPPLY_CHAIN_ISSUES } from '../../../lib/supplyChainIssues'

const areaFields = scope => [...SUPPLY_CHAIN_AREA_TOPICS[scope], ...(SUPPLY_CHAIN_ENUMS[`${scope}_state`] ? [`${scope}_state`] : []),
  ...SUPPLY_CHAIN_AREA_FIELDS[scope], `${scope}_observation`, `${scope}_on`, `${scope}_evidence_links`]
const areaGroup = (key, en, nl, ...scopes) => ({ key, label: { en, nl }, fields: scopes.flatMap(areaFields) })
const descriptor = {
  kind: 'supply_chain', copy: SUPPLY_CHAIN_COPY, labels: SUPPLY_CHAIN_LABELS, enums: SUPPLY_CHAIN_ENUMS,
  defaults: Object.fromEntries(Object.keys(SUPPLY_CHAIN_ENUMS).map(key => [key, 'unknown'])),
  sections: { nl: SUPPLY_CHAIN_SECTIONS, en: SUPPLY_CHAIN_SECTIONS_EN },
  optionalId: section => `supply-chain-${section}-details`, optionalCopy: () => 'scopeDetails',
  subgroups: {
    scope_and_selection: [areaGroup('selection', 'Selection', 'Selectie', 'selection')],
    terms_and_responsibility: [areaGroup('contract', 'Terms and agreement', 'Voorwaarden en afspraken', 'contract')],
    onboarding_and_exit: [areaGroup('entry', 'Partner onboarding', 'Partnerintroductie', 'onboarding'), areaGroup('exit', 'Partner exit', 'Partnervertrek', 'offboarding')],
    flow_and_delivery: [areaGroup('delivery', 'Delivery', 'Levering', 'delivery'), areaGroup('acceptance', 'Recipient acceptance', 'Acceptatie door ontvanger', 'acceptance')],
    dependence_and_continuity: [areaGroup('disruption', 'Disruption', 'Verstoring', 'disruption'), areaGroup('recovery', 'Recovery', 'Herstel', 'recovery'),
      areaGroup('risk', 'Third-party risk and concentration', 'Risico’s van derden en concentratie', 'risk'), areaGroup('ethical', 'Ethical sourcing claims', 'Claims over ethische inkoop', 'ethical')],
    review_and_connections: [areaGroup('performance', 'Supplier performance', 'Leveranciersprestaties', 'performance')],
  },
}
const issueLabels = { ...COMMON_ISSUES, ...SUPPLY_CHAIN_ISSUES }

export default function SupplyChainKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <SupplyChainReview review={review} locale={locale} issueLabels={issueLabels} />
}
