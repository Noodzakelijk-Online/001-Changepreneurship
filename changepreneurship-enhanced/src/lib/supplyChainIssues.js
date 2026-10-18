import { SUPPLY_CHAIN_SCOPES } from './supplyChainDraft.js'

const text = {
  en: {
    record_type_unknown: 'Choose whether this describes a sourcing arrangement, partner relationship or delivery case.',
    procurement_context_missing: 'Name the accountable party, counterparty, work, intended output and recipient.',
    outsourcing_context_missing: 'Describe the outsourced work, retained responsibility, responsibility split and provider.',
    dependency_context_missing: 'Describe the dependency, fallback and accountable owner.',
    dependencies_unlinked: 'Connect this dependency to the relevant venture component for review.',
    concentration_context_missing: 'Describe the scope, measure, denominator and limits; no concentration score is calculated.',
    inventory_context_missing: 'Describe inventory scope and who is accountable; no stock is updated.',
    logistics_context_missing: 'Describe logistics scope, delivery owner and hand-off condition.',
    acceptance_delivery_review: 'Reported acceptance needs a dated delivery first and an acceptance date no earlier than delivery.',
    recovery_disruption_review: 'Reported recovery needs a dated actual disruption first; a rehearsal is not an actual recovery.',
    onboarding_terms_review: 'Review the reported onboarding against the separately recorded agreement.',
    review_before_event: 'The review date precedes a reported event; check the chronology.',
    end_before_start: 'The declared period ends before it starts.',
    contract_expired: 'The declared terms date has been reached; no legal validity or termination is inferred.',
    period_ended: 'The declared period has ended; no relationship is terminated automatically.',
    review_due: 'Human review is due; no automatic monitoring or action has started.',
    review_date_missing: 'Choose a date for the next human review.',
  },
  nl: {
    record_type_unknown: 'Kies of dit een inkoopinrichting, partnerrelatie of leveringsdossier beschrijft.',
    procurement_context_missing: 'Benoem de verantwoordelijke, wederpartij, werkzaamheden, beoogde uitvoer en ontvanger.',
    outsourcing_context_missing: 'Beschrijf het uitbestede werk, behouden verantwoordelijkheid, taakverdeling en aanbieder.',
    dependency_context_missing: 'Beschrijf de afhankelijkheid, terugvaloptie en verantwoordelijke.',
    dependencies_unlinked: 'Koppel deze afhankelijkheid aan het relevante venture-onderdeel voor herbeoordeling.',
    concentration_context_missing: 'Beschrijf afbakening, maatstaf, noemer en beperkingen; er wordt geen concentratiescore berekend.',
    inventory_context_missing: 'Beschrijf de voorraad en wie verantwoordelijk is; er wordt geen voorraad bijgewerkt.',
    logistics_context_missing: 'Beschrijf de logistieke afbakening, leveringsverantwoordelijke en overdrachtsvoorwaarde.',
    acceptance_delivery_review: 'Gemelde acceptatie vereist eerst een gedateerde levering en een acceptatiedatum niet vóór die levering.',
    recovery_disruption_review: 'Gemeld herstel vereist eerst een gedateerde daadwerkelijke verstoring; een oefening is geen werkelijk herstel.',
    onboarding_terms_review: 'Beoordeel de gemelde introductie naast de afzonderlijk vastgelegde overeenkomst.',
    review_before_event: 'De herbeoordelingsdatum ligt vóór een gemelde gebeurtenis; controleer de volgorde.',
    end_before_start: 'De opgegeven periode eindigt vóór de start.',
    contract_expired: 'De opgegeven voorwaardendatum is bereikt; juridische geldigheid of beëindiging wordt niet afgeleid.',
    period_ended: 'De opgegeven periode is verstreken; een relatie wordt niet automatisch beëindigd.',
    review_due: 'Menselijke herbeoordeling is nodig; er is geen automatische bewaking of actie gestart.',
    review_date_missing: 'Kies een datum voor de volgende menselijke herbeoordeling.',
  },
}

const areas = {
  selection: ['selectie','selectie'], contract: ['voorwaarden','voorwaarden'], onboarding: ['introductie','introductie'],
  delivery: ['levering','levering'], acceptance: ['acceptatie','acceptatie'], offboarding: ['vertrek','vertrek'],
  disruption: ['verstoring','verstoring'], recovery: ['herstel','herstel'], ethical: ['ethische claim','ethische claim'],
  performance: ['prestatie','prestatie'], risk: ['risico','risico'],
}
const areaLabels = { selection:'selectie', contract:'voorwaarden', onboarding:'introductie', delivery:'levering', acceptance:'acceptatie', offboarding:'vertrek', disruption:'verstoring', recovery:'herstel', ethical:'ethische claim', performance:'prestatie', risk:'risico' }
const stateNl = { rejected:'afgewezen', withdrawn:'ingetrokken', restricted:'beperkt', terminated:'beëindigd', blocked:'geblokkeerd', failed:'mislukt', cancelled:'geannuleerd', disputed:'betwist', observed:'waargenomen', mixed:'gemengd' }
const areaIssues = Object.fromEntries(SUPPLY_CHAIN_SCOPES.flatMap(scope => {
  const [en, nl] = areas[scope]
  return [
    [`supply_chain_${scope}_context_missing`, [`Add the missing context for ${en}.`, `Vul de ontbrekende context voor ${nl} aan.`]],
    [`supply_chain_${scope}_observation_missing`, [`Add the reported ${en} observation and date.`, `Vul de gemelde waarneming voor ${nl} en de datum in.`]],
    [`supply_chain_${scope}_needs_evidence`, [`Review this ${en} report against its own current direct sources.`, `Beoordeel deze melding over ${nl} aan de hand van eigen actuele, directe bronnen.`]],
    [`supply_chain_${scope}_future`, [`The reported ${en} date is in the future.`, `De gemelde datum voor ${nl} ligt in de toekomst.`]],
  ]
}))

export const SUPPLY_CHAIN_ISSUES = Object.fromEntries(Object.keys(text.en).map(key => [`supply_chain_${key}`, [text.en[key], text.nl[key]]]).concat(Object.entries(areaIssues)))
for (const [area, states] of Object.entries({
  selection: ['rejected','withdrawn'], contract: ['restricted','terminated'], onboarding: ['blocked'],
  delivery: ['failed','cancelled'], acceptance: ['rejected','disputed'], offboarding: ['disputed'],
  disruption: ['observed','mixed'], recovery: ['failed','mixed'],
})) for (const state of states) {
  const en = `${area[0].toUpperCase()}${area.slice(1)} is reported as ${state.replaceAll('_',' ')}; review the condition and its evidence.`
  const nl = `De melding over ${areaLabels[area]} is '${stateNl[state] || state.replaceAll('_',' ')}'; herbeoordeel de toestand en onderbouwing.`
  SUPPLY_CHAIN_ISSUES[`supply_chain_${area}_${state}`] = [en, nl]
}
