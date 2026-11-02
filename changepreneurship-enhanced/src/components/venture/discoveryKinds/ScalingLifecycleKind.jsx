import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import ScalingLifecycleReview from '../ScalingLifecycleReview.jsx'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { SCALING_LIFECYCLE_COPY, SCALING_LIFECYCLE_ENUMS, SCALING_LIFECYCLE_LABELS, SCALING_LIFECYCLE_SECTIONS, SCALING_LIFECYCLE_SECTIONS_NL } from '../../../lib/scalingLifecycleCopy.js'

const descriptor = {
  kind: 'scaling_lifecycle', copy: SCALING_LIFECYCLE_COPY, labels: SCALING_LIFECYCLE_LABELS,
  enums: SCALING_LIFECYCLE_ENUMS, defaults: { record_type: 'plan', lifecycle_phase: 'unknown', transition_intent: 'unknown', transition_state: 'unknown', finding: 'unknown' },
  sections: { en: SCALING_LIFECYCLE_SECTIONS, nl: SCALING_LIFECYCLE_SECTIONS_NL },
  optionalId: section => `scaling-lifecycle-${section}-details`, optionalCopy: () => 'scopeDetails',
}

const issueLabels = { ...COMMON_ISSUES,
  scaling_phase_unresolved: ['Describe the venture’s phase in your own terms.', 'Beschrijf de fase van de onderneming in eigen woorden.'],
  scaling_intent_unresolved: ['Choose a direction or mark it not applicable.', 'Kies een richting of geef aan dat die niet van toepassing is.'],
  scaling_decision_conditions_missing: ['Describe what would prompt a review.', 'Beschrijf wat aanleiding is voor heroverweging.'],
  scaling_sequence_missing: ['Describe an indicative sequence or horizon.', 'Beschrijf een mogelijke volgorde of tijdshorizon.'],
  scaling_capacity_context_missing: ['Consider capacity, skills, funding or other investment.', 'Overweeg capaciteit, vaardigheden, financiering of andere investering.'],
  scaling_guardrails_missing: ['Describe what should be protected during change.', 'Beschrijf wat tijdens verandering beschermd moet blijven.'],
  scaling_review_date_missing: ['Set a review date.', 'Plan een beoordelingsdatum.'],
  scaling_continuity_context_missing: ['Describe continuity or handover needs.', 'Beschrijf behoeften rond continuïteit of overdracht.'],
  scaling_report_state_unresolved: ['Choose the reported state.', 'Kies de gemelde status.'],
  scaling_report_needs_evidence: ['Link current sources to this report.', 'Koppel actuele bronnen aan deze melding.'],
  scaling_report_future: ['A report cannot be dated in the future.', 'Een melding kan niet in de toekomst worden gedateerd.'],
  scaling_review_due: ['Review this direction or report.', 'Beoordeel deze richting of melding opnieuw.'],
  scaling_review_before_observation: ['The review date cannot precede the report.', 'De beoordelingsdatum kan niet vóór de melding liggen.'],
  scaling_plan_contains_report: ['Choose a reported transition or review for observed information.', 'Kies een gemelde overgang of beoordeling voor waargenomen informatie.'],
  field_record_type: ['A plan is not a report; select a reported record for observed information.', 'Een plan is geen melding; kies een gemelde registratie voor waargenomen informatie.'],
  field_transition_state: ['Choose a state consistent with a plan or reported record.', 'Kies een status die past bij een plan of gemelde registratie.'],
  field_observed_change: ['Describe the reported transition or review.', 'Beschrijf de gemelde overgang of beoordeling.'],
  field_observed_on: ['Set the date of the reported transition or review.', 'Vul de datum van de gemelde overgang of beoordeling in.'],
  field_finding: ['Choose what the report indicates.', 'Kies wat de melding aangeeft.'],
  field_finding_reason: ['Explain what the report supports and what remains uncertain.', 'Licht toe wat de melding ondersteunt en wat onzeker blijft.'],
  field_review_on: ['Set a review date that does not precede the report.', 'Plan een beoordelingsdatum die niet vóór de melding ligt.'],
}

export default function ScalingLifecycleKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <ScalingLifecycleReview review={review} locale={locale} issueLabels={issueLabels} />
}
