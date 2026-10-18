import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import TechnologyArchitectureReview from '../TechnologyArchitectureReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { TECHNOLOGY_ARCHITECTURE_COPY, TECHNOLOGY_ARCHITECTURE_GROUP_FIELDS, TECHNOLOGY_ARCHITECTURE_LABELS, TECHNOLOGY_ARCHITECTURE_SECTIONS, TECHNOLOGY_ARCHITECTURE_SECTIONS_NL } from '../../../lib/technologyArchitectureCopy.js'
import { TECHNOLOGY_ARCHITECTURE_AREA_LABELS, TECHNOLOGY_ARCHITECTURE_ENUMS, TECHNOLOGY_ARCHITECTURE_AREAS } from '../../../lib/technologyArchitectureContract.js'
const descriptor={kind:'technology_architecture',copy:TECHNOLOGY_ARCHITECTURE_COPY,labels:TECHNOLOGY_ARCHITECTURE_LABELS,enums:TECHNOLOGY_ARCHITECTURE_ENUMS,
  defaults:Object.fromEntries(Object.keys(TECHNOLOGY_ARCHITECTURE_ENUMS).map(key=>[key,'unknown'])),
  sections:{en:TECHNOLOGY_ARCHITECTURE_SECTIONS,nl:TECHNOLOGY_ARCHITECTURE_SECTIONS_NL},optionalId:section=>`technology-architecture-${section}-details`,optionalCopy:()=> 'scopeDetails',
  subgroups:Object.fromEntries(Object.entries(TECHNOLOGY_ARCHITECTURE_GROUP_FIELDS).map(([area,fields])=>[area,[
    {key:`${area}-plan`,label:{en:TECHNOLOGY_ARCHITECTURE_AREA_LABELS[area][0],nl:TECHNOLOGY_ARCHITECTURE_AREA_LABELS[area][1]},fields:fields.slice(0,fields.indexOf(`${area}_state`)+1)},
    {key:`${area}-review`,label:{en:'Reported status and source',nl:'Gemelde status en bron'},fields:fields.slice(fields.indexOf(`${area}_state`)+1)}
  ]]))
}
const issueLabels={...COMMON_ISSUES,
  technology_architecture_review_date_missing:['Set a date to revisit this plan.','Plan een datum om dit plan opnieuw te bekijken.'],
  technology_architecture_review_due:['Review this technology plan.','Beoordeel dit technologieplan opnieuw.'],
  technology_architecture_review_before_observation:['The review date cannot precede a reported observation.','De herbeoordelingsdatum kan niet vóór de gemelde waarneming liggen.']}
for(const area of TECHNOLOGY_ARCHITECTURE_AREAS){const [en,nl]=TECHNOLOGY_ARCHITECTURE_AREA_LABELS[area]
  issueLabels[`technology_architecture_${area}_reported_in_place`]=[`The reported ${en.toLowerCase()} needs a current dated source.`,`De gemelde status voor ${nl.toLowerCase()} vraagt om een actuele gedateerde bron.`]
  issueLabels[`technology_architecture_${area}_needs_change`]=[`Review the reported change needed for ${en.toLowerCase()}.`,`Beoordeel de gemelde wijzigingsbehoefte voor ${nl.toLowerCase()}.`]
  issueLabels[`technology_architecture_${area}_mixed`]=[`Review the mixed report for ${en.toLowerCase()}.`,`Beoordeel de gemengde melding voor ${nl.toLowerCase()}.`]
  issueLabels[`technology_architecture_${area}_scope_or_role_missing`]=[`Add a venture scope and accountable role for ${en.toLowerCase()}.`,`Vul de venturescope en verantwoordelijke rol in voor ${nl.toLowerCase()}.`]
  issueLabels[`technology_architecture_${area}_needs_evidence`]=[`Review the ${en.toLowerCase()} report against its own source.`,`Controleer de melding over ${nl.toLowerCase()} met de eigen bron.`]
  issueLabels[`technology_architecture_${area}_not_applicable_needs_reason`]=[`Explain why ${en.toLowerCase()} does not apply.`,`Leg uit waarom ${nl.toLowerCase()} niet van toepassing is.`]
  issueLabels[`technology_architecture_${area}_future`]=[`The ${en.toLowerCase()} observation date is in the future.`,`De observatiedatum voor ${nl.toLowerCase()} ligt in de toekomst.`]
}
export default function TechnologyArchitectureKind(props){return <DiscoveryRegisterShell {...props} descriptor={descriptor}/>}
export function DiscoveryReview({review}){const {locale}=useI18n();return <TechnologyArchitectureReview review={review} locale={locale} issueLabels={issueLabels}/>}
