import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import QualityManagementReview from '../QualityManagementReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { QUALITY_COPY, QUALITY_ENUMS, QUALITY_GROUP_FIELDS, QUALITY_LABELS, QUALITY_SECTIONS, QUALITY_SECTIONS_NL } from '../../../lib/qualityManagementCopy'
import { QUALITY_AREA_LABELS } from '../../../lib/qualityManagementContract'
import { QUALITY_AREAS } from '../../../lib/qualityManagementDraft'

const descriptor = {
  kind: 'quality_management', copy: QUALITY_COPY, labels: QUALITY_LABELS, enums: QUALITY_ENUMS,
  defaults: Object.fromEntries(Object.keys(QUALITY_ENUMS).map(key => [key, 'unknown'])),
  sections: { en: QUALITY_SECTIONS, nl: QUALITY_SECTIONS_NL },
  optionalId: section => `quality-management-${section}-details`, optionalCopy: () => 'scopeDetails',
  subgroups: Object.fromEntries(Object.entries(QUALITY_GROUP_FIELDS).map(([area, fields]) => {
    const section = { direction:'direction_and_requirements', assurance:'prevent_and_assure', control:'check_and_respond', improvement:'learn_and_improve', oversight:'review_and_connections' }[area]
    const topics = fields.slice(0, fields.indexOf(`${area}_state`) + 1)
    const details = fields.slice(topics.length)
    return [section, [
      { key: `${area}-focus`, label: { en: QUALITY_AREA_LABELS[area][0], nl: QUALITY_AREA_LABELS[area][1] }, fields: topics },
      { key: `${area}-details`, label: { en: 'Evidence and details', nl: 'Bewijs en details' }, fields: details },
    ]]
  })),
}
const issueLabels = { ...COMMON_ISSUES,
  quality_direction_needs_evidence: ['Review the requirements report against its own current source.', 'Controleer de melding over vereisten met de eigen actuele bron.'],
  quality_assurance_needs_evidence: ['Review the prevention report against its own current source.', 'Controleer de melding over preventie met de eigen actuele bron.'],
  quality_control_needs_evidence: ['Review the control report against its own current source.', 'Controleer de melding over controle met de eigen actuele bron.'],
  quality_improvement_needs_evidence: ['Review the improvement report against its own current source.', 'Controleer de melding over verbetering met de eigen actuele bron.'],
  quality_oversight_needs_evidence: ['Review the oversight report against its own current source.', 'Controleer de melding over beoordeling met de eigen actuele bron.'],
}
for (const area of QUALITY_AREAS) {
  const [en, nl] = QUALITY_AREA_LABELS[area]
  const stateText = { reported_effective:['reported as working','gemeld als werkend'], needs_change:['a change is needed','een aanpassing nodig'], mixed:['mixed','gemengd'] }
  for (const state of Object.keys(stateText)) issueLabels[`quality_${area}_${state}`] = [`The report about ${en.toLowerCase()} needs review (${stateText[state][0]}); check the underlying details.`, `De melding over ${nl.toLowerCase()} vraagt beoordeling (${stateText[state][1]}); bekijk de onderliggende gegevens.`]
  issueLabels[`quality_${area}_ownership_or_scope_missing`] = [`Add an owner and scope for ${en.toLowerCase()}.`, `Voeg een verantwoordelijke en scope toe voor ${nl.toLowerCase()}.`]
  issueLabels[`quality_${area}_not_applicable_needs_reason`] = [`Explain why ${en.toLowerCase()} does not apply.`, `Leg uit waarom ${nl.toLowerCase()} niet van toepassing is.`]
  issueLabels[`quality_${area}_observation_incomplete`] = [`Add the missing description or date for ${en.toLowerCase()}.`, `Vul de ontbrekende beschrijving of datum in voor ${nl.toLowerCase()}.`]
  issueLabels[`quality_${area}_future`] = [`The ${en.toLowerCase()} observation date is in the future.`, `De observatiedatum voor ${nl.toLowerCase()} ligt in de toekomst.`]
}
Object.assign(issueLabels, {
  quality_review_date_missing:['Set a date to review the quality record.','Plan een datum om het kwaliteitsrecord opnieuw te beoordelen.'],
  quality_review_due:['Review this quality record.','Beoordeel dit kwaliteitsrecord opnieuw.'],
  quality_review_before_observation:['The review date cannot precede the observation.','De beoordelingsdatum kan niet vóór de observatie liggen.'],
})

export default function QualityManagementKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) {
  const { locale } = useI18n()
  return <QualityManagementReview review={review} locale={locale} issueLabels={issueLabels} />
}
