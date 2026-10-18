import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import RiskControlReview from '../RiskControlReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { RISK_CONTROL_COPY, RISK_CONTROL_LABELS, RISK_CONTROL_SECTIONS, RISK_CONTROL_SECTIONS_NL } from '../../../lib/riskControlCopy.js'

const descriptor = {
  kind:'risk_control_audit', copy:RISK_CONTROL_COPY, labels:RISK_CONTROL_LABELS, enums:{}, defaults:{},
  sections:{ en:RISK_CONTROL_SECTIONS, nl:RISK_CONTROL_SECTIONS_NL },
  optionalId:section => `risk_control_audit-${section}-details`, optionalCopy:() => 'scopeDetails',
}
const issueLabels = { ...COMMON_ISSUES,
  risk_consequences_missing:['Describe possible consequences.','Beschrijf mogelijke gevolgen.'],
  risk_control_owner_missing:['Name the accountable role for reviewing these controls.','Noem de verantwoordelijke rol voor beoordeling van deze maatregelen.'],
  risk_report_incomplete:['Complete the reported observation with its scope, date and limits.','Vul de gemelde waarneming aan met scope, datum en beperkingen.'],
  risk_report_needs_evidence:['Link current sources for this reported observation.','Koppel actuele bronnen aan deze gemelde waarneming.'],
  risk_observation_future:['A reported observation cannot be dated in the future.','Een gemelde waarneming kan niet in de toekomst liggen.'],
  risk_review_due:['Review this risk and its response plan.','Beoordeel dit risico en het reactieplan opnieuw.'],
  risk_review_before_observation:['The review date cannot precede the reported observation.','De beoordelingsdatum kan niet vóór de gemelde waarneming liggen.'],
}
export default function RiskControlKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <RiskControlReview review={review} locale={locale} issueLabels={issueLabels} />
}
