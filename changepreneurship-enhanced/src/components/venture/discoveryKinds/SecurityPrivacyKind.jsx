import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import SecurityPrivacyReview from '../SecurityPrivacyReview.jsx'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { SECURITY_PRIVACY_COPY, SECURITY_PRIVACY_ENUMS, SECURITY_PRIVACY_LABELS, SECURITY_PRIVACY_SECTIONS, SECURITY_PRIVACY_SECTIONS_NL } from '../../../lib/securityPrivacyCopy.js'

const descriptor = {
  kind: 'security_privacy_resilience', copy: SECURITY_PRIVACY_COPY, labels: SECURITY_PRIVACY_LABELS,
  enums: SECURITY_PRIVACY_ENUMS, defaults: { record_type: 'plan' },
  sections: { en: SECURITY_PRIVACY_SECTIONS, nl: SECURITY_PRIVACY_SECTIONS_NL },
  optionalId: section => `security-privacy-${section}-details`, optionalCopy: () => 'scopeDetails',
}

const issueLabels = { ...COMMON_ISSUES,
  security_safeguards_not_described: ['Describe the safeguard that is intended.','Beschrijf welke maatregel is bedoeld.'],
  security_warning_signal_not_described: ['Name a change that should prompt review.','Noem een verandering die aanleiding geeft tot beoordeling.'],
  security_response_or_recovery_not_described: ['Describe the response or recovery approach to consider.','Beschrijf de te overwegen reactie- of herstelaanpak.'],
  security_review_date_missing: ['Set a review date for this plan.','Plan een beoordelingsdatum voor dit plan.'],
  security_report_incomplete: ['Complete the event or exercise report with its date and limits.','Vul de melding van de gebeurtenis of oefening aan met datum en beperkingen.'],
  security_report_finding_missing: ['Choose what the report says, including mixed or uncertain findings.','Kies wat de melding aangeeft, ook bij gemengde of onzekere bevindingen.'],
  security_report_needs_evidence: ['Link current sources to this reported observation.','Koppel actuele bronnen aan deze gemelde waarneming.'],
  security_observation_future: ['A report cannot be dated in the future.','Een melding kan niet in de toekomst worden gedateerd.'],
  security_review_due: ['Review this plan or reported observation.','Beoordeel dit plan of de gemelde waarneming opnieuw.'],
  security_review_before_observation: ['The review date cannot precede the observation.','De beoordelingsdatum kan niet vóór de waarneming liggen.'],
  security_plan_contains_report: ['Choose an event or exercise record to enter an observation.','Kies een gebeurtenis- of oefenregistratie om een waarneming vast te leggen.'],
  field_record_type: ['Choose a reported event or exercise to record an observation; a plan is not a report.','Kies een gemelde gebeurtenis of oefening om een waarneming vast te leggen; een plan is geen melding.'],
  field_observed_condition: ['Describe what was reported without credentials, exploit instructions or personal details.','Beschrijf wat is gemeld zonder inloggegevens, exploit-instructies of persoonsgegevens.'],
  field_finding: ['Choose the reported finding.','Kies de gemelde bevinding.'],
  field_review_on: ['Set a review date that does not precede the observation.','Plan een beoordelingsdatum die niet vóór de waarneming ligt.'],
}

export default function SecurityPrivacyKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <SecurityPrivacyReview review={review} locale={locale} issueLabels={issueLabels} />
}
