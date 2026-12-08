import { readinessStatusLabel } from '../../lib/readinessStatus.js'

export const STATUS_ACCENT_HEX = Object.freeze({
  'Strong':     '#10b981',
  'Adequate':   '#38bdf8',
  'Watch':      '#f59e0b',
  'Soft Block': '#fb923c',
  'Hard Block': '#f43f5e',
  'Hard Stop':  '#ef4444',
  'Unknown':    '#64748b',
})

const PILLAR_GROUPS = Object.freeze([
  {
    index: 0,
    key: 'economic',
    label: 'Economic & Runway',
    subtitle: 'Buffer, Burn & CapEx',
    dimensions: new Set(['financial_readiness', 'business_model']),
  },
  {
    index: 1,
    key: 'concept',
    label: 'Concept & Market',
    subtitle: 'Clarity, Fit & Proof',
    dimensions: new Set(['idea_clarity', 'market_validity', 'founder_idea_fit', 'founder_market_fit', 'skills_experience']),
  },
  {
    index: 2,
    key: 'human',
    label: 'Human & Governance',
    subtitle: 'Health, Time, Legal, Net',
    dimensions: new Set(['legal_employment', 'health_energy', 'time_capacity', 'personal_stability', 'motivation_quality', 'network_mentorship']),
  },
])

export const MATRIX_THIRTEEN_ORDER = Object.freeze([
  'financial_readiness',
  'idea_clarity',
  'legal_employment',
  'health_energy',
  'time_capacity',
  'personal_stability',
  'motivation_quality',
  'market_validity',
  'business_model',
  'skills_experience',
  'founder_idea_fit',
  'founder_market_fit',
  'network_mentorship',
])

const LIVE_CADENCE_LABELS = Object.freeze({
  financial_readiness: 'T0→Tn Live',
  idea_clarity: 'T0→Tn Live',
  legal_employment: 'Pulse Live',
  health_energy: 'Pulse Live',
  time_capacity: 'Pulse Live',
  personal_stability: 'Pulse Live',
  motivation_quality: 'Phase 1',
  market_validity: 'Phase 3',
  business_model: 'Phase 4',
  skills_experience: 'Phase 1 opt.',
  founder_idea_fit: 'Phase 1 opt.',
  founder_market_fit: 'Phase 1 opt.',
  network_mentorship: 'Phase 1 opt.',
})

export function buildTelemetryHeroMetrics({
  founderMatrix = null,
  enablementHealth = null,
  venture = null,
  deliverables = null,
} = {}) {
  const dimensions = founderMatrix?.dimensions || {}
  const runway = enablementHealth?.runway || {}
  const ideaHealth = enablementHealth?.idea_clarity || {}
  const provenance = enablementHealth?.evidence_provenance || {}
  const blockers = Array.isArray(enablementHealth?.dynamic_blockers)
    ? enablementHealth.dynamic_blockers
    : (founderMatrix?.active_blockers || [])

  const assessedScores = Object.values(dimensions)
    .map(d => d?.score)
    .filter(s => typeof s === 'number' && Number.isFinite(s))
  const readinessAvg = assessedScores.length > 0
    ? Math.round(assessedScores.reduce((sum, n) => sum + n, 0) / assessedScores.length)
    : null

  const overallStatus = enablementHealth?.overall_status_label
    || readinessStatusLabel(founderMatrix?.overall_readiness_level)
    || 'Unknown'
  const route = founderMatrix?.recommended_route || (blockers.some(b => (b.severity ?? 0) >= 4) ? 'STABILIZE' : 'CONTINUE')

  const effMonths = runway.effective_months
  const safeWindow = runway.safe_experiment_window_months
  const runwayStatus = runway.status_label || dimensions.financial_readiness?.status_label || 'Unknown'
  const runwayValue = typeof safeWindow === 'number'
    ? `${safeWindow.toFixed(1)}m`
    : typeof effMonths === 'number'
      ? `${effMonths.toFixed(1)}m`
      : '—'
  const runwaySub = typeof effMonths === 'number'
    ? `${effMonths.toFixed(1)}m eff · ${runway.provenance_label || 'V0'}`
    : 'Verify in Financial Ledger'

  const ideaScore = ideaHealth.score ?? dimensions.idea_clarity?.score
  const ideaStatus = ideaHealth.status_label || dimensions.idea_clarity?.status_label || 'Unknown'
  const ideaProv = ideaHealth.provenance_label || 'Raw thesis (V0)'
  const ideaValue = ideaScore != null ? `${ideaScore} · ${ideaStatus}` : ideaStatus
  const ideaSub = venture?.status ? `${ideaProv} · ${venture.status}` : ideaProv

  const directCount = ideaHealth.direct_evidence_count ?? provenance.counterparty_backed_count ?? 0
  const totalEvidence = provenance.total_count ?? 0
  const provStatus = provenance.status_label || (directCount >= 2 ? 'Strong' : directCount >= 1 ? 'Adequate' : 'Watch')

  const blockerCount = blockers.length
  const blockerStatus = blockerCount === 0
    ? 'Strong'
    : (enablementHealth?.overall_status_label || 'Watch')

  const completedDeliverables = deliverables
    ? Object.values(deliverables).filter(v => v && Object.keys(v).length > 0).length
    : 0

  return [
    {
      id: 'readiness',
      eyebrow: 'READINESS INDEX',
      value: readinessAvg != null ? `${readinessAvg}/100` : overallStatus,
      sublabel: `${route} · ${completedDeliverables}/7 deliverables`,
      statusLabel: overallStatus,
      accentHex: STATUS_ACCENT_HEX[overallStatus] || '#38bdf8',
      to: '#operating-matrix',
    },
    {
      id: 'runway',
      eyebrow: 'SAFE WINDOW',
      value: runwayValue,
      sublabel: runwaySub,
      statusLabel: runwayStatus,
      accentHex: STATUS_ACCENT_HEX[runwayStatus] || '#38bdf8',
      to: '/financial-records',
    },
    {
      id: 'idea',
      eyebrow: 'IDEA CLARITY',
      value: ideaValue,
      sublabel: ideaSub,
      statusLabel: ideaStatus,
      accentHex: STATUS_ACCENT_HEX[ideaStatus] || '#38bdf8',
      to: '/assessment/idea-discovery',
    },
    {
      id: 'evidence',
      eyebrow: 'DIRECT EVIDENCE',
      value: `${directCount} DIRECT`,
      sublabel: `${totalEvidence} total ledger item${totalEvidence === 1 ? '' : 's'}`,
      statusLabel: provStatus,
      accentHex: STATUS_ACCENT_HEX[provStatus] || '#f59e0b',
      to: '/evidence-ledger',
    },
    {
      id: 'safeguards',
      eyebrow: 'ACTIVE SAFEGUARDS',
      value: String(blockerCount),
      sublabel: blockerCount === 0 ? 'All progression gates clear' : 'Review unlock conditions',
      statusLabel: blockerStatus,
      accentHex: STATUS_ACCENT_HEX[blockerStatus] || '#10b981',
      to: '#enablement-pulse',
    },
  ]
}

export function buildReadinessSankeyData(dimensions = {}) {
  const entries = Object.entries(dimensions || {})
  const tiers = [0, 1, 2, 3, 4, 5].map(level => {
    const label = readinessStatusLabel(level)
    return {
      level,
      label,
      accentHex: STATUS_ACCENT_HEX[label] || '#64748b',
      count: 0,
      keys: [],
    }
  })

  const edgesMap = new Map()
  let unassessedCount = 0

  for (const [key, dim] of entries) {
    const lvl = dim?.level
    if (!Number.isInteger(lvl) || lvl < 0 || lvl > 5) {
      unassessedCount += 1
      continue
    }
    const tier = tiers[lvl]
    tier.count += 1
    tier.keys.push(key)

    const pillar = PILLAR_GROUPS.find(p => p.dimensions.has(key)) || PILLAR_GROUPS[1]
    const edgeId = `${pillar.index}:${lvl}`
    const prev = edgesMap.get(edgeId)
    if (prev) {
      prev.count += 1
    } else {
      edgesMap.set(edgeId, {
        pillarIndex: pillar.index,
        level: lvl,
        count: 1,
        accentHex: tier.accentHex,
      })
    }
  }

  return {
    pillars: PILLAR_GROUPS,
    tiers,
    edges: [...edgesMap.values()],
    unassessedCount,
    assessedTotal: entries.length - unassessedCount,
  }
}

export function buildThirteenDimensionStrip(dimensions = {}, dimensionInfo = {}) {
  return MATRIX_THIRTEEN_ORDER.map(key => {
    const dim = dimensions?.[key] || null
    const info = dimensionInfo?.[key] || {}
    const level = Number.isInteger(dim?.level) ? dim.level : null
    const statusLabel = level !== null ? (dim?.status_label || readinessStatusLabel(level)) : 'Unassessed'
    const score = typeof dim?.score === 'number' ? dim.score : null
    return {
      key,
      label: info.label || key.replace(/_/g, ' '),
      score,
      level,
      statusLabel,
      cadence: LIVE_CADENCE_LABELS[key] || 'Assessed',
      assessed: level !== null || score !== null,
      accentHex: STATUS_ACCENT_HEX[statusLabel] || '#64748b',
    }
  })
}
