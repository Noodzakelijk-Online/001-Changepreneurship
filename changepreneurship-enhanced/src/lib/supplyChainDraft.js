export const SUPPLY_CHAIN_SCOPES=['selection','contract','onboarding','delivery','acceptance','offboarding','disruption','recovery','ethical','performance','risk']
export const SUPPLY_CHAIN_SOURCE_FIELDS=SUPPLY_CHAIN_SCOPES.map(scope=>scope+'_evidence_links')
export function supplyChainEvidenceOccurrences(value){
 if(!value||!Array.isArray(value.items))return 0
 return value.items.reduce((total,item)=>total+['evidence_links',...SUPPLY_CHAIN_SOURCE_FIELDS].reduce((sum,key)=>sum+(Array.isArray(item?.[key])?item[key].length:0),0),0)
}
