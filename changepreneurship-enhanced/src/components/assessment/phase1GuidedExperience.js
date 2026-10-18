import { BURNOUT_SIGNAL_OPTIONS, LIFE_CHAOS_SIGNAL_OPTIONS, isPhase1StepAnswered } from './phase1FormContract.js'

export function phase1Progress(steps, formData) {
  const answered = steps.filter(step => isPhase1StepAnswered(step, formData)).length
  return { answered, total: steps.length, percent: steps.length ? Math.round(answered / steps.length * 100) : 0, complete: steps.length > 0 && answered === steps.length }
}

// A saved profile is not proof that the next phase is unlocked. Keep routing
// grounded in the returned recommendation and explicit readiness blockers.
export function phase1ResultDestination(result) {
  const route = result?.recommended_route
  const level = result?.overall_readiness_level
  if (route === 'HARD_STOP' || route === 'STABILIZE' || (typeof level === 'number' && level >= 4)) return '/prepare'
  if (route === 'CONTINUE') return '/assessment/idea-discovery'
  return '/dashboard'
}

export function phase1ReviewAnswer(step, formData, locale = 'en') {
  const nl = locale === 'nl'
  const yesNo = value => typeof value === 'boolean' ? (value ? (nl ? 'Ja' : 'Yes') : (nl ? 'Nee' : 'No')) : (nl ? 'Niet beantwoord' : 'Not answered')
  const selection = (value, options) => !Array.isArray(value) ? (nl ? 'Niet beantwoord' : 'Not answered') : value.length === 0 ? (nl ? 'Geen van toepassing' : 'None apply') : value.map(item => options.find(option => option.value === item)?.label || item).join('; ')
  if (step.type === 'wellbeing') return (nl ? 'Stress: ' : 'Stress: ') + (formData.stress_level ?? '—') + '/5 · ' + (nl ? 'Energie: ' : 'Energy: ') + (formData.energy_level ?? '—') + '/5'
  if (step.type === 'signal-groups') return (nl ? 'Overbelasting: ' : 'Burnout signals: ') + selection(formData.burnout_signals, BURNOUT_SIGNAL_OPTIONS) + '\n' + (nl ? 'Omstandigheden: ' : 'Life disruptions: ') + selection(formData.life_chaos_signals, LIFE_CHAOS_SIGNAL_OPTIONS)
  if (step.type === 'checklist') return selection(formData[step.field], step.options)
  if (step.type === 'boolean-radio') return yesNo(formData[step.field])
  if (step.type === 'radio') return step.options.find(option => option.value === formData[step.field])?.label || (nl ? 'Niet beantwoord' : 'Not answered')
  if (step.type === 'slider') {
    const value = formData[step.field] === undefined ? (nl ? 'Niet beantwoord' : 'Not answered') : String(formData[step.field]) + step.suffix
    return value + (step.additionalFields?.length ? '\n' + step.additionalFields.map(field => field.label + ' ' + yesNo(formData[field.field])).join('\n') : '')
  }
  return String(formData[step.field] || '')
}
