export { ORGANISATION_PEOPLE_AREAS } from './organisationPeopleContract.js'
export const ORGANISATION_PEOPLE_SOURCE_FIELDS = ['structure','workforce_plan','development','culture_and_care','review'].map(area => `${area}_evidence_links`)
export function organisationPeopleEvidenceOccurrences(register) {
  return Array.isArray(register?.items) ? register.items.reduce((sum, item) => sum + ORGANISATION_PEOPLE_SOURCE_FIELDS.reduce((count, key) => count + (Array.isArray(item?.[key]) ? item[key].length : 0), Array.isArray(item?.evidence_links) ? item.evidence_links.length : 0), 0) : 0
}
