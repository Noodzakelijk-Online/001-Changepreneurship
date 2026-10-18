import { IP_INNOVATION_AREAS } from './ipInnovationContract.js'

export const IP_INNOVATION_SOURCE_FIELDS = IP_INNOVATION_AREAS.map(area => `${area}_evidence_links`)

export function ipInnovationEvidenceOccurrences(register) {
  return Array.isArray(register?.items)
    ? register.items.reduce((sum, item) => sum + IP_INNOVATION_SOURCE_FIELDS.reduce((count, key) => count + (Array.isArray(item?.[key]) ? item[key].length : 0), Array.isArray(item?.evidence_links) ? item.evidence_links.length : 0), 0)
    : 0
}
