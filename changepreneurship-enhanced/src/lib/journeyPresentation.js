import { isPhaseAccessible } from './phaseAccess.js'
import { displayText } from './experienceNavigation.js'
import { getPhaseMeta } from './assessmentPhases.js'

export const journeyStages = [
  { id: 'self_discovery', nl: 'Jouw vertrekpunt', en: 'Your starting point', outcomeNl: 'Je ervaring, ambities en beschikbare ruimte.', outcomeEn: 'Your experience, ambitions and room to begin.' },
  { id: 'idea_discovery', nl: 'Je idee', en: 'Your idea', outcomeNl: 'Een probleem en een richting die bij je passen.', outcomeEn: 'A problem and a direction that fit you.' },
  { id: 'market_research', nl: 'Je markt', en: 'Your market', outcomeNl: 'Inzicht in de mensen voor wie je waarde maakt.', outcomeEn: 'Understand the people you want to create value for.' },
  { id: 'business_pillars', nl: 'Je onderneming', en: 'Your business', outcomeNl: 'Verbind je klant, aanbod en verdienmodel.', outcomeEn: 'Connect your customer, offer and business model.' },
  { id: 'product_concept_testing', nl: 'Je concept', en: 'Your concept', outcomeNl: 'Onderzoek of je oplossing echt iets oplost.', outcomeEn: 'Test whether your solution solves a real problem.' },
  { id: 'business_development', nl: 'Je groei', en: 'Your growth', outcomeNl: 'Kies onderbouwd wat je verder wilt ontwikkelen.', outcomeEn: 'Use evidence to choose what to develop next.' },
  { id: 'business_prototype_testing', nl: 'Je praktijkproef', en: 'Your real-world test', outcomeNl: 'Leer in de praktijk en bepaal je volgende hoofdstuk.', outcomeEn: 'Learn in practice and decide on your next chapter.' },
]

export function presentJourneyStage(stage, gates, locale = 'en') {
  const loaded = Object.keys(gates || {}).length > 0
  const gate = gates?.[stage.id]
  const accessible = isPhaseAccessible(gates || {}, stage.id, loaded)
  const state = !accessible ? 'locked' : gate?.status === 'VALIDATED_COMPLETE' ? 'validated'
    : gate?.status === 'STALE' ? 'stale' : gate?.status === 'DRAFT_COMPLETE' ? 'draft' : gate?.status === 'IN_PROGRESS' ? 'active' : 'not_started'
  const labels = {
    locked: ['Nog vergrendeld', 'Not unlocked yet'], validated: ['Onderbouwd afgerond', 'Validated complete'],
    draft: ['Concept klaar · bewijs nodig', 'Draft ready · evidence needed'], active: ['In uitvoering', 'In progress'],
    stale: ['Opnieuw beoordelen', 'Needs review'],
    not_started: ['Nog te verkennen', 'Not explored yet'],
  }
  const phase = getPhaseMeta(stage.id)
  return { ...stage, title: displayText(locale, phase?.titleNl || stage.nl, phase?.title || stage.en), outcome: displayText(locale, stage.outcomeNl, stage.outcomeEn),
    accessible, state, statusLabel: displayText(locale, ...labels[state]), reason: gate?.lock_reason || '' }
}

export function nextJourneyStage(gates, locale = 'en') {
  // Display priority only. This never grants access or overrides the server next action.
  const stages = journeyStages.map(stage => presentJourneyStage(stage, gates, locale))
  return stages.find(stage => stage.accessible && stage.state === 'stale')
    || stages.find(stage => stage.accessible && stage.state === 'draft')
    || stages.find(stage => stage.accessible && stage.state === 'active')
    || stages.find(stage => stage.accessible && stage.state === 'not_started') || null
}

export function validatedJourneyCount(gates) {
  return journeyStages.filter(stage => gates?.[stage.id]?.status === 'VALIDATED_COMPLETE').length
}
