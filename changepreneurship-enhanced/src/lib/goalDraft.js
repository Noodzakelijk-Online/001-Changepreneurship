// A display projection only: callers must update the original draft, not this
// normalized view, so editing one field never discards unrelated stored data.
export function goalDraftView(value) {
  const object = value && typeof value === 'object' && !Array.isArray(value)
  const register = object ? value : { goals: [], trade_off_rule: '' }
  let needsRepair = value != null && !object
  const rawGoals = Array.isArray(register.goals) ? register.goals : []
  if (register.goals != null && !Array.isArray(register.goals)) needsRepair = true
  const seen = new Set()
  const goals = rawGoals.flatMap(raw => {
    if (!raw || typeof raw !== 'object' || typeof raw.id !== 'string' || !/^[a-zA-Z0-9_-]{1,80}$/.test(raw.id) || seen.has(raw.id)) {
      needsRepair = true
      return []
    }
    seen.add(raw.id)
    const goal = { ...raw }
    for (const [key, entry] of Object.entries(goal)) {
      if (['dependencies', 'components', 'evidence_links'].includes(key)) continue
      if (typeof entry !== 'string') { goal[key] = ''; needsRepair = true }
    }
    for (const key of ['dependencies', 'components', 'evidence_links']) {
      const entries = raw[key]
      const valid = key === 'evidence_links'
        ? entry => entry && Number.isSafeInteger(entry.id) && entry.id > 0 && typeof entry.basis === 'string'
        : entry => typeof entry === 'string'
      goal[key] = Array.isArray(entries) ? entries.filter(valid) : []
      if (entries != null && (!Array.isArray(entries) || goal[key].length !== entries.length)) needsRepair = true
    }
    return [goal]
  })
  const tradeOffRule = typeof register.trade_off_rule === 'string' ? register.trade_off_rule : ''
  if (register.trade_off_rule != null && typeof register.trade_off_rule !== 'string') needsRepair = true
  return { register, rawGoals, goals, tradeOffRule, needsRepair }
}
