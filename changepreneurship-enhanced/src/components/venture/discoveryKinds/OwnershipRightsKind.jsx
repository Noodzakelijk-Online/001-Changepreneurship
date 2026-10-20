import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import OwnershipRightsReview from '../OwnershipRightsReview.jsx'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { OWNERSHIP_RIGHTS_COPY, OWNERSHIP_RIGHTS_ENUMS, OWNERSHIP_RIGHTS_LABELS, OWNERSHIP_RIGHTS_SECTIONS, OWNERSHIP_RIGHTS_SECTIONS_NL } from '../../../lib/ownershipRightsCopy.js'

const descriptor = {
  kind: 'ownership_rights', copy: OWNERSHIP_RIGHTS_COPY, labels: OWNERSHIP_RIGHTS_LABELS,
  enums: OWNERSHIP_RIGHTS_ENUMS, defaults: { record_type: 'plan', ownership_state: 'unknown' },
  sections: { en: OWNERSHIP_RIGHTS_SECTIONS, nl: OWNERSHIP_RIGHTS_SECTIONS_NL },
  optionalId: section => `ownership-rights-${section}-details`, optionalCopy: () => 'scopeDetails',
}

const issueLabels = { ...COMMON_ISSUES,
  ownership_contributions_not_described: ['Describe the contribution or responsibility in scope.', 'Beschrijf de bijdrage of verantwoordelijkheid in scope.'],
  ownership_economic_terms_not_described: ['Describe the intended or reported economic rights.', 'Beschrijf de bedoelde of gemelde economische rechten.'],
  ownership_decision_terms_not_described: ['Describe the intended or reported information or decision rights.', 'Beschrijf de bedoelde of gemelde informatie- of besluitrechten.'],
  ownership_change_terms_not_described: ['Describe conditions that may change or end the arrangement.', 'Beschrijf voorwaarden die de afspraak kunnen wijzigen of beëindigen.'],
  ownership_review_date_missing: ['Set a review date.', 'Plan een beoordelingsdatum.'],
  ownership_report_state_unresolved: ['Choose a reported state for this record.', 'Kies een gemelde status voor deze registratie.'],
  ownership_report_needs_evidence: ['Link current sources to this reported arrangement or change.', 'Koppel actuele bronnen aan deze gemelde afspraak of wijziging.'],
  ownership_observation_future: ['A report cannot be dated in the future.', 'Een melding kan niet in de toekomst worden gedateerd.'],
  ownership_review_due: ['Review this arrangement or report.', 'Beoordeel deze afspraak of melding opnieuw.'],
  ownership_review_before_observation: ['The review date cannot precede the reported arrangement or change.', 'De beoordelingsdatum kan niet vóór de gemelde afspraak of wijziging liggen.'],
  ownership_plan_contains_report: ['Choose a reported arrangement or change to enter an observation.', 'Kies een gemelde afspraak of wijziging om een waarneming vast te leggen.'],
  field_record_type: ['A plan is not a report; choose a reported arrangement or change for observed information.', 'Een plan is geen melding; kies een gemelde afspraak of wijziging voor waargenomen informatie.'],
  field_ownership_state: ['Choose a status consistent with a plan or reported record.', 'Kies een status die past bij een plan of gemelde registratie.'],
  field_observed_condition: ['Describe the reported arrangement or change without personal names.', 'Beschrijf de gemelde afspraak of wijziging zonder persoonsnamen.'],
  field_observed_on: ['Set the date of the reported arrangement or change.', 'Vul de datum van de gemelde afspraak of wijziging in.'],
  field_finding_reason: ['Explain what the report supports and what remains uncertain.', 'Licht toe wat de melding ondersteunt en wat onzeker blijft.'],
  field_review_on: ['Set a review date that does not precede the report.', 'Plan een beoordelingsdatum die niet vóór de melding ligt.'],
}

export default function OwnershipRightsKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <OwnershipRightsReview review={review} locale={locale} issueLabels={issueLabels} />
}
