export const QUALITY_AREAS = ['direction', 'assurance', 'control', 'improvement', 'oversight']
export const QUALITY_SOURCE_FIELDS = QUALITY_AREAS.map(area => `${area}_evidence_links`)

export function qualityEvidenceOccurrences(register) {
  return Array.isArray(register?.items) ? register.items.reduce((sum, item) => sum + QUALITY_SOURCE_FIELDS.reduce((count, key) => count + (Array.isArray(item?.[key]) ? item[key].length : 0), Array.isArray(item?.evidence_links) ? item.evidence_links.length : 0), 0) : 0
}
