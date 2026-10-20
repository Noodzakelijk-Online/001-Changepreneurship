export { CAPABILITIES_ASSETS_AREAS } from './capabilitiesAssetsContract.js'
export const CAPABILITIES_ASSETS_SOURCE_FIELDS=['capability_direction','resource_access','assets_and_rights','gaps_and_options','review'].map(area=>`${area}_evidence_links`)
export function capabilitiesAssetsEvidenceOccurrences(register){return Array.isArray(register?.items)?register.items.reduce((sum,item)=>sum+CAPABILITIES_ASSETS_SOURCE_FIELDS.reduce((count,key)=>count+(Array.isArray(item?.[key])?item[key].length:0),Array.isArray(item?.evidence_links)?item.evidence_links.length:0),0):0}
