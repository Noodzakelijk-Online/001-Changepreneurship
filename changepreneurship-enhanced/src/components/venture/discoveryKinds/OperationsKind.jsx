import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import OperationsReview from '../OperationsReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { OPERATIONS_COPY, OPERATIONS_LABELS, OPERATIONS_ISSUES, OPERATIONS_SECTIONS, OPERATIONS_SECTIONS_EN, OPERATIONS_ENUMS } from '../../../lib/operationsCopy'
const descriptor = {
 kind:'operations',copy:OPERATIONS_COPY,labels:OPERATIONS_LABELS,
 enums:OPERATIONS_ENUMS,defaults:Object.fromEntries(Object.keys(OPERATIONS_ENUMS).map(key=>[key,'unknown'])),
 sections:{nl:OPERATIONS_SECTIONS,en:OPERATIONS_SECTIONS_EN},
 optionalId:section=>`operations-${section}-details`,
 optionalCopy:section=>section==='scope_and_output'?'scopeDetails':section==='resources_and_planning'?'quantityDetails':section==='maintenance_and_controls'?'controlDetails':'improvementDetails',
 hints:Object.fromEntries(['demand_units','capacity_units','observed_output_units','observed_work_hours'].map(key=>[key,[
  'Optional: 0 to 1,000,000,000,000,000; decimal point and up to 6 decimal places. No leading zeros, commas, signs or exponents. Leave blank if unknown; 0 is an explicit quantity.',
  'Optioneel: 0 tot 1.000.000.000.000.000; een decimale punt en maximaal 6 decimalen. Geen voorloopnullen, komma’s, tekens of exponenten. Laat leeg bij onbekend; 0 is een expliciet aantal.'
 ]]))
}
const issueLabels={...COMMON_ISSUES,...OPERATIONS_ISSUES}
export default function OperationsKind(props){return <DiscoveryRegisterShell {...props} descriptor={descriptor} />}
export function DiscoveryReview({review}){
 const {locale}=useI18n()
 return <OperationsReview review={review} locale={locale} issueLabels={issueLabels} />
}

