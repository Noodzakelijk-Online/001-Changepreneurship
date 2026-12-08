import { PHASES, phaseIdToAssessmentPath } from '../../lib/assessmentPhases.js'
import { displayText } from '../../lib/experienceNavigation.js'

const PHASE_SHORT_LABELS = Object.freeze({
  self_discovery: { nl: 'Basis', en: 'Self' },
  idea_discovery: { nl: 'Idee', en: 'Idea' },
  market_research: { nl: 'Markt', en: 'Market' },
  business_pillars: { nl: 'Pijlers', en: 'Pillars' },
  product_concept_testing: { nl: 'Concept', en: 'Concept' },
  business_development: { nl: 'Groei', en: 'Growth' },
  business_prototype_testing: { nl: 'Proef', en: 'Prototype' },
})

function formatMonthsValue(value) {
  if (value === null || value === undefined || value === '' || typeof value === 'boolean') return null
  const num = Number(value)
  if (!Number.isFinite(num)) return null
  return Number.isInteger(num) ? String(num) : num.toFixed(1)
}

export function buildDashboardTelemetryTiles({
  progressSummary = null,
  evidenceReview = { total: 0, missing: 0, stale: 0 },
  ventureStateLoaded = false,
  blockers = [],
  runwayData = null,
  enablementHealth = null,
  locale = 'en',
} = {}) {
  const mergedBlockers = []
  const seenKeys = new Set()
  const addBlocker = item => {
    if (!item || typeof item !== 'object') return
    const dedupKey = item.code || item.id || `${item.type || item.severity || ''}:${item.message || item.title || ''}`
    if (seenKeys.has(dedupKey)) return
    seenKeys.add(dedupKey)
    mergedBlockers.push(item)
  }
  if (Array.isArray(blockers)) blockers.forEach(addBlocker)
  if (Array.isArray(enablementHealth?.dynamic_blockers)) enablementHealth.dynamic_blockers.forEach(addBlocker)

  const hardBlockCount = mergedBlockers.filter(
    b => b?.type === 'HARD_BLOCK' || (typeof b?.severity === 'number' && b.severity >= 4),
  ).length
  const hasHardBlock = hardBlockCount > 0
  const safeguardsLoaded = Boolean(ventureStateLoaded || enablementHealth)

  const healthRunway = enablementHealth?.runway || null
  const safeWindow = healthRunway?.safe_experiment_window_months ?? runwayData?.safe_experiment_window_months ?? null
  const effectiveMonths = healthRunway?.effective_months ?? runwayData?.runway_months ?? null
  const displayMonths = formatMonthsValue(safeWindow ?? effectiveMonths)

  let runwayValue = '—'
  let runwaySublabel = displayText(locale, 'Leg cash & lasten vast in administratie', 'Record cash & burn in Financial records')
  let runwayAccent = '#64748b'
  if (displayMonths !== null) {
    const effText = formatMonthsValue(effectiveMonths)
    runwayValue = safeWindow != null
      ? `${displayMonths}m ${displayText(locale, 'veilig', 'safe')}`
      : `${displayMonths}m`
    const provLabel = healthRunway?.provenance_label
      ? healthRunway.provenance_label
      : (runwayData?.stale ? displayText(locale, 'Verouderde opgave', 'Needs snapshot refresh') : displayText(locale, 'Persoonlijke runway', 'Personal buffer'))
    runwaySublabel = safeWindow != null && effText !== null
      ? `${effText}m ${displayText(locale, 'eff.', 'eff.')} · ${provLabel}`
      : provLabel
    const numericCheck = Number(safeWindow ?? effectiveMonths)
    runwayAccent = numericCheck < 1 ? '#f43f5e' : numericCheck < 3 ? '#fb923c' : '#10b981'
  }

  return [
    {
      id: 'validated',
      eyebrow: displayText(locale, 'ONDERBOUWD', 'VALIDATED PROGRESS'),
      value: progressSummary ? `${progressSummary.validated}/${progressSummary.total}` : '—',
      sublabel: progressSummary
        ? `${progressSummary.percent}% · ${progressSummary.draft} ${displayText(locale, 'concept', 'draft')} · ${progressSummary.stale} ${displayText(locale, 'herzien', 'review')}`
        : displayText(locale, 'Voortgang nog niet geladen', 'Progress status unavailable'),
      accentHex: progressSummary?.validated >= 7 ? '#10b981' : progressSummary?.validated >= 1 ? '#38bdf8' : '#818cf8',
      to: '/assessment',
    },
    {
      id: 'runway',
      eyebrow: displayText(locale, 'FINANCIËLE RUIMTE', 'FINANCIAL RUNWAY'),
      value: runwayValue,
      sublabel: runwaySublabel,
      accentHex: runwayAccent,
      to: '/financial-records',
    },
    {
      id: 'evidence',
      eyebrow: displayText(locale, 'BEWIJS & LACUNES', 'EVIDENCE TO REVIEW'),
      value: ventureStateLoaded ? String(evidenceReview?.total ?? 0) : '—',
      sublabel: ventureStateLoaded
        ? `${evidenceReview?.missing ?? 0} ${displayText(locale, 'ontbreekt', 'missing')} · ${evidenceReview?.stale ?? 0} ${displayText(locale, 'verouderd', 'stale')}`
        : displayText(locale, 'Wacht op bewijscontrole', 'Awaiting ledger sync'),
      accentHex: !ventureStateLoaded ? '#64748b' : (evidenceReview?.total ?? 0) === 0 ? '#10b981' : '#f59e0b',
      to: '/evidence-ledger',
    },
    {
      id: 'safeguards',
      eyebrow: displayText(locale, 'WAARBORGEN & POORTEN', 'SAFEGUARDS & GATES'),
      value: safeguardsLoaded ? String(mergedBlockers.length) : '—',
      sublabel: !safeguardsLoaded
        ? displayText(locale, 'Poorten controleren', 'Checking venture gates')
        : mergedBlockers.length === 0
          ? displayText(locale, 'Groen — geen actieve blokkades', 'Clear — no active blocks')
          : hasHardBlock
            ? displayText(locale, `${hardBlockCount} harde blokkade(s) actief`, `${hardBlockCount} Hard Block(s) active`)
            : displayText(locale, `${mergedBlockers.length} aandachtspunt(en) open`, `${mergedBlockers.length} Soft Block / Watch`),
      accentHex: !safeguardsLoaded ? '#64748b' : hasHardBlock ? '#f43f5e' : mergedBlockers.length > 0 ? '#f59e0b' : '#10b981',
      to: '/venture-profile#enablement-pulse',
    },
  ]
}

export function buildPhasePipelineSlots(phaseGates = {}, locale = 'en') {
  const gates = phaseGates && typeof phaseGates === 'object' ? phaseGates : {}
  const gateLoaded = Object.keys(gates).length > 0
  let firstActiveFound = false

  return PHASES.map((phase, index) => {
    const gate = gates[phase.id]
    const labels = PHASE_SHORT_LABELS[phase.id] || { nl: phase.title, en: phase.title }
    const rawStatus = gate?.status
    let status = 'UNKNOWN'

    if (gateLoaded && gate) {
      if (rawStatus === 'VALIDATED_COMPLETE') {
        status = 'VALIDATED'
      } else if (rawStatus === 'DRAFT_COMPLETE') {
        status = 'DRAFT'
      } else if (gate.locked) {
        status = 'LOCKED'
      } else if (!firstActiveFound) {
        status = 'ACTIVE'
        firstActiveFound = true
      } else {
        status = 'OPEN'
      }
    }

    return {
      num: index + 1,
      code: `P${index + 1}`,
      id: phase.id,
      label: displayText(locale, labels.nl, labels.en),
      status,
      statusLabel:
        status === 'VALIDATED' ? displayText(locale, 'Onderbouwd', 'Validated')
          : status === 'DRAFT' ? displayText(locale, 'Concept', 'Draft')
            : status === 'ACTIVE' ? displayText(locale, 'Actief', 'Active')
              : status === 'OPEN' ? displayText(locale, 'Open', 'Open')
                : status === 'LOCKED' ? displayText(locale, 'Vergrendeld', 'Locked')
                  : displayText(locale, 'Onbekend', 'Pending'),
      path: phaseIdToAssessmentPath(phase.id) || '/assessment',
    }
  })
}
