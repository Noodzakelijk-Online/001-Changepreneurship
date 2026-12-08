const IDEMPOTENCY_KEY_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._:-]{7,127}$/

export const BURNOUT_SIGNAL_OPTIONS = Object.freeze([
  { value: 'persistent-exhaustion', label: 'Persistent exhaustion' },
  { value: 'sleep-disruption', label: 'Sleep disruption' },
  { value: 'cynicism-or-detachment', label: 'Cynicism or detachment' },
  { value: 'concentration-difficulty', label: 'Difficulty concentrating' },
  { value: 'physical-stress-symptoms', label: 'Physical stress symptoms' },
  { value: 'reduced-performance', label: 'Reduced performance' },
  { value: 'social-withdrawal', label: 'Withdrawing from other people' },
])

export const LIFE_CHAOS_SIGNAL_OPTIONS = Object.freeze([
  { value: 'housing-instability', label: 'Housing instability' },
  { value: 'caregiving-crisis', label: 'A caregiving crisis' },
  { value: 'relationship-crisis', label: 'A relationship crisis' },
  { value: 'legal-or-safety-crisis', label: 'A legal or personal-safety crisis' },
])

export function inferMotivationType(raw) {
  if (!raw) return 'MIXED'
  const lower = raw.toLowerCase()
  if (lower.includes('lost') || lower.includes('fired') || lower.includes('laid off')) return 'ESCAPIST'
  if (lower.includes('money') || lower.includes('income') || lower.includes('rich')) return 'FINANCIAL_ONLY'
  if (lower.includes('impact') || lower.includes('help people') || lower.includes('social')) return 'IMPACT'
  if (lower.includes('passionate') || lower.includes('love')) return 'PASSION'
  if (lower.includes('believe') || lower.includes('mission')) return 'MISSION'
  return 'MIXED'
}

export function inferTargetUserSpecific(description) {
  if (!description || typeof description !== 'string') return false
  const trimmed = description.trim()
  if (trimmed.length <= 15) return false
  const lower = trimmed.toLowerCase()
  const alwaysBroad = [
    'everyone',
    'anyone',
    'all people',
    'everybody',
    'any person',
    'all businesses',
    'general public',
    'consumers in general',
  ]
  if (alwaysBroad.some(value => lower.includes(value))) {
    return false
  }
  const genericBroad = ['small businesses', 'smbs', 'b2b companies', 'b2c users', 'companies', 'enterprises']
  const hasConcreteQualifier = /\b(with|who|that|in|for|struggling|losing|spending|managing|using)\b|\d+|clinic|therapist|designer|founder|nurse|teacher|lawyer|contractor|accountant|engineer|store|shop|restaurant|agency|broker/i.test(trimmed)
  if (genericBroad.some(term => lower === term || (lower.includes(term) && !hasConcreteQualifier))) {
    return false
  }
  return true
}

export function inferIdeaFeatureOnly(ideaDescription, valueProposition = '') {
  const combined = `${ideaDescription || ''} ${valueProposition || ''}`.trim()
  if (!combined) return false
  const looksFeatureLike = /\b(ai[- ]?powered|platform|dashboard|app with|tool with|chatbot|saas with|mobile app|web app|portal)\b/i.test(combined)
  if (!looksFeatureLike) return false
  const hasPainOrOutcome = /\b(struggle|struggling|waste|wasting|lose|losing|pain|manual|hours|delay|cost|error|errors|compliance|miss|missing|hard to|unable to|without needing|save|saving|reduce|prevent|automate|automatically|help\b.*\bmanage)\b/i.test(combined)
  return !hasPainOrOutcome
}

export function inferIdeaProblemDefined(ideaDescription) {
  return Boolean(ideaDescription && ideaDescription.trim().length > 20)
}

const PHASE1_CAPITAL_INTENSITY_OPTIONS = new Set([
  'LOW',
  'MEDIUM',
  'HIGH',
  'HARDWARE',
  'REGULATED',
  'INVENTORY',
])

function parseOptionalPhase1Float(value, min, max) {
  if (value === null || value === undefined || String(value).trim() === '') return null
  if (typeof value === 'boolean') return null
  const num = Number(value)
  if (!Number.isFinite(num)) return null
  return Math.min(max, Math.max(min, num))
}

export function computePhase1CashflowMonths(formData = {}) {
  const savings = parseOptionalPhase1Float(formData?.liquid_savings, 0, 100_000_000)
  const burn = parseOptionalPhase1Float(formData?.monthly_essential_burn, 0, 100_000_000)
  if (savings === null || burn === null) return null
  const outside = parseOptionalPhase1Float(formData?.monthly_outside_income, 0, 100_000_000) ?? 0
  const netBurn = Math.max(0, burn - outside)
  if (netBurn <= 0) return 36
  return Math.min(36, Math.max(0, Math.round(savings / netBurn)))
}

export function buildPhase1Payload(formData) {
  if (!Array.isArray(formData.legal_restrictions)) {
    throw new Error('Legal restrictions require an explicit answer')
  }
  const legalRestrictions = formData.legal_restrictions
  const payload = {
    idea_description: formData.idea_description,
    motivation_raw: formData.motivation_raw,
    target_user_description: formData.target_user_description,
    primary_fear: formData.primary_fear,
    weekly_available_hours: Number(formData.weekly_available_hours),
    financial_runway_months: Math.min(36, Math.max(0, Math.round(Number(formData.financial_runway_months)))),
    income_stable: formData.income_stable,
    has_spoken_to_users: formData.has_spoken_to_users,
    has_non_compete: legalRestrictions.includes('has_non_compete'),
    employer_ip_risk: legalRestrictions.includes('employer_ip_risk'),
    immigration_restriction: legalRestrictions.includes('immigration_restriction'),
    illegal_venture: legalRestrictions.includes('illegal_venture'),
    motivation_type: inferMotivationType(formData.motivation_raw),
    target_user_specific: inferTargetUserSpecific(formData.target_user_description),
    problem_defined: inferIdeaProblemDefined(formData.idea_description),
    paying_customers_exist: formData.paying_customers_exist,
    stress_level: formData.stress_level,
    burnout_signals: Array.isArray(formData.burnout_signals)
      ? [...formData.burnout_signals]
      : formData.burnout_signals,
    life_chaos_signals: Array.isArray(formData.life_chaos_signals)
      ? [...formData.life_chaos_signals]
      : formData.life_chaos_signals,
    energy_level: formData.energy_level,
    domain_skill_level: formData.domain_skill_level,
    relevant_experience_years: formData.relevant_experience_years,
    execution_history: formData.execution_history,
    has_relevant_mentor: formData.has_relevant_mentor,
    has_technical_cofounder: formData.has_technical_cofounder,
    using_nocode_tools: formData.using_nocode_tools,
  }

  for (const field of [
    'liquid_savings',
    'monthly_essential_burn',
    'monthly_outside_income',
    'venture_experiment_budget',
  ]) {
    const parsed = parseOptionalPhase1Float(formData[field], 0, 100_000_000)
    if (parsed !== null) payload[field] = parsed
  }

  const encumberedDirect = parseOptionalPhase1Float(formData.encumbered_runway_share, 0, 0.95)
  if (encumberedDirect !== null) {
    payload.encumbered_runway_share = Number(encumberedDirect.toFixed(2))
  } else {
    const encumberedPct = parseOptionalPhase1Float(formData.encumbered_runway_share_pct, 0, 95)
    if (encumberedPct !== null) {
      payload.encumbered_runway_share = Number((encumberedPct / 100).toFixed(2))
    }
  }

  const reemploymentMonths = parseOptionalPhase1Float(formData.reemployment_months, 0, 60)
  if (reemploymentMonths !== null) payload.reemployment_months = reemploymentMonths

  const debtPressure = parseOptionalPhase1Float(formData.debt_pressure_level, 0, 5)
  if (debtPressure !== null) payload.debt_pressure_level = Math.round(debtPressure)

  for (const boolField of [
    'has_dependants',
    'high_debt',
    'benefit_cliff_risk',
    'healthcare_continuity_risk',
  ]) {
    if (typeof formData[boolField] === 'boolean') {
      payload[boolField] = formData[boolField]
    }
  }

  if (typeof formData.venture_capital_intensity === 'string') {
    const normalizedCap = formData.venture_capital_intensity.trim().toUpperCase()
    if (PHASE1_CAPITAL_INTENSITY_OPTIONS.has(normalizedCap)) {
      payload.venture_capital_intensity = normalizedCap
    }
  }
  const optionalTextFields = ['value_proposition', 'first_use_case', 'falsification_criteria']
  for (const field of optionalTextFields) {
    if (typeof formData[field] === 'string') {
      const cleaned = formData[field].trim().slice(0, 2000)
      if (cleaned) {
        payload[field] = cleaned
      }
    }
  }
  if (typeof formData.user_customer_payer_same === 'boolean') {
    payload.user_customer_payer_same = formData.user_customer_payer_same
  }

  return payload
}

export function isPhase1StepAnswered(step, formData) {
  if (step.type === 'textarea') {
    return typeof formData[step.field] === 'string'
      && formData[step.field].trim().length >= 5
  }
  if (step.type === 'radio') {
    return typeof formData[step.field] === 'string'
      && formData[step.field].length > 0
  }
  if (step.type === 'boolean-radio') {
    return typeof formData[step.field] === 'boolean'
  }
  if (step.type === 'slider') {
    const value = formData[step.field]
    const sliderAnswered = Number.isInteger(value)
      && value >= step.min
      && value <= step.max
    const additionalAnswered = (step.additionalFields || []).every(field => (
      field.type !== 'boolean-radio'
      || typeof formData[field.field] === 'boolean'
    ))
    return sliderAnswered && additionalAnswered
  }
  if (step.type === 'checklist') {
    return Array.isArray(formData[step.field])
  }
  if (step.type === 'wellbeing') {
    return Number.isInteger(formData.stress_level)
      && formData.stress_level >= 0
      && formData.stress_level <= 5
      && Number.isInteger(formData.energy_level)
      && formData.energy_level >= 0
      && formData.energy_level <= 5
  }
  if (step.type === 'signal-groups') {
    return Array.isArray(formData.burnout_signals)
      && Array.isArray(formData.life_chaos_signals)
  }
  if (step.type === 'skills-profile') {
    return Number.isInteger(formData.domain_skill_level)
      && formData.domain_skill_level >= 0
      && formData.domain_skill_level <= 5
      && Number.isInteger(formData.relevant_experience_years)
      && formData.relevant_experience_years >= 0
      && formData.relevant_experience_years <= 30
      && typeof formData.execution_history === 'boolean'
  }
  if (step.type === 'skills-support') {
    return [
      'has_relevant_mentor',
      'has_technical_cofounder',
      'using_nocode_tools',
    ].every(field => typeof formData[field] === 'boolean')
  }
  return false
}

export function buildPhase1RoutingResponses(formData) {
  const response = {}
  const copyWhen = (field, predicate) => {
    if (predicate(formData[field])) response[field] = formData[field]
  }

  for (const field of [
    'idea_description',
    'motivation_raw',
    'target_user_description',
    'primary_fear',
    'has_spoken_to_users',
  ]) {
    copyWhen(field, value => typeof value === 'string' && value.trim().length > 0)
  }
  for (const field of [
    'weekly_available_hours',
    'financial_runway_months',
    'stress_level',
    'energy_level',
  ]) {
    copyWhen(field, Number.isInteger)
  }
  for (const field of ['income_stable', 'paying_customers_exist']) {
    copyWhen(field, value => typeof value === 'boolean')
  }
  for (const field of ['burnout_signals', 'life_chaos_signals']) {
    copyWhen(field, Array.isArray)
  }

  if (typeof formData.motivation_raw === 'string' && formData.motivation_raw.trim()) {
    response.motivation_type = inferMotivationType(formData.motivation_raw)
  }
  if (
    typeof formData.target_user_description === 'string'
    && formData.target_user_description.trim()
  ) {
    response.target_user_specific = inferTargetUserSpecific(
      formData.target_user_description,
    )
  }
  if (typeof formData.idea_description === 'string' && formData.idea_description.trim()) {
    response.problem_defined = inferIdeaProblemDefined(formData.idea_description)
  }
  if (typeof formData.user_customer_payer_same === 'boolean') {
    response.user_customer_payer_same = formData.user_customer_payer_same
  }
  if (Array.isArray(formData.legal_restrictions)) {
    for (const field of [
      'has_non_compete',
      'employer_ip_risk',
      'immigration_restriction',
      'illegal_venture',
    ]) {
      response[field] = formData.legal_restrictions.includes(field)
    }
  }

  return response
}

export function updateSignalSelection(currentValue, signal, checked) {
  const selected = Array.isArray(currentValue) ? currentValue : []
  if (checked) {
    return selected.includes(signal) ? selected : [...selected, signal]
  }
  const next = selected.filter(value => value !== signal)
  return next.length > 0 ? next : undefined
}

export function markNoSignals(checked) {
  return checked ? [] : undefined
}

function sortForStableJson(value) {
  if (Array.isArray(value)) return value.map(sortForStableJson)
  if (!value || typeof value !== 'object') return value
  return Object.fromEntries(
    Object.keys(value)
      .sort()
      .map(key => [key, sortForStableJson(value[key])]),
  )
}

export function fingerprintPhase1Payload(payload) {
  return JSON.stringify(sortForStableJson(payload))
}

export function createPhase1IdempotencyKey(cryptoProvider = globalThis.crypto) {
  let randomPart = cryptoProvider?.randomUUID?.()
  if (!randomPart && cryptoProvider?.getRandomValues) {
    const bytes = new Uint8Array(16)
    cryptoProvider.getRandomValues(bytes)
    randomPart = Array.from(bytes, byte => byte.toString(16).padStart(2, '0')).join('')
  }
  const key = randomPart ? `phase1-${randomPart}` : ''
  if (!IDEMPOTENCY_KEY_PATTERN.test(key)) {
    throw new Error('Secure retry protection is unavailable in this browser')
  }
  return key
}

export function resolvePhase1SubmissionAttempt(
  previousAttempt,
  payload,
  createKey = createPhase1IdempotencyKey,
) {
  const fingerprint = fingerprintPhase1Payload(payload)
  if (previousAttempt?.fingerprint === fingerprint) return previousAttempt
  return {
    fingerprint,
    idempotencyKey: createKey(),
  }
}
