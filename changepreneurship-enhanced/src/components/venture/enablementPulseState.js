export const ENABLEMENT_STATUS_BADGE_STYLES = Object.freeze({
  'Strong':     'bg-emerald-500/10 border-emerald-500/25 text-emerald-700',
  'Adequate':   'bg-sky-500/10 border-sky-500/25 text-sky-700',
  'Watch':      'bg-yellow-500/10 border-yellow-500/30 text-amber-800',
  'Soft Block': 'bg-orange-500/10 border-orange-500/30 text-orange-700',
  'Hard Block': 'bg-red-500/10 border-red-500/30 text-red-700',
  'Hard Stop':  'bg-red-700/15 border-red-700/40 text-red-800',
  'Unknown':    'bg-muted border-border text-muted-foreground',
})

const STATUS_RANK = {
  'Strong': 0,
  'Adequate': 1,
  'Watch': 2,
  'Soft Block': 3,
  'Hard Block': 4,
  'Hard Stop': 5,
}

function worstStatusLabel(...labels) {
  let worst = null
  let worstRank = -1
  for (const label of labels) {
    if (typeof label === 'string' && Object.prototype.hasOwnProperty.call(STATUS_RANK, label)) {
      if (STATUS_RANK[label] > worstRank) {
        worstRank = STATUS_RANK[label]
        worst = label
      }
    }
  }
  return worst || 'Unknown'
}

const CAPITAL_INTENSITY_OPTIONS = Object.freeze([
  'LOW',
  'MEDIUM',
  'HIGH',
  'HARDWARE',
  'REGULATED',
  'INVENTORY',
])

function clampNumber(value, min, max, fallback) {
  const num = Number(value)
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, num))
}

function clampInt(value, min, max, fallback) {
  const num = Number(value)
  if (!Number.isFinite(num)) return fallback
  return Math.min(max, Math.max(min, Math.round(num)))
}

function parseOptionalMoney(value, maximum = 100_000_000) {
  if (value === null || value === undefined || String(value).trim() === '') return null
  const num = Number(value)
  if (!Number.isFinite(num)) return null
  return Math.min(maximum, Math.max(0, num))
}

export function computeCashflowRunwayPreview(form = {}) {
  const src = form && typeof form === 'object' ? form : {}
  const liquidSavings = parseOptionalMoney(src.liquid_savings)
  const monthlyEssentialBurn = parseOptionalMoney(src.monthly_essential_burn)
  if (liquidSavings === null || monthlyEssentialBurn === null) {
    return {
      hasCashflow: false,
      netBurn: null,
      derivedMonths: null,
      unringfencedBudget: false,
    }
  }
  const outsideIncome = parseOptionalMoney(src.monthly_outside_income) ?? 0
  const experimentBudget = parseOptionalMoney(src.venture_experiment_budget)
  const netBurn = Math.max(0, monthlyEssentialBurn - outsideIncome)
  const derivedMonths = netBurn <= 0
    ? 36
    : Math.min(120, Math.round((liquidSavings / netBurn) * 10) / 10)
  const unringfencedBudget = experimentBudget !== null && experimentBudget > 0 && (
    liquidSavings > 0 ? experimentBudget > liquidSavings * 0.5 : true
  )
  return {
    hasCashflow: true,
    netBurn,
    derivedMonths,
    unringfencedBudget,
  }
}

export function normalizePulseForm(pulseDefaults = {}) {
  const src = pulseDefaults && typeof pulseDefaults === 'object' ? pulseDefaults : {}
  const encumberedShare = clampNumber(src.encumbered_runway_share, 0, 0.95, 0)
  const capIntensity = String(src.venture_capital_intensity || '').toUpperCase()
  const normMoneyField = val => (
    val === null || val === undefined || String(val).trim() === ''
      ? ''
      : clampNumber(val, 0, 100_000_000, 0)
  )
  return {
    financial_runway_months: clampNumber(src.financial_runway_months, 0, 120, 6),
    encumbered_runway_share_pct: Math.round(encumberedShare * 100),
    liquid_savings: normMoneyField(src.liquid_savings),
    monthly_essential_burn: normMoneyField(src.monthly_essential_burn),
    monthly_outside_income: normMoneyField(src.monthly_outside_income),
    venture_experiment_budget: normMoneyField(src.venture_experiment_budget),
    reemployment_months: clampNumber(src.reemployment_months, 0, 60, 3),
    debt_pressure_level:
      src.debt_pressure_level === null || src.debt_pressure_level === undefined || src.debt_pressure_level === ''
        ? 0
        : clampInt(src.debt_pressure_level, 0, 5, 0),
    has_dependants: Boolean(src.has_dependants),
    high_debt: Boolean(src.high_debt),
    venture_capital_intensity: CAPITAL_INTENSITY_OPTIONS.includes(capIntensity) ? capIntensity : 'LOW',
    income_stable: Boolean(src.income_stable),
    weekly_available_hours: clampNumber(src.weekly_available_hours, 0, 112, 12),
    stress_level: clampInt(src.stress_level, 0, 5, 2),
    energy_level: clampInt(src.energy_level, 0, 5, 3),
    concurrent_life_disruptions: clampInt(src.concurrent_life_disruptions, 0, 10, 0),
    benefit_cliff_risk: Boolean(src.benefit_cliff_risk),
    healthcare_continuity_risk: Boolean(src.healthcare_continuity_risk),
    caregiving_without_backup: Boolean(src.caregiving_without_backup),
    active_visa_work_bar: Boolean(src.active_visa_work_bar),
    kyc_or_disqualification_bar: Boolean(src.kyc_or_disqualification_bar),
    non_solicitation_risk: Boolean(src.non_solicitation_risk),
    university_or_grant_ip_risk: Boolean(src.university_or_grant_ip_risk),
    cofounder_count: clampInt(src.cofounder_count, 1, 20, 1),
    vesting_cliff_agreed: src.vesting_cliff_agreed === undefined ? true : Boolean(src.vesting_cliff_agreed),
    ip_assigned_all_contributors: src.ip_assigned_all_contributors === undefined ? true : Boolean(src.ip_assigned_all_contributors),
    deadlock_mechanism_defined: src.deadlock_mechanism_defined === undefined ? true : Boolean(src.deadlock_mechanism_defined),
    solo_continuity_runbook_ready: src.solo_continuity_runbook_ready === undefined ? true : Boolean(src.solo_continuity_runbook_ready),
    paying_customers_exist: Boolean(src.paying_customers_exist),
    user_customer_payer_same:
      typeof src.user_customer_payer_same === 'boolean' ? src.user_customer_payer_same : null,
    falsification_criteria_defined:
      typeof src.falsification_criteria_defined === 'boolean' ? src.falsification_criteria_defined : null,
  }
}

export function buildPulseSubmissionPayload(form = {}) {
  const normalized = normalizePulseForm(form)
  const rawPct = form && typeof form === 'object' && form.encumbered_runway_share_pct !== undefined
    ? clampNumber(form.encumbered_runway_share_pct, 0, 95, normalized.encumbered_runway_share_pct)
    : normalized.encumbered_runway_share_pct
  const encumberedShare = Math.min(0.95, Math.max(0, Math.round(rawPct) / 100))

  const payload = {
    financial_runway_months: normalized.financial_runway_months,
    encumbered_runway_share: Number(encumberedShare.toFixed(2)),
    liquid_savings: parseOptionalMoney(form?.liquid_savings),
    monthly_essential_burn: parseOptionalMoney(form?.monthly_essential_burn),
    monthly_outside_income: parseOptionalMoney(form?.monthly_outside_income),
    venture_experiment_budget: parseOptionalMoney(form?.venture_experiment_budget),
    reemployment_months: normalized.reemployment_months,
    debt_pressure_level: normalized.debt_pressure_level,
    has_dependants: normalized.has_dependants,
    high_debt: normalized.high_debt || normalized.debt_pressure_level >= 4,
    venture_capital_intensity: normalized.venture_capital_intensity,
    income_stable: normalized.income_stable,
    weekly_available_hours: normalized.weekly_available_hours,
    stress_level: normalized.stress_level,
    energy_level: normalized.energy_level,
    concurrent_life_disruptions: normalized.concurrent_life_disruptions,
    benefit_cliff_risk: normalized.benefit_cliff_risk,
    healthcare_continuity_risk: normalized.healthcare_continuity_risk,
    caregiving_without_backup: normalized.caregiving_without_backup,
    active_visa_work_bar: normalized.active_visa_work_bar,
    kyc_or_disqualification_bar: normalized.kyc_or_disqualification_bar,
    non_solicitation_risk: normalized.non_solicitation_risk,
    university_or_grant_ip_risk: normalized.university_or_grant_ip_risk,
    cofounder_count: normalized.cofounder_count,
    vesting_cliff_agreed: normalized.vesting_cliff_agreed,
    ip_assigned_all_contributors: normalized.ip_assigned_all_contributors,
    deadlock_mechanism_defined: normalized.deadlock_mechanism_defined,
    solo_continuity_runbook_ready: normalized.solo_continuity_runbook_ready,
    paying_customers_exist: normalized.paying_customers_exist,
  }
  if (typeof normalized.user_customer_payer_same === 'boolean') {
    payload.user_customer_payer_same = normalized.user_customer_payer_same
  }
  if (typeof normalized.falsification_criteria_defined === 'boolean') {
    payload.falsification_criteria_defined = normalized.falsification_criteria_defined
  }
  return payload
}

export function summarizeEnablementTiles(health) {
  const runway = health?.runway || {}
  const legal = health?.legal_safeguards || {}
  const economic = health?.economic_safeguards || {}
  const governance = health?.governance || {}
  const provenance = health?.evidence_provenance || {}
  const sustainment = health?.sustainment || {}

  // 1. True Runway & Burn-Down
  const effectiveMonths = runway.effective_months
  const runwayStatus = runway.status_label || 'Unknown'
  const runwaySummary = effectiveMonths == null
    ? 'Complete Phase 1 or record a 60s pulse to compute unencumbered burn-down.'
    : `${runway.band_label || runwayStatus} — ${effectiveMonths} effective months remaining.`
  const provenancePart = runway.provenance_label ? `${runway.provenance_label} · ` : ''
  const safeWindowPart = !runway.income_stable && runway.safe_experiment_window_months != null
    ? ` · Safe window: ${runway.safe_experiment_window_months}m`
    : ''
  const runwayDetail = effectiveMonths == null
    ? 'Tracks liquid buffer after encumbered haircut and elapsed burn-down.'
    : `${provenancePart}${runway.days_elapsed ?? 0}d since snapshot · ${runway.income_stable ? 'Stable outside income' : 'Drawing from personal buffer'}${safeWindowPart}${runway.needs_28d_pulse ? ' · 28d pulse due' : ''}`

  // 2. Civic & Economic Safeguards
  const legalFlagCount = [
    legal.active_visa_work_bar,
    legal.kyc_or_disqualification_bar,
    legal.university_or_grant_ip_risk,
    legal.non_solicitation_risk,
  ].filter(Boolean).length
  const econFlagCount = [
    economic.benefit_cliff_risk,
    economic.healthcare_continuity_risk,
  ].filter(Boolean).length
  const safeguardStatus = worstStatusLabel(legal.status_label, economic.status_label)
  const totalFlags = legalFlagCount + econFlagCount
  const safeguardSummary = totalFlags === 0
    ? 'No unresolved visa, KYB, IP encumbrance, benefit-cliff, or healthcare transition flags.'
    : `${totalFlags} active civic or economic safeguard${totalFlags === 1 ? '' : 's'} require attention before high-risk steps.`
  const safeguardDetail = [
    legal.active_visa_work_bar ? 'Visa work bar' : null,
    legal.kyc_or_disqualification_bar ? 'KYB / fiduciary check' : null,
    legal.university_or_grant_ip_risk ? 'University / grant IP' : null,
    legal.non_solicitation_risk ? 'Non-solicitation' : null,
    economic.benefit_cliff_risk ? 'Benefit cliff' : null,
    economic.healthcare_continuity_risk ? 'Healthcare transition' : null,
  ].filter(Boolean).join(' · ') || 'Jurisdictional work rights, fiduciary clearance, and household floor active.'

  // 3. Household & Co-Founder Governance
  const isMulti = Boolean(governance.is_multi_founder)
  const govStatus = governance.status_label || 'Unknown'
  let govSummary
  if (isMulti) {
    const missingTriad = [
      governance.ip_assigned_all_contributors === false ? 'contributor IP assignment' : null,
      governance.vesting_cliff_agreed === false ? '4y/1y vesting cliff' : null,
      governance.deadlock_mechanism_defined === false ? 'deadlock tie-breaker' : null,
    ].filter(Boolean)
    govSummary = missingTriad.length > 0
      ? `Multi-founder team (${governance.cofounder_count} contributors) missing ${missingTriad.join(', ')}.`
      : `Multi-founder governance triad confirmed across ${governance.cofounder_count} contributors.`
  } else {
    govSummary = sustainment.solo_continuity_runbook_ready === false
      ? 'Solo founder continuity runbook not yet marked ready for 14-day recovery.'
      : 'Solo founder operating mode with continuity runbook tracked.'
  }
  const govDetail = governance.caregiving_without_backup
    ? 'Caregiving backup gap flagged · pace hard SLA commitments.'
    : `Workspace collaborators: ${governance.workspace_collaborator_count ?? 1}`

  // 4. Evidence Provenance & Anti-Gaming
  const provStatus = provenance.status_label || 'Unknown'
  const antiGamingFlags = [
    provenance.burst_stuffing_detected ? 'rapid burst pattern' : null,
    provenance.duplicate_signal_detected ? 'duplicate signal notes' : null,
    provenance.confirmation_bias_warning ? '0% objection pattern' : null,
  ].filter(Boolean)
  const provSummary = antiGamingFlags.length > 0
    ? `Evidence audit flagged ${antiGamingFlags.join(', ')}.`
    : (provenance.total_count ?? 0) === 0
      ? 'No evidence entries recorded yet — direct customer interviews establish baseline provenance.'
      : `${provenance.counterparty_backed_count ?? 0} counterparty-backed fresh signal${provenance.counterparty_backed_count === 1 ? '' : 's'} out of ${provenance.total_count}.`
  const provDetail = `${provenance.fresh_count ?? 0} fresh · ${provenance.stale_count ?? 0} stale evidence items audited`

  return [
    {
      id: 'runway',
      title: 'True Runway & Burn-Down',
      statusLabel: runwayStatus,
      summary: runwaySummary,
      detail: runwayDetail,
    },
    {
      id: 'safeguards',
      title: 'Civic & Economic Safeguards',
      statusLabel: safeguardStatus,
      summary: safeguardSummary,
      detail: safeguardDetail,
    },
    {
      id: 'governance',
      title: 'Household & Co-Founder Governance',
      statusLabel: govStatus,
      summary: govSummary,
      detail: govDetail,
    },
    {
      id: 'provenance',
      title: 'Evidence Provenance & Anti-Gaming',
      statusLabel: provStatus,
      summary: provSummary,
      detail: provDetail,
    },
  ]
}

export function summarizeIdeaClarityStrip(health) {
  const idea = health?.idea_clarity
  const hasLevel = typeof idea?.status_level === 'number'
  const visible = Boolean(idea && (idea.has_live_signal || hasLevel))
  if (!visible) {
    return {
      visible: false,
      statusLabel: 'Unknown',
      statusLevel: null,
      provenance: 'V0_RAW_THESIS',
      provenanceLabel: 'Raw thesis (V0)',
      directEvidenceCount: 0,
      interviewCount: 0,
      pivotCount: 0,
      falsifiableAssumptionCount: 0,
      churnWarning: false,
      summaryText: '',
    }
  }
  const directEvidenceCount = Number(idea.direct_evidence_count ?? 0)
  const interviewCount = Number(idea.interview_count ?? 0)
  const pivotCount = Number(idea.pivot_count ?? 0)
  const falsifiableAssumptionCount = Number(idea.falsifiable_assumption_count ?? 0)
  const churnWarning = Boolean(idea.churn_warning)
  const statusLabel = idea.status_label || 'Unknown'
  const provenance = idea.provenance || 'V0_RAW_THESIS'
  const provenanceLabel = idea.provenance_label || 'Raw thesis (V0)'
  let summaryText = `${provenanceLabel} · ${directEvidenceCount} direct evidence · ${falsifiableAssumptionCount} falsifiable assumption${falsifiableAssumptionCount === 1 ? '' : 's'}`
  if (churnWarning) {
    summaryText = `${pivotCount} concept pivots with ${interviewCount} interview${interviewCount === 1 ? '' : 's'} (< 5) — complete interviews before pivoting again.`
  } else if (idea.broad_target_detected) {
    summaryText = `Target customer segment is too broad (${provenanceLabel}) — narrow to a specific beachhead user.`
  } else if (idea.feature_only_detected || idea.idea_is_just_features === true) {
    summaryText = `Concept emphasizes features without measurable pain (${provenanceLabel}) — anchor on buyer pain and outcome.`
  }
  return {
    visible: true,
    statusLabel,
    statusLevel: hasLevel ? idea.status_level : null,
    provenance,
    provenanceLabel,
    directEvidenceCount,
    interviewCount,
    pivotCount,
    falsifiableAssumptionCount,
    churnWarning,
    summaryText,
  }
}
