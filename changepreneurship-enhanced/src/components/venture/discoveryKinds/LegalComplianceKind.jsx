import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import LegalComplianceReview from '../LegalComplianceReview.jsx'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { LEGAL_COMPLIANCE_COPY, LEGAL_COMPLIANCE_ENUMS, LEGAL_COMPLIANCE_LABELS, LEGAL_COMPLIANCE_SECTIONS, LEGAL_COMPLIANCE_SECTIONS_NL } from '../../../lib/legalComplianceCopy.js'

const descriptor = {
  kind: 'legal_compliance', copy: LEGAL_COMPLIANCE_COPY, labels: LEGAL_COMPLIANCE_LABELS,
  enums: LEGAL_COMPLIANCE_ENUMS, defaults: { record_type: 'plan', requirement_area: 'unknown', declared_applicability: 'unknown', declared_state: 'unknown', finding: 'unknown' },
  sections: { en: LEGAL_COMPLIANCE_SECTIONS, nl: LEGAL_COMPLIANCE_SECTIONS_NL },
  optionalId: section => `legal-compliance-${section}-details`, optionalCopy: () => 'scopeDetails',
}

const issueLabels = { ...COMMON_ISSUES,
  legal_area_unresolved: ['Choose a topic or mark why it is unknown.', 'Kies een onderwerp of leg uit waarom dit onbekend is.'],
  legal_applicability_needs_human: ['Ask a responsible human to assess applicability; this tool does not decide it.', 'Laat een verantwoordelijke persoon toepasselijkheid beoordelen; dit hulpmiddel beslist dat niet.'],
  legal_jurisdiction_missing: ['Identify the relevant country, region or local area.', 'Vermeld het relevante land, gebied of de lokale regio.'],
  legal_authority_reference_missing: ['Add an official authority or source for human review.', 'Voeg een officiële instantie of bron toe voor menselijke beoordeling.'],
  legal_question_missing: ['Describe the obligation or question to review.', 'Beschrijf de verplichting of vraag die moet worden beoordeeld.'],
  legal_review_date_missing: ['Set a review date.', 'Plan een beoordelingsdatum.'],
  legal_report_state_unresolved: ['Choose a reported status for this record.', 'Kies een gemelde status voor deze registratie.'],
  legal_report_needs_evidence: ['Link current sources to this report.', 'Koppel actuele bronnen aan deze melding.'],
  legal_report_future: ['A report cannot be dated in the future.', 'Een melding kan niet in de toekomst worden gedateerd.'],
  legal_review_due: ['Review this obligation question.', 'Beoordeel deze verplichtingsvraag opnieuw.'],
  legal_review_before_observation: ['The review date cannot precede the report.', 'De beoordelingsdatum kan niet vóór de melding liggen.'],
  legal_plan_contains_report: ['Choose a reported obligation or review for observed information.', 'Kies een gemelde verplichting of beoordeling voor waargenomen informatie.'],
  field_record_type: ['A plan is not a report; choose a reported record for observed information.', 'Een plan is geen melding; kies een gemelde registratie voor waargenomen informatie.'],
  field_declared_state: ['Choose a state consistent with a plan or reported record.', 'Kies een status die past bij een plan of gemelde registratie.'],
  field_observed_obligation_or_change: ['Describe the reported obligation or change.', 'Beschrijf de gemelde verplichting of wijziging.'],
  field_observed_on: ['Set the date of the reported information.', 'Vul de datum van de gemelde informatie in.'],
  field_finding: ['Choose what the report indicates.', 'Kies wat de melding aangeeft.'],
  field_finding_reason: ['Explain what the report supports and what remains uncertain.', 'Licht toe wat de melding ondersteunt en wat onzeker blijft.'],
  field_review_on: ['Set a review date that does not precede the report.', 'Plan een beoordelingsdatum die niet vóór de melding ligt.'],
}

export default function LegalComplianceKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <LegalComplianceReview review={review} locale={locale} issueLabels={issueLabels} />
}
