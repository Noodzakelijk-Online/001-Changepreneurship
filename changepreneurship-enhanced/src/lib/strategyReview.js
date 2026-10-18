import { CONDITION_FIELDS, CONDITION_STATES, INTENDED_DECISIONS, OPTION_FIELDS } from './strategyDraft.js'
import { EVIDENCE_STATUSES, isEvidenceRecords } from './sourceRecords.js'
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const identity = value => typeof value === 'string' && /^[A-Za-z0-9_-]{1,80}$/.test(value)
const labels = {
  title: ['name', 'naam'], approach: ['approach', 'aanpak'], expected_outcome: ['expected outcome', 'verwachte uitkomst'], trade_off: ['trade-off', 'afweging'], resources_required: ['required resources', 'benodigde middelen'], dependencies: ['dependencies', 'afhankelijkheden'], risks: ['risks', 'risico’s'], reversibility: ['reversibility', 'omkeerbaarheid'], selection_criteria: ['selection criteria', 'keuzecriteria'], condition: ['review condition', 'beslisvoorwaarde'], limitations: ['limits and uncertainty', 'beperkingen en onzekerheid'], responsible_person: ['responsible person', 'verantwoordelijke'], review_on: ['review date', 'herbeoordelingsdatum'], observation: ['reported observation', 'gerapporteerde waarneming'], observed_on: ['observation date', 'waarnemingsdatum'], source: ['observation source', 'bron van de waarneming'],
}
export const STRATEGY_ISSUES = {
  ...Object.fromEntries(OPTION_FIELDS.map(key => [`option_${key}_missing`, [`Describe this option’s ${labels[key][0]}.`, `Beschrijf voor deze optie: ${labels[key][1]}.`]])),
  ...Object.fromEntries(CONDITION_FIELDS.map(key => [`condition_${key}_missing`, [`Record the ${labels[key][0]} for this condition.`, `Leg voor deze voorwaarde vast: ${labels[key][1]}.`]])),
  option_needs_evidence: ['This option needs its own current supporting sources.', 'Deze optie vraagt eigen actuele ondersteunende bronnen.'],
  condition_needs_evidence: ['This condition needs its own observation sources; account sources are not inherited.', 'Deze voorwaarde vraagt eigen waarnemingsbronnen; dossierbronnen worden niet overgenomen.'],
  condition_intended_decision_unknown: ['Describe the decision you would consider.', 'Beschrijf welke beslissing je zou overwegen.'],
  condition_observation_future: ['An observation cannot be dated in the future.', 'Een waarneming kan niet in de toekomst zijn gedateerd.'],
  condition_review_before_observation: ['The review date precedes the observation; check these dates.', 'De herbeoordeling staat vóór de waarneming; controleer de datums.'],
  condition_review_due: ['The review date has been reached; no decision has been executed.', 'De herbeoordelingsdatum is bereikt; er is geen beslissing uitgevoerd.'],
  condition_observed_reported: ['An observation was reported; review its meaning and the proposed decision.', 'Er is een waarneming gerapporteerd; beoordeel de betekenis en voorgestelde beslissing.'],
  condition_mixed_reported: ['Reported observations are mixed; preserve the uncertainty.', 'Gerapporteerde waarnemingen zijn gemengd; behoud de onzekerheid.'],
  pivot_condition_reported: ['A condition for considering a new direction was reported, not an instruction to change course.', 'Er is een voorwaarde voor het overwegen van een nieuwe koers gerapporteerd, geen opdracht om van koers te veranderen.'],
  abandonment_condition_reported: ['A condition for considering abandonment was reported, not an instruction to stop.', 'Er is een voorwaarde voor het overwegen van stoppen gerapporteerd, geen opdracht om te stoppen.'],
  strategy_scope_missing: ['Clarify what is included and deliberately excluded.', 'Maak duidelijk wat wel en bewust niet binnen de keuze valt.'],
  strategy_observation_context_missing: ['Describe how observations were obtained and their limits.', 'Beschrijf hoe waarnemingen zijn verkregen en wat hun beperkingen zijn.'],
  make_buy_context_missing: ['Describe responsibilities, resources and alternatives for this delivery choice.', 'Beschrijf verantwoordelijkheden, middelen en alternatieven voor deze leveringskeuze.'],
  foregone_alternative_context_missing: ['Describe what you give up when selecting this option.', 'Beschrijf wat je opgeeft wanneer je deze optie kiest.'],
  dependency_needs_review: ['Review the selected component connections.', 'Beoordeel de geselecteerde componentverbindingen.'],
  dependency_unavailable: ['A selected connection is unavailable; explicitly remove or restore it.', 'Een geselecteerde verbinding ontbreekt; verwijder of herstel die expliciet.'],
  dependency_structure_malformed: ['Saved connection details need repair; nothing has been discarded.', 'Opgeslagen verbindingsdetails vragen herstel; niets is verwijderd.'],
}
export function isStrategyDecisionReview(value, kind) {
  if (!['options', 'conditions'].includes(kind) || !object(value) || !['not_provided', 'needs_input', 'needs_review'].includes(value.status)
    || !Array.isArray(value.items) || value.items.length > 50 || new Set(value.items.map(row => row?.id)).size !== value.items.length) return false
  const options = kind === 'options'
  if (options && !(value.selected_option_id === '' || identity(value.selected_option_id))) return false
  if (options && value.selected_option_id !== '' && !value.items.some(row => row?.id === value.selected_option_id)) return false
  if (!value.items.every(row => object(row) && identity(row.id) && typeof row.title === 'string' && ['needs_input', 'needs_review'].includes(row.status)
    && Array.isArray(row.issues) && row.issues.every(issue => typeof issue === 'string' && Object.hasOwn(STRATEGY_ISSUES, issue))
    && object(row.field_errors) && Object.entries(row.field_errors).every(([key, error]) => [...(options ? OPTION_FIELDS : CONDITION_FIELDS), 'evidence_links', 'intended_decision', 'reported_state'].includes(key) && typeof error === 'string')
    && EVIDENCE_STATUSES.includes(row.evidence_status) && isEvidenceRecords(row.linked_evidence, 20)
    && (row.evidence_status === 'unlinked' ? !row.linked_evidence.length : row.evidence_status === 'unavailable' || row.linked_evidence.length > 0)
    && (options ? typeof row.selected === 'boolean' && row.selected === (row.id === value.selected_option_id)
      : CONDITION_STATES.includes(row.reported_state) && INTENDED_DECISIONS.includes(row.intended_decision) && typeof row.review_due === 'boolean'))) return false
  return value.status === (!value.items.length ? 'not_provided' : value.items.some(row => row.status === 'needs_input') ? 'needs_input' : 'needs_review')
}
