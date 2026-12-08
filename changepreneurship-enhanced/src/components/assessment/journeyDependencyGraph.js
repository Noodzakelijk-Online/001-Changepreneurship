/**
 * Frontend Venture Building Dependency Graph & Question Context Resolver.
 *
 * Bridges Onboarding, Phases 1-7, Venture Builder, and Startup Tools so outputs
 * of earlier steps appear as read-only upstream context, clickable quick-pick
 * options, opt-in starting drafts, and live consistency checks.
 */

export const PHASE3_LOGICAL_SECTION_ORDER = Object.freeze([
  'problem-classification',
  'customer-research',
  'stakeholder-mapping',
  'competitive-analysis',
  'market-validation',
  'research-insights',
])

const PHASE_ID_BY_NUMBER = Object.freeze({
  1: 'self_discovery',
  2: 'idea_discovery',
  3: 'market_research',
  4: 'business_pillars',
  5: 'product_concept_testing',
  6: 'business_development',
  7: 'business_prototype_testing',
})

const REGULATED_SECTORS = new Set([
  'health_wellness_care',
  'finance_insurance_accounting_fintech',
  'legal_compliance_governance',
  'biotech_life_sciences',
  'energy_cleantech_utilities',
])

const ONBOARDING_EVIDENCE_TO_PHASE1 = Object.freeze({
  none: 'no',
  personalExperience: 'no_but_know_them',
  customerConversations: 'yes_briefly',
  validated: 'yes_multiple',
})

const ONBOARDING_RUNWAY_TO_MONTHS = Object.freeze({
  none: 0,
  underThreeMonths: 2,
  threeToSixMonths: 4,
  sixPlusMonths: 9,
})

const ONBOARDING_TIME_TO_HOURS = Object.freeze({
  none: 2,
  underFiveHours: 4,
  fiveToFifteenHours: 10,
  fifteenPlusHours: 20,
})

export const PHASE1_DOWNSTREAM_MAP = Object.freeze({
  idea_description: [
    { code: 'P2', en: 'Problem Discovery', nl: 'Probleemverkenning' },
    { code: 'P5', en: 'Concept Presentation', nl: 'Concepttest' },
    { code: 'P6', en: 'Venture Summary', nl: 'Venture-samenvatting' },
    { code: 'VB', en: 'Problem Space', nl: 'Probleemruimte' },
  ],
  target_user_description: [
    { code: 'P2', en: 'Target Customer', nl: 'Doelklant' },
    { code: 'P3', en: 'Primary Persona', nl: 'Primaire persona' },
    { code: 'P4', en: 'Segments', nl: 'Doelgroepen' },
    { code: 'VB', en: 'Customer System', nl: 'Klantsysteem' },
  ],
  weekly_available_hours: [
    { code: 'P3', en: 'Validation Timeline', nl: 'Validatietempo' },
    { code: 'P4', en: 'Launch Horizon', nl: 'Lanceringstempo' },
    { code: 'P7', en: 'Execution Review', nl: 'Uitvoeringsreview' },
  ],
  financial_runway_months: [
    { code: 'P4', en: 'Funding & Cash Plan', nl: 'Financiering & Kasplan' },
    { code: 'P6', en: 'Runway Plan', nl: 'Runway-plan' },
    { code: 'TOOLS', en: 'Unit Economics', nl: 'Unit Economics' },
  ],
  has_spoken_to_users: [
    { code: 'P3', en: 'Validation Method', nl: 'Validatieaanpak' },
    { code: 'P5', en: 'Concept Test Design', nl: 'Concepttest' },
  ],
  legal_restrictions: [
    { code: 'P3', en: 'Regulators Map', nl: 'Toezichthouders' },
    { code: 'P6', en: 'Legal & Tax Setup', nl: 'Rechtsvorm & Compliance' },
    { code: 'TOOLS', en: 'KvK & Entity Setup', nl: 'Rechtsvormkeuze' },
  ],
  primary_fear: [
    { code: 'P4', en: 'Risk Register', nl: 'Risicoregister' },
    { code: 'P6', en: 'Mitigation Plan', nl: 'Mitigatieplan' },
  ],
  paying_customers_exist: [
    { code: 'P7', en: 'Traction Baseline', nl: 'Tractie-nulmeting' },
  ],
})

function flattenSections(phaseResponses) {
  if (!phaseResponses || typeof phaseResponses !== 'object') return {}
  const flat = {}
  for (const [key, val] of Object.entries(phaseResponses)) {
    if (val && typeof val === 'object' && !Array.isArray(val) && !('starting_cash_available' in val) && !('customers' in val)) {
      Object.assign(flat, val)
    } else {
      flat[key] = val
    }
  }
  return flat
}

function summarizeValue(val, maxLen = 220) {
  if (val === null || val === undefined) return ''
  if (typeof val === 'string') return val.trim().slice(0, maxLen)
  if (typeof val === 'number' || typeof val === 'boolean') return String(val)
  if (Array.isArray(val)) {
    const parts = val
      .map(entry => {
        if (!entry) return ''
        if (typeof entry === 'string') return entry.trim()
        if (typeof entry === 'object') {
          const title = String(entry.title || entry.risk || entry.label || '').trim()
          const desc = String(entry.description || entry.mitigation || '').trim()
          return [title, desc].filter(Boolean).join(': ')
        }
        return String(entry)
      })
      .filter(Boolean)
      .slice(0, 3)
    return parts.join(' | ').slice(0, maxLen)
  }
  if (typeof val === 'object') {
    const parts = Object.entries(val)
      .filter(([, v]) => v !== null && v !== undefined && String(v).trim() !== '')
      .slice(0, 4)
      .map(([k, v]) => `${k.replace(/[_-]/g, ' ')}: ${typeof v === 'object' ? JSON.stringify(v) : v}`)
    return parts.join(' · ').slice(0, maxLen)
  }
  return ''
}

function toNum(val) {
  if (val === null || val === undefined || val === '' || typeof val === 'boolean') return null
  const num = Number(val)
  return Number.isFinite(num) ? num : null
}

/**
 * Derive initial empty-field defaults for Phase 1 from Onboarding intake.
 * Never overwrites existing non-empty answers.
 */
export function mapOnboardingToPhase1Prefill(journeyContext, explicitAnswers = null) {
  const answers = explicitAnswers
    || journeyContext?.stages?.onboarding?.answers
    || {}
  if (!answers || typeof answers !== 'object') return { values: {}, sources: {} }

  const values = {}
  const sources = {}
  const assign = (targetField, val, sourceLabel = 'Onboarding') => {
    if (val === undefined || val === null || val === '') return
    values[targetField] = val
    sources[targetField] = sourceLabel
  }

  if (typeof answers.q_problem === 'string' && answers.q_problem.trim()) {
    assign('idea_description', answers.q_problem.trim())
  }
  if (typeof answers.q_who === 'string' && answers.q_who.trim()) {
    assign('target_user_description', answers.q_who.trim())
  }
  if (typeof answers.q_fear === 'string' && answers.q_fear.trim()) {
    assign('primary_fear', answers.q_fear.trim())
  }
  if (answers.q_evidence && ONBOARDING_EVIDENCE_TO_PHASE1[answers.q_evidence]) {
    assign('has_spoken_to_users', ONBOARDING_EVIDENCE_TO_PHASE1[answers.q_evidence])
  }
  if (answers.q_runway && ONBOARDING_RUNWAY_TO_MONTHS[answers.q_runway] !== undefined) {
    assign('financial_runway_months', ONBOARDING_RUNWAY_TO_MONTHS[answers.q_runway])
  }
  if (answers.q_time && ONBOARDING_TIME_TO_HOURS[answers.q_time] !== undefined) {
    assign('weekly_available_hours', ONBOARDING_TIME_TO_HOURS[answers.q_time])
  }

  return { values, sources }
}

/**
 * Resolve rich Question X -> Question Y metadata for the active question in AssessmentShell.
 */
export function resolveQuestionDependencies({
  phaseNumber,
  questionId,
  currentPhaseResponses = {},
  allAssessmentData = {},
  journeyContext = null,
  locale = 'en',
}) {
  const nl = locale === 'nl'
  const phaseId = PHASE_ID_BY_NUMBER[phaseNumber]
  const backendPhase = journeyContext?.phase_links?.[phaseId]?.questions?.[questionId] || {}
  const stages = journeyContext?.stages || {}

  const onb = stages.onboarding?.answers || {}
  const p1 = stages.phase_1 || {}
  const p1In = p1.inputs || {}
  const p2 = stages.phase_2 || {}
  const p3 = stages.phase_3 || {}
  const p4 = stages.phase_4 || {}
  const p5 = stages.phase_5 || {}
  const p6 = stages.phase_6 || {}

  const flatCurrent = flattenSections(currentPhaseResponses)
  const liveP2 = { ...(p2.responses || {}), ...flattenSections(allAssessmentData.idea_discovery?.responses) }
  const liveP3 = { ...(p3.responses || {}), ...flattenSections(allAssessmentData.market_research?.responses) }
  const liveP4 = { ...(p4.responses || {}), ...flattenSections(allAssessmentData.business_pillars?.responses) }
  const liveP5 = { ...(p5.responses || {}), ...flattenSections(allAssessmentData.product_concept_testing?.responses) }
  const liveP6 = { ...(p6.responses || {}), ...flattenSections(allAssessmentData.business_development?.responses) }
  const liveP7 = flattenSections(allAssessmentData.business_prototype_testing?.responses)

  if (phaseNumber === 2) Object.assign(liveP2, flatCurrent)
  if (phaseNumber === 3) Object.assign(liveP3, flatCurrent)
  if (phaseNumber === 4) Object.assign(liveP4, flatCurrent)
  if (phaseNumber === 5) Object.assign(liveP5, flatCurrent)
  if (phaseNumber === 6) Object.assign(liveP6, flatCurrent)
  if (phaseNumber === 7) Object.assign(liveP7, flatCurrent)

  const upstreamMap = new Map()
  const addUpstream = (phaseCode, sourceId, labelEn, labelNl, rawValue) => {
    const text = summarizeValue(rawValue)
    if (!text) return
    const key = `${phaseCode}:${sourceId}`
    if (!upstreamMap.has(key)) {
      upstreamMap.set(key, {
        id: key,
        phaseCode,
        sourceId,
        label: nl ? labelNl : labelEn,
        value: text,
      })
    }
  }

  for (const item of backendPhase.upstream || []) {
    if (item?.value) {
      const code = String(item.phase || '').replace('Phase ', 'P').replace('Onboarding', 'Onboarding')
      addUpstream(code, item.source_id || item.label, item.label, item.label, item.value)
    }
  }

  // Enrich live in-memory links across & within phases
  const problemSource = liveP2['problem-experiences'] || p2.problem_statement || p1In.idea_description || onb.q_problem
  const targetSource = liveP4['segment-priority'] || liveP3['primary-persona'] || p3.target_segment || liveP2['target-customer'] || p2.target_user_hypothesis || p1In.target_user_description || onb.q_who
  const valPropSource = liveP4['unique-selling-proposition'] || p4.pillars?.value_proposition || liveP2['value-proposition'] || p2.value_proposition || p1In.value_proposition
  const sector = liveP2.sector_family || p2.sector_family
  const isRegulated = onb.q_regulatory === 'yes' || REGULATED_SECTORS.has(sector) || p1.has_non_compete || p1.employer_ip_risk || p1.immigration_restriction

  if (phaseNumber === 2) {
    if (questionId === 'problem-experiences') addUpstream('Onboarding / P1', 'idea', 'Initial problem/idea', 'Eerder omschreven probleem/idee', p1In.idea_description || onb.q_problem)
    if (questionId === 'value-proposition') {
      addUpstream('P1', 'value_proposition', 'Phase 1 outcome draft', 'Fase 1 waardebelofte', p1In.value_proposition)
      addUpstream('P2', 'current-skills', 'Top capabilities', 'Sterkste vaardigheden', liveP2['current-skills'])
    }
    if (questionId === 'target-customer') addUpstream('Onboarding / P1', 'target', 'Initial target user', 'Eerdere doelgroep', p1In.target_user_description || onb.q_who)
    if (questionId === 'opportunity-criteria') {
      addUpstream('P2', 'problem-experiences', 'Your problem framing', 'Probleemschets', liveP2['problem-experiences'])
      addUpstream('P2', 'value-proposition', 'Your promise', 'Waardebelofte', liveP2['value-proposition'])
      addUpstream('P2', 'target-customer', 'Target customer', 'Doelklant', liveP2['target-customer'])
    }
  } else if (phaseNumber === 3) {
    if (questionId === 'problem-type' || questionId === 'problem-urgency') {
      addUpstream('P2', 'problem-experiences', 'Problem experience', 'Ervaren probleem', problemSource)
    }
    if (questionId === 'primary-persona') {
      addUpstream('P2', 'target-customer', 'Target customer hypothesis', 'Doelklant-hypothese', targetSource)
    }
    if (questionId === 'stakeholder-ecosystem') {
      addUpstream('P2', 'sector_family', 'Selected sector', 'Gekozen sector', sector)
      addUpstream('Onboarding', 'q_regulatory', 'Regulatory indicator', 'Regelgevingssignaal', onb.q_regulatory)
    }
    if (questionId === 'competitive-advantage' || questionId === 'market-positioning') {
      addUpstream('P3', 'competitor-identification', 'Identified competitors', 'Vastgelegde concurrenten', liveP3['competitor-identification'])
      addUpstream('P2', 'value-proposition', 'Core value proposition', 'Kernwaarde', valPropSource)
    }
    if (questionId === 'validation-methods') {
      addUpstream('P3', 'customer-validation', 'Selected validation track', 'Gekozen validatievorm', liveP3['customer-validation'])
      addUpstream('P1', 'falsification_criteria', 'Falsification threshold', 'Falsificatiecriterium', p1In.falsification_criteria)
    }
    if (questionId === 'success-metrics') {
      addUpstream('P1', 'falsification_criteria', 'What would prove this wrong', 'Wanneer klopt het niet', p1In.falsification_criteria)
    }
  } else if (phaseNumber === 4) {
    if (questionId === 'target-segments') {
      addUpstream('P3', 'primary-persona', 'Primary persona', 'Primaire persona', liveP3['primary-persona'])
      addUpstream('P2', 'target-customer', 'Target customer', 'Doelklant', liveP2['target-customer'])
    }
    if (questionId === 'segment-priority') {
      addUpstream('P4', 'target-segments', 'Defined customer segments', 'Opgevoerde segmenten', liveP4['target-segments'])
      addUpstream('P3', 'problem-urgency', 'Problem urgency (1-10)', 'Urgentie van probleem', liveP3['problem-urgency'])
    }
    if (questionId === 'value-proposition-canvas' || questionId === 'unique-selling-proposition') {
      addUpstream('P2', 'value-proposition', 'Value proposition', 'Waardebelofte', valPropSource)
      addUpstream('P3', 'competitive-advantage', 'Competitive advantage', 'Concurrentievoordeel', liveP3['competitive-advantage'])
    }
    if (questionId === 'financial-projections') {
      addUpstream('P4', 'venture-financial-model', 'Structured financial model', 'Numeriek financieel model', liveP4['venture-financial-model'])
      addUpstream('P1', 'financial_runway_months', 'Personal runway buffer', 'Persoonlijke runway', p1.runway_months != null ? `${p1.runway_months}m` : '')
    }
    if (questionId === 'venture-financial-model') {
      addUpstream('P1', 'liquid_savings', 'Phase 1 savings / exp. budget', 'Fase 1 buffer / experimentbudget', p1.liquid_savings ?? p1.venture_experiment_budget)
    }
    if (questionId === 'risk-register') {
      addUpstream('P1', 'primary_fear', 'Primary founder risk', 'Grootste oprichterszorg', p1In.primary_fear || onb.q_fear)
    }
  } else if (phaseNumber === 5) {
    if (questionId === 'pct-s1-1') addUpstream('P2', 'problem-experiences', 'Clarified problem', 'Verhelderd probleem', problemSource)
    if (questionId === 'pct-s1-2') addUpstream('P4', 'segment-priority', 'Priority customer segment', 'Prioriteitssegment', liveP4['segment-priority'] || targetSource)
    if (questionId === 'pct-s1-3') addUpstream('P4', 'unique-selling-proposition', 'Unique selling proposition', 'Onderscheidende belofte', valPropSource)
    if (questionId === 'pct-s1-4') addUpstream('P3', 'success-metrics', 'Target success metrics', 'Succescriteria uit marktonderzoek', liveP3['success-metrics'] || p1In.falsification_criteria)
    if (questionId === 'pct-s2-1') addUpstream('P3', 'validation-methods', 'Planned validation method', 'Geplande validatieaanpak', liveP3['validation-methods'] || liveP3['customer-validation'])
    if (questionId === 'pct-s2-4') addUpstream('P5', 'pct-s1-1', 'Concept summary', 'Conceptsamenvatting', liveP5['pct-s1-1'])
  } else if (phaseNumber === 6) {
    if (questionId === 'bd-s1-1') addUpstream('P5', 'pct-s4-4', 'Post-test refinements', 'Aanpassingen na concepttest', liveP5['pct-s4-4'] || liveP5['pct-s1-1'] || problemSource)
    if (questionId === 'bd-s1-2') {
      addUpstream('P4', 'unique-selling-proposition', 'Value proposition', 'Waardebelofte', valPropSource)
      addUpstream('P5', 'pct-s4-1', 'What resonated in tests', 'Wat aansprak in tests', liveP5['pct-s4-1'])
    }
    if (questionId === 'bd-s1-3') addUpstream('P5', 'pct-s1-2', 'Validated segment', 'Geteste doelgroep', liveP5['pct-s1-2'] || targetSource)
    if (questionId === 'bd-s1-4') addUpstream('P3', 'competitive-advantage', 'Competitive moat', 'Concurrentievoordeel', liveP3['competitive-advantage'] || liveP3['market-positioning'])
    if (questionId === 'bd-s2-1') addUpstream('P4', 'revenue-model', 'Revenue model', 'Verdienmodel', liveP4['revenue-model'] || p4.pillars?.revenue_model)
    if (questionId === 'bd-s2-2') addUpstream('P3', 'estimated_price_range', 'Price range / WTP', 'Prijsindicatie & WTP', p3.estimated_price_range)
    if (questionId === 'bd-s2-3') addUpstream('P4', 'financial-projections', 'Financial projections', 'Financiele projecties', liveP4['financial-projections'] || liveP4['venture-financial-model'])
    if (questionId === 'bd-s2-4') addUpstream('P4', 'funding-strategy', 'Funding strategy & runway', 'Financieringsplan & runway', liveP4['funding-strategy'])
    if (questionId === 'bd-s3-1') addUpstream('P4', 'customer-acquisition', 'Acquisition strategy', 'Klantwervingsplan', liveP4['customer-acquisition'])
    if (questionId === 'bd-s3-2') addUpstream('P4', 'marketing-channels', 'Primary channel', 'Primair marketingkanaal', liveP4['marketing-channels'])
    if (questionId === 'bd-s3-4') addUpstream('P4', 'key-partnerships', 'Key partnerships', 'Kernpartnerschappen', liveP4['key-partnerships'])
    if (questionId === 'bd-s5-1') addUpstream('P4', 'risk-register', 'Phase 4 risk register', 'Risicoregister Fase 4', liveP4['risk-register'] || p4.blueprint?.risk_register || p1In.primary_fear)
    if (questionId === 'bd-s5-2') addUpstream('P6', 'bd-s5-1', 'Top identified risks', 'Genoemde risico\'s', liveP6['bd-s5-1'] || liveP4['risk-register'])
  } else if (phaseNumber === 7) {
    if (questionId === 'pt-s4-1') addUpstream('P4 / P6', 'financial-projections', 'Planned revenue & model', 'Geplande omzet & verdienmodel', liveP6['bd-s2-1'] || liveP4['financial-projections'])
    if (questionId === 'pt-s4-2') addUpstream('P4 / P6', 'cost-structure', 'Planned cost baseline', 'Geplande kostenbasis', liveP6['bd-s2-3'] || liveP4['financial-projections'])
    if (questionId === 'pt-s6-1') addUpstream('P6', 'bd-s5-3', 'Planned 30-day sprint', 'Geplande 30-dagenactie', liveP6['bd-s5-3'])
  }

  // Quick-pick options for Phase 4 segment-priority from target-segments
  const quickPickOptions = []
  if (phaseNumber === 4 && questionId === 'segment-priority' && Array.isArray(liveP4['target-segments'])) {
    liveP4['target-segments'].forEach((seg, idx) => {
      const title = String(seg?.title || '').trim()
      if (!title) return
      const desc = String(seg?.description || '').trim()
      quickPickOptions.push({
        id: `seg-${idx}`,
        label: title,
        value: desc
          ? (nl ? `Eerste focus: ${title} — ${desc}` : `Primary focus: ${title} — ${desc}`)
          : (nl ? `Eerste focus: ${title}` : `Primary focus: ${title}`),
      })
    })
  }

  // Opt-in starting draft (explicit user action only)
  let suggestedDraft = backendPhase.suggested_prefill ?? null
  if (suggestedDraft === null || suggestedDraft === '') {
    if (phaseNumber === 2 && questionId === 'problem-experiences') suggestedDraft = p1In.idea_description || onb.q_problem || null
    else if (phaseNumber === 2 && questionId === 'target-customer') suggestedDraft = p1In.target_user_description || onb.q_who || null
    else if (phaseNumber === 2 && questionId === 'value-proposition') suggestedDraft = p1In.value_proposition || null
    else if (phaseNumber === 3 && questionId === 'primary-persona') suggestedDraft = liveP2['target-customer'] || p2.target_user_hypothesis || null
    else if (phaseNumber === 3 && questionId === 'competitive-advantage') suggestedDraft = liveP2['value-proposition'] || p2.value_proposition || null
    else if (phaseNumber === 3 && questionId === 'validation-methods') suggestedDraft = p1In.falsification_criteria || null
    else if (phaseNumber === 4 && questionId === 'value-proposition-canvas') suggestedDraft = valPropSource || null
    else if (phaseNumber === 4 && questionId === 'unique-selling-proposition') suggestedDraft = liveP3['competitive-advantage'] || valPropSource || null
    else if (phaseNumber === 5 && questionId === 'pct-s1-1') suggestedDraft = problemSource || null
    else if (phaseNumber === 5 && questionId === 'pct-s1-2') suggestedDraft = targetSource || null
    else if (phaseNumber === 5 && questionId === 'pct-s1-3') suggestedDraft = valPropSource || null
    else if (phaseNumber === 5 && questionId === 'pct-s1-4') suggestedDraft = liveP3['success-metrics'] || p1In.falsification_criteria || null
    else if (phaseNumber === 6 && questionId === 'bd-s1-1') suggestedDraft = liveP5['pct-s1-1'] || problemSource || null
    else if (phaseNumber === 6 && questionId === 'bd-s1-2') suggestedDraft = valPropSource || null
    else if (phaseNumber === 6 && questionId === 'bd-s1-3') suggestedDraft = targetSource || null
    else if (phaseNumber === 6 && questionId === 'bd-s2-1') suggestedDraft = liveP4['revenue-model'] || p4.pillars?.revenue_model || null
    else if (phaseNumber === 6 && questionId === 'bd-s3-1') suggestedDraft = liveP4['customer-acquisition'] || null
    else if (phaseNumber === 6 && questionId === 'bd-s3-2') suggestedDraft = liveP4['marketing-channels'] || null
    else if (phaseNumber === 6 && questionId === 'bd-s3-4') suggestedDraft = liveP4['key-partnerships'] || null
  }

  // Live consistency warnings & metrics
  const consistencyWarnings = [...(backendPhase.consistency_checks || [])]
  let liveConversionMetric = null

  if (phaseNumber === 4 && questionId === 'funding-strategy') {
    const selectedFunding = liveP4['funding-strategy']
    const rMonths = toNum(p1.runway_months)
    if (selectedFunding === 'bootstrap' && rMonths !== null && rMonths < 3 && !p1.income_stable) {
      consistencyWarnings.push(
        nl
          ? `Let op: Fase 1 toont ${rMonths} maanden runway zonder vast neveninkomen. Volledig zelf financieren (bootstrappen) vraagt extra liquiditeitsbescherming.`
          : `Heads up: Phase 1 recorded ${rMonths}m runway without stable outside income — pure bootstrapping carries high cash-crunch risk.`
      )
    }
  }

  if (phaseNumber === 4 && questionId === 'financial-projections') {
    const fm = liveP4['venture-financial-model']
    if (fm && typeof fm === 'object' && Object.values(fm).some(v => v !== '' && v != null)) {
      const cash = toNum(fm.starting_cash_available)
      const y1Rev = toNum(fm.year_1_revenue)
      const y1Cost = toNum(fm.year_1_costs)
      if (cash !== null || y1Rev !== null || y1Cost !== null) {
        consistencyWarnings.push(
          nl
            ? `Gestructureerd model ingevuld: startkas €${cash ?? 0}, jaar-1 omzet €${y1Rev ?? 0}, kosten €${y1Cost ?? 0}. Je kunt dat model direct als samenvatting gebruiken.`
            : `Structured model detected: starting cash €${cash ?? 0}, Year 1 revenue €${y1Rev ?? 0}, costs €${y1Cost ?? 0}.`
        )
      }
    }
  }

  if (phaseNumber === 5) {
    const contacted = toNum(liveP5['pct-s2-2'])
    const conversions = toNum(liveP5['pct-s3-5'])
    if ((questionId === 'pct-s3-5' || questionId === 'pct-s4-3') && contacted && contacted > 0 && conversions !== null) {
      const rate = Math.round((conversions / contacted) * 100)
      liveConversionMetric = nl
        ? `Live conversie: ${conversions} / ${contacted} (${rate}%)`
        : `Live conversion rate: ${conversions} / ${contacted} (${rate}%)`
      if (conversions > contacted) {
        consistencyWarnings.push(
          nl
            ? `Aantal concrete toezeggingen (${conversions}) is hoger dan het aantal geteste personen (${contacted}). Controleer beide aantallen.`
            : `Concrete actions (${conversions}) exceed people contacted (${contacted}) — verify both counts.`
        )
      }
    }
    if (questionId === 'pct-s4-3' && liveP5['pct-s4-3'] === 'STRONG' && conversions === 0) {
      consistencyWarnings.push(
        nl
          ? 'Je kiest "Sterk bewijs", maar noteerde 0 concrete acties bij vraag 3.5. Voeg concrete betaalde/pilot-signalen toe of temper de bewijssterkte.'
          : 'You selected STRONG evidence while reporting 0 concrete conversions above — align or note the supporting behavioral signal.'
      )
    }
  }

  if (phaseNumber === 6 && questionId === 'bd-s4-1' && isRegulated && !consistencyWarnings.length) {
    consistencyWarnings.push(
      nl
        ? 'Eerdere stappen signaleerden juridische/sectorale eisen (non-compete, werkgever-IP of gereguleerde sector). Neem dit mee in je rechtsvormkeuze.'
        : 'Upstream steps flagged legal/IP or regulated-sector requirements — reflect those directly in your entity & compliance choice.'
    )
  }

  if (phaseNumber === 7) {
    const outreach = toNum(liveP7['pt-s2-1'])
    const conv = toNum(liveP7['pt-s2-2'])
    if (questionId === 'pt-s2-2' && outreach && outreach > 0 && conv !== null) {
      const rate = Math.round((conv / outreach) * 100)
      liveConversionMetric = nl
        ? `Live conversie: ${conv} / ${outreach} (${rate}%)`
        : `Live conversion rate: ${conv} / ${outreach} (${rate}%)`
      if (conv > outreach) {
        consistencyWarnings.push(
          nl
            ? `Aantal conversies (${conv}) is groter dan het aantal benaderingen (${outreach}). Controleer beide cijfers.`
            : `Conversions (${conv}) exceed outreach count (${outreach}) — check both figures.`
        )
      }
    }
    if (questionId === 'pt-s4-1' && liveP7['pt-s1-1'] === 'none' && liveP7['pt-s4-1'] === 'above_plan') {
      consistencyWarnings.push(
        nl
          ? 'Bij tractie staat "Nog geen", maar omzet staat op "Boven plan". Controleer of dit overeenkomt.'
          : 'Traction was recorded as "none" while actual revenue is marked "above plan" — double-check consistency.'
      )
    }
  }

  const downstreamItems = (backendPhase.downstream || []).map(code => {
    const [prefix, targetId] = String(code).split(':')
    return { code: prefix, targetId: targetId || code }
  })

  // CKPG v3.0 enrichment from backend knowledge_graph payload (pure, safe fallback when absent)
  const canonicalNodeId = `P${phaseNumber}:${questionId}`
  const kg = journeyContext?.knowledge_graph || {}
  const kgNode = kg?.node_index?.[canonicalNodeId] || null
  const staleInfo = kgNode?.stale_info?.is_stale ? kgNode.stale_info : null
  const computedFormulas = Array.isArray(kgNode?.computed_formulas)
    ? kgNode.computed_formulas
    : []
  const matchedChapters = Array.isArray(kgNode?.matched_chapters)
    ? kgNode.matched_chapters
    : []
  const matchedFailureRules = Array.isArray(kgNode?.matched_failure_rules)
    ? kgNode.matched_failure_rules
    : []

  const transitiveDownstream = []
  const seenTransitive = new Set()
  for (const item of downstreamItems) {
    const key = `${item.code}:${item.targetId}`
    if (!seenTransitive.has(key)) {
      seenTransitive.add(key)
      transitiveDownstream.push({ ...item, hop: 1 })
    }
  }
  for (const r of kgNode?.downstream_ripple || []) {
    const [rawPrefix, rawTarget] = String(r.node_id || '').split(':')
    const code = r.phase_code || rawPrefix
    const targetId = rawTarget || r.node_id
    const key = `${code}:${targetId}`
    if (!seenTransitive.has(key)) {
      seenTransitive.add(key)
      transitiveDownstream.push({
        code,
        targetId,
        nodeId: r.node_id,
        hop: r.hop || 1,
        factTitle: nl ? r.fact_title_nl : r.fact_title_en,
      })
    }
  }

  return {
    canonicalNodeId,
    upstreamItems: Array.from(upstreamMap.values()),
    downstreamItems,
    transitiveDownstream: transitiveDownstream.slice(0, 10),
    computedFormulas,
    matchedChapters,
    matchedFailureRules,
    staleInfo,
    suggestedDraft,
    quickPickOptions,
    consistencyWarnings: Array.from(new Set(consistencyWarnings)),
    liveConversionMetric,
  }
}

export function resolveActiveStaleInfo(dependencyMeta, acknowledgedStaleNodes = {}) {
  const staleInfo = dependencyMeta?.staleInfo
  if (!(staleInfo?.is_stale ?? staleInfo?.isStale)) return null
  const nodeId = dependencyMeta?.canonicalNodeId
  if (nodeId && acknowledgedStaleNodes?.[nodeId]) return null
  return staleInfo
}
