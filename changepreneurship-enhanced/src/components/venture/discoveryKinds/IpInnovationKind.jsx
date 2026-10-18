import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import IpInnovationReview from '../IpInnovationReview.jsx'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { IP_INNOVATION_AREAS, IP_INNOVATION_AREA_LABELS, IP_INNOVATION_ENUMS } from '../../../lib/ipInnovationContract.js'
import { IP_INNOVATION_COPY, IP_INNOVATION_GROUP_FIELDS, IP_INNOVATION_LABELS, IP_INNOVATION_SECTIONS, IP_INNOVATION_SECTIONS_NL } from '../../../lib/ipInnovationCopy.js'

const descriptor = {
  kind: 'ip_innovation', copy: IP_INNOVATION_COPY, labels: IP_INNOVATION_LABELS, enums: IP_INNOVATION_ENUMS,
  defaults: Object.fromEntries(Object.keys(IP_INNOVATION_ENUMS).map(key => [key, 'unknown'])),
  sections: { en: IP_INNOVATION_SECTIONS, nl: IP_INNOVATION_SECTIONS_NL }, optionalId: section => `ip-innovation-${section}-details`, optionalCopy: () => 'optional',
  subgroups: Object.fromEntries(IP_INNOVATION_AREAS.map(area => [area, [
    { key: `${area}-plan`, label: { en: 'Plan or decision', nl: 'Plan of beslissing' }, fields: IP_INNOVATION_GROUP_FIELDS[area].slice(0, IP_INNOVATION_GROUP_FIELDS[area].indexOf(`${area}_observation`)) },
    { key: `${area}-review`, label: { en: 'Reported status and source', nl: 'Gemelde status en bron' }, fields: IP_INNOVATION_GROUP_FIELDS[area].slice(IP_INNOVATION_GROUP_FIELDS[area].indexOf(`${area}_observation`)) },
  ]]))
}
const issueLabels = { ...COMMON_ISSUES }
for (const area of IP_INNOVATION_AREAS) {
  const [en, nl] = IP_INNOVATION_AREA_LABELS[area]
  issueLabels[`ip_innovation_${area}_reported_in_place`] = [`The reported ${en.toLowerCase()} needs a current dated source.`, `De gemelde ${nl.toLowerCase()} vraagt om een actuele gedateerde bron.`]
  issueLabels[`ip_innovation_${area}_needs_change`] = [`Review the reported change needed for ${en.toLowerCase()}.`, `Beoordeel de gemelde wijzigingsbehoefte voor ${nl.toLowerCase()}.`]
  issueLabels[`ip_innovation_${area}_mixed`] = [`Review the mixed report for ${en.toLowerCase()}.`, `Beoordeel de gemengde melding voor ${nl.toLowerCase()}.`]
  issueLabels[`ip_innovation_${area}_scope_or_role_missing`] = [`Add a venture scope and accountable role for ${en.toLowerCase()}.`, `Vul de ondernemingsscope en verantwoordelijke rol in voor ${nl.toLowerCase()}.`]
  issueLabels[`ip_innovation_${area}_needs_evidence`] = [`Review the ${en.toLowerCase()} report against its own source.`, `Controleer de melding over ${nl.toLowerCase()} met de eigen bron.`]
  issueLabels[`ip_innovation_${area}_not_applicable_needs_reason`] = [`Explain why ${en.toLowerCase()} does not apply.`, `Leg uit waarom ${nl.toLowerCase()} niet van toepassing is.`]
  issueLabels[`ip_innovation_${area}_future`] = [`The ${en.toLowerCase()} observation date is in the future.`, `De observatiedatum voor ${nl.toLowerCase()} ligt in de toekomst.`]
}
issueLabels.ip_innovation_review_date_missing = ['Set a date to revisit this plan.', 'Plan een datum om dit plan opnieuw te bekijken.']
issueLabels.ip_innovation_review_due = ['Review this innovation and IP plan.', 'Beoordeel dit innovatie- en IE-plan opnieuw.']
issueLabels.ip_innovation_review_before_observation = ['The review date cannot precede a reported observation.', 'De herbeoordelingsdatum kan niet vóór de gemelde waarneming liggen.']

export default function IpInnovationKind(props) { return <DiscoveryRegisterShell {...props} descriptor={descriptor} /> }
export function DiscoveryReview({ review }) { const { locale } = useI18n(); return <IpInnovationReview review={review} locale={locale} issueLabels={issueLabels} /> }
