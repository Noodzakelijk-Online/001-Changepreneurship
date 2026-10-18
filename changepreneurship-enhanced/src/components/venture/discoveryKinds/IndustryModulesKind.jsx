import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import IndustryModulesReview from '../IndustryModulesReview.jsx'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { INDUSTRY_MODULE_COPY, INDUSTRY_MODULE_ENUMS, INDUSTRY_MODULE_LABELS, INDUSTRY_MODULE_SECTIONS, INDUSTRY_MODULE_SECTIONS_NL } from '../../../lib/industryModulesCopy.js'

const descriptor = {
  kind: 'industry_modules', copy: INDUSTRY_MODULE_COPY, labels: INDUSTRY_MODULE_LABELS,
  enums: INDUSTRY_MODULE_ENUMS, defaults: { record_type: 'plan', declared_state: 'unknown', finding: 'unknown' },
  sections: { en: INDUSTRY_MODULE_SECTIONS, nl: INDUSTRY_MODULE_SECTIONS_NL },
  optionalId: section => `industry-modules-${section}-details`, optionalCopy: () => 'scopeDetails',
}

const issueLabels = { ...COMMON_ISSUES,
  industry_sector_missing: ['Describe the relevant sector or industry.', 'Beschrijf de relevante branche of sector.'],
  industry_geography_missing: ['Describe the geography in scope.', 'Beschrijf de geografische scope.'],
  industry_activity_missing: ['Describe the venture activity that raises the question.', 'Beschrijf de ventureactiviteit die de vraag oproept.'],
  industry_question_missing: ['State the question for a human specialist.', 'Formuleer de vraag voor een menselijke specialist.'],
  industry_source_missing: ['Add a current authoritative reference for human review.', 'Voeg een actuele gezaghebbende referentie toe voor menselijke beoordeling.'],
  industry_human_review_needed: ['A responsible human must decide whether and how this question applies.', 'Een verantwoordelijke persoon moet beoordelen of en hoe deze vraag van toepassing is.'],
  industry_specialist_role_missing: ['Name the specialist role needed for review.', 'Vermeld welke specialistische rol nodig is.'],
  industry_review_date_missing: ['Set a review date.', 'Plan een beoordelingsdatum.'],
  industry_report_needs_evidence: ['Link a current source to this reported specialist review.', 'Koppel een actuele bron aan deze gemelde specialistische beoordeling.'],
  industry_review_due: ['Review this question and its source.', 'Beoordeel deze vraag en bron opnieuw.'],
  industry_report_state_unresolved: ['Use a reported review record and describe the human-reported route or decision.', 'Gebruik een gemelde beoordeling en beschrijf de gemelde route of beslissing.'],
  industry_report_future: ['A reported review cannot be dated in the future.', 'Een gemelde beoordeling kan niet in de toekomst worden gedateerd.'],
  industry_review_before_observation: ['The review date cannot precede the reported review.', 'De beoordelingsdatum kan niet vóór de gemelde beoordeling liggen.'],
  industry_plan_contains_report: ['A plan is not a specialist-review report.', 'Een plan is geen melding van specialistische beoordeling.'],
  field_record_type: ['Choose a reported review record for observed specialist information.', 'Kies een gemelde beoordeling voor informatie van een specialist.'],
}

export default function IndustryModulesKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) { const { locale } = useI18n(); return <IndustryModulesReview review={review} locale={locale} issueLabels={issueLabels} /> }
