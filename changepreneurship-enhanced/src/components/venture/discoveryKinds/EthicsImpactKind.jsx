import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import EthicsImpactReview from '../EthicsImpactReview.jsx'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { ETHICS_IMPACT_COPY, ETHICS_IMPACT_ENUMS, ETHICS_IMPACT_LABELS, ETHICS_IMPACT_SECTIONS, ETHICS_IMPACT_SECTIONS_NL } from '../../../lib/ethicsImpactCopy.js'

const descriptor = { kind: 'ethics_impact_sustainability', copy: ETHICS_IMPACT_COPY, labels: ETHICS_IMPACT_LABELS, enums: ETHICS_IMPACT_ENUMS,
  defaults: { record_type: 'plan', focus_area: 'unknown', declared_relevance: 'unknown', declared_state: 'unknown', finding: 'unknown' },
  sections: { en: ETHICS_IMPACT_SECTIONS, nl: ETHICS_IMPACT_SECTIONS_NL },
  optionalId: section => `ethics-impact-${section}-details`, optionalCopy: () => 'scopeDetails' }
const issueLabels = { ...COMMON_ISSUES,
  impact_focus_unresolved: ['Choose an area or explain why it is unknown.', 'Kies een gebied of leg uit waarom het onbekend is.'],
  impact_relevance_needs_human: ['Ask a responsible person to consider relevance; this tool does not decide it.', 'Laat een verantwoordelijke persoon de relevantie beoordelen; dit hulpmiddel beslist dat niet.'],
  impact_affected_groups_missing: ['Describe who may be affected, including groups not yet heard.', 'Beschrijf wie geraakt kan worden, ook groepen die nog niet zijn gehoord.'],
  impact_effect_missing: ['Describe the possible or observed effect to review.', 'Beschrijf het mogelijke of waargenomen effect.'],
  impact_review_date_missing: ['Set a review date.', 'Plan een beoordelingsdatum.'],
  impact_report_state_unresolved: ['Choose a reported status.', 'Kies een gemelde status.'],
  impact_report_needs_evidence: ['Link current sources to the report.', 'Koppel actuele bronnen aan de melding.'],
  impact_report_future: ['A report cannot be dated in the future.', 'Een melding kan niet in de toekomst worden gedateerd.'],
  impact_review_due: ['Review this question or report.', 'Beoordeel deze vraag of melding opnieuw.'],
  impact_plan_contains_report: ['Choose a reported record for observed information.', 'Kies een gemelde registratie voor waargenomen informatie.'],
}

export default function EthicsImpactKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) { const { locale } = useI18n(); return <EthicsImpactReview review={review} locale={locale} issueLabels={issueLabels} /> }
