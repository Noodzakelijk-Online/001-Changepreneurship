import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import ValueStreamsReview from '../ValueStreamsReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { VALUE_STREAMS_COPY, VALUE_STREAMS_LABELS, VALUE_STREAMS_ISSUES, VALUE_STREAMS_SECTIONS, VALUE_STREAMS_SECTIONS_EN, VALUE_STREAMS_ENUMS } from '../../../lib/valueStreamsCopy'
const descriptor = {
 kind:'value_streams',copy:VALUE_STREAMS_COPY,labels:VALUE_STREAMS_LABELS,
 enums:VALUE_STREAMS_ENUMS,defaults:Object.fromEntries(Object.keys(VALUE_STREAMS_ENUMS).map(key=>[key,'unknown'])),
 sections:{nl:VALUE_STREAMS_SECTIONS,en:VALUE_STREAMS_SECTIONS_EN},
 optionalId:section=>`value-streams-${section}-details`,
 optionalCopy:section=>section==='scope_and_ownership'?'scopeDetails':section==='flow_and_handoffs'?'flowDetails':section==='controls_and_documentation'?'controlDetails':'automationDetails',
}
const issueLabels={...COMMON_ISSUES,...VALUE_STREAMS_ISSUES}
export default function ValueStreamsKind(props){return <DiscoveryRegisterShell {...props} descriptor={descriptor} />}
export function DiscoveryReview({review}){
 const {locale}=useI18n()
 return <ValueStreamsReview review={review} locale={locale} issueLabels={issueLabels} />
}

