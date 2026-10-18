import { DATA_KNOWLEDGE_AREAS } from './dataKnowledgeContract.js'

export const DATA_KNOWLEDGE_SOURCE_FIELDS = DATA_KNOWLEDGE_AREAS.map(area => `${area}_evidence_links`)

export function dataKnowledgeEvidenceOccurrences(register) {
  return Array.isArray(register?.items)
    ? register.items.reduce((sum, item) => sum + DATA_KNOWLEDGE_SOURCE_FIELDS.reduce((count, key) => count + (Array.isArray(item?.[key]) ? item[key].length : 0), Array.isArray(item?.evidence_links) ? item.evidence_links.length : 0), 0)
    : 0
}
