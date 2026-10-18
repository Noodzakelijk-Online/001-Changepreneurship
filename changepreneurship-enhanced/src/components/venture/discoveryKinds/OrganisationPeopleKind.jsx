import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import OrganisationPeopleReview from '../OrganisationPeopleReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { ORGANISATION_PEOPLE_COPY, ORGANISATION_PEOPLE_GROUP_FIELDS, ORGANISATION_PEOPLE_LABELS, ORGANISATION_PEOPLE_SECTIONS, ORGANISATION_PEOPLE_SECTIONS_NL } from '../../../lib/organisationPeopleCopy'
import { ORGANISATION_PEOPLE_AREA_LABELS, ORGANISATION_PEOPLE_ENUMS } from '../../../lib/organisationPeopleContract'
import { ORGANISATION_PEOPLE_AREAS } from '../../../lib/organisationPeopleContract'
const descriptor = {
  kind:'organisation_people', copy:ORGANISATION_PEOPLE_COPY, labels:ORGANISATION_PEOPLE_LABELS, enums:ORGANISATION_PEOPLE_ENUMS,
  defaults:Object.fromEntries(Object.keys(ORGANISATION_PEOPLE_ENUMS).map(key => [key,'unknown'])),
  sections:{en:ORGANISATION_PEOPLE_SECTIONS, nl:ORGANISATION_PEOPLE_SECTIONS_NL}, optionalId:section => `organisation-people-${section}-details`, optionalCopy:() => 'scopeDetails',
  subgroups:Object.fromEntries(Object.entries(ORGANISATION_PEOPLE_GROUP_FIELDS).map(([area,fields]) => {
    const section = {structure:'structure_and_roles',workforce_plan:'capacity_and_transitions',development:'learning_and_recognition',culture_and_care:'culture_and_care',review:'review_and_connections'}[area]
    return [section, [
      {key:`${area}-focus`,label:{en:ORGANISATION_PEOPLE_AREA_LABELS[area][0],nl:ORGANISATION_PEOPLE_AREA_LABELS[area][1]},fields:fields.slice(0,fields.indexOf(`${area}_state`)+1)},
      {key:`${area}-details`,label:{en:'Plan details and source',nl:'Plangegevens en bron'},fields:fields.slice(fields.indexOf(`${area}_state`)+1)},
    ]]
  }))
}
const issueLabels = {...COMMON_ISSUES,
  organisation_people_review_date_missing:['Set a date to revisit this plan.','Plan een datum om dit plan opnieuw te bekijken.'],
  organisation_people_review_due:['Review this organisation-level plan.','Beoordeel dit organisatieplan opnieuw.'],
  organisation_people_review_before_observation:['The review date cannot precede an observation.','De herbeoordelingsdatum kan niet vóór de observatie liggen.'],
}
for (const area of ORGANISATION_PEOPLE_AREAS) {
  const [en,nl] = ORGANISATION_PEOPLE_AREA_LABELS[area]
  issueLabels[`organisation_people_${area}_scope_or_role_missing`] = [`Add the covered organisation scope and accountable role for ${en.toLowerCase()}.`,`Vul de organisatiescope en verantwoordelijke rol in voor ${nl.toLowerCase()}.`]
  issueLabels[`organisation_people_${area}_needs_evidence`] = [`Review the organisation-level report about ${en.toLowerCase()} against its own source.`,`Controleer de melding op organisatieniveau over ${nl.toLowerCase()} met de eigen bron.`]
  issueLabels[`organisation_people_${area}_not_applicable_needs_reason`] = [`Explain why ${en.toLowerCase()} does not apply.`,`Leg uit waarom ${nl.toLowerCase()} niet van toepassing is.`]
  issueLabels[`organisation_people_${area}_future`] = [`The ${en.toLowerCase()} observation date is in the future.`,`De observatiedatum voor ${nl.toLowerCase()} ligt in de toekomst.`]
  for (const state of ['reported_in_place','needs_change','mixed']) issueLabels[`organisation_people_${area}_${state}`] = [`The reported ${en.toLowerCase()} status needs review.`,`De gemelde status voor ${nl.toLowerCase()} vraagt om beoordeling.`]
}
export default function OrganisationPeopleKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({review}) { const {locale} = useI18n(); return <OrganisationPeopleReview review={review} locale={locale} issueLabels={issueLabels} /> }
