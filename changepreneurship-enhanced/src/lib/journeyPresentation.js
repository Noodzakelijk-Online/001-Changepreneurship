import { isPhaseAccessible } from './phaseAccess.js'
import { displayText } from './experienceNavigation.js'

export const STEP_ZERO_STAGE = {
  id: 'founder_readiness_check',
  stepNumber: 0,
  slug: 'founder-readiness-check',
  nl: 'Ondernemerscheck',
  en: 'Founder readiness',
  outcomeNl: 'Ontdek eerlijk of ondernemen nu bij jou past en waar je draagkracht zit.',
  outcomeEn: 'Honestly check whether entrepreneurship fits you right now and where to strengthen your base.',
}

export function presentStepZeroStage(step0Data = null, locale = 'en') {
  const completed = Boolean(step0Data?.completed)
  const state = completed ? 'validated' : 'not_started'
  const statusLabel = completed
    ? displayText(locale, `Ingevuld · ${step0Data?.score ?? 0}%`, `Completed · ${step0Data?.score ?? 0}%`)
    : displayText(locale, 'Aanbevolen als eerste', 'Recommended first check')
  return {
    ...STEP_ZERO_STAGE,
    title: displayText(locale, STEP_ZERO_STAGE.nl, STEP_ZERO_STAGE.en),
    outcome: displayText(locale, STEP_ZERO_STAGE.outcomeNl, STEP_ZERO_STAGE.outcomeEn),
    accessible: true,
    state,
    statusLabel,
    reason: '',
  }
}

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
  return { ...stage, title: displayText(locale, stage.nl, stage.en), outcome: displayText(locale, stage.outcomeNl, stage.outcomeEn),
    accessible, state, statusLabel: displayText(locale, ...labels[state]), reason: gate?.lock_reason || '' }
}

export function nextJourneyStage(gates) {
  // Display priority only. This never grants access or overrides the server next action.
  const stages = journeyStages.map(stage => presentJourneyStage(stage, gates))
  return stages.find(stage => stage.accessible && stage.state === 'stale')
    || stages.find(stage => stage.accessible && stage.state === 'draft')
    || stages.find(stage => stage.accessible && stage.state === 'active')
    || stages.find(stage => stage.accessible && stage.state === 'not_started') || null
}

export function validatedJourneyCount(gates) {
  return journeyStages.filter(stage => gates?.[stage.id]?.status === 'VALIDATED_COMPLETE').length
}
