import DiscoveryRegisterShell from '../DiscoveryRegisterShell'
import CapabilitiesAssetsReview from '../CapabilitiesAssetsReview'
import { useI18n } from '../../../contexts/I18nContext'
import { COMMON_ISSUES } from '../discoveryRegisterCopy'
import { CAPABILITIES_ASSETS_COPY, CAPABILITIES_ASSETS_GROUP_FIELDS, CAPABILITIES_ASSETS_LABELS, CAPABILITIES_ASSETS_SECTIONS, CAPABILITIES_ASSETS_SECTIONS_NL } from '../../../lib/capabilitiesAssetsCopy'
import { CAPABILITIES_ASSETS_AREA_LABELS, CAPABILITIES_ASSETS_ENUMS, CAPABILITIES_ASSETS_AREAS } from '../../../lib/capabilitiesAssetsContract'
const descriptor={kind:'capabilities_assets',copy:CAPABILITIES_ASSETS_COPY,labels:CAPABILITIES_ASSETS_LABELS,enums:CAPABILITIES_ASSETS_ENUMS,
  defaults:Object.fromEntries(Object.keys(CAPABILITIES_ASSETS_ENUMS).map(key=>[key,'unknown'])),
  sections:{en:CAPABILITIES_ASSETS_SECTIONS,nl:CAPABILITIES_ASSETS_SECTIONS_NL},optionalId:section=>`capabilities-assets-${section}-details`,optionalCopy:()=> 'scopeDetails',
  subgroups:Object.fromEntries(Object.entries(CAPABILITIES_ASSETS_GROUP_FIELDS).map(([area,fields])=>{
    const section={capability_direction:'capability_direction',resource_access:'resource_access',assets_and_rights:'assets_and_rights',gaps_and_options:'gaps_and_options',review:'review_and_connections'}[area]
    return [section,[{key:`${area}-focus`,label:{en:CAPABILITIES_ASSETS_AREA_LABELS[area][0],nl:CAPABILITIES_ASSETS_AREA_LABELS[area][1]},fields:fields.slice(0,fields.indexOf(`${area}_state`)+1)},
      {key:`${area}-details`,label:{en:'Plan details and source',nl:'Plangegevens en bron'},fields:fields.slice(fields.indexOf(`${area}_state`)+1)}]]
  }))}
const issueLabels={...COMMON_ISSUES,capabilities_assets_review_date_missing:['Set a review date.','Vul een herbeoordelingsdatum in.'],capabilities_assets_review_due:['Review this capability and resource plan.','Beoordeel dit mogelijkheden- en middelenplan opnieuw.'],capabilities_assets_review_before_observation:['The review date cannot precede a reported observation.','De herbeoordelingsdatum kan niet vóór een gemelde observatie liggen.']}
for(const area of CAPABILITIES_ASSETS_AREAS){const [en,nl]=CAPABILITIES_ASSETS_AREA_LABELS[area]
  issueLabels[`capabilities_assets_${area}_reported_in_place`]=[`A reported ${en.toLowerCase()} status needs a dated source.`,`Voor de gemelde status van ${nl.toLowerCase()} is een gedateerde bron nodig.`]
  issueLabels[`capabilities_assets_${area}_scope_or_role_missing`]=[`Add the venture scope and accountable role for ${en.toLowerCase()}.`,`Vul de venturescope en verantwoordelijke rol in voor ${nl.toLowerCase()}.`]
  issueLabels[`capabilities_assets_${area}_needs_evidence`]=[`Review the report about ${en.toLowerCase()} against its own source.`,`Controleer de melding over ${nl.toLowerCase()} met de eigen bron.`]
  issueLabels[`capabilities_assets_${area}_not_applicable_needs_reason`]=[`Explain why ${en.toLowerCase()} does not apply.`,`Leg uit waarom ${nl.toLowerCase()} niet van toepassing is.`]
  issueLabels[`capabilities_assets_${area}_future`]=[`The ${en.toLowerCase()} observation date is in the future.`,`De observatiedatum voor ${nl.toLowerCase()} ligt in de toekomst.`]
  for(const state of ['reported_in_place','needs_change','mixed'])issueLabels[`capabilities_assets_${area}_${state}`]=[`The reported ${en.toLowerCase()} status needs review.`,`De gemelde status voor ${nl.toLowerCase()} vraagt om beoordeling.`]
}
export default function CapabilitiesAssetsKind(props){return <DiscoveryRegisterShell {...props} descriptor={descriptor}/>}
export function DiscoveryReview({review}){const {locale}=useI18n();return <CapabilitiesAssetsReview review={review} locale={locale} issueLabels={issueLabels}/>}
