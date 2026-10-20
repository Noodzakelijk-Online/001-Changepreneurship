import { BURNOUT_SIGNAL_OPTIONS, LIFE_CHAOS_SIGNAL_OPTIONS, isPhase1StepAnswered } from './phase1FormContract.js'

// Stable boundaries keep newly added questions inside the guided navigation.
export function phase1QuestionGroups(steps, groups) {
  const starts = groups.map(group => steps.findIndex(step => step.id === group.firstStep))
  if (!steps.length || !groups.length || starts[0] !== 0
    || starts.some((start, index) => start < 0 || (index > 0 && start <= starts[index - 1]))) {
    throw new Error('Phase 1 groups must cover the ordered questionnaire')
  }
  return groups.map((group, index) => ({ ...group, start: starts[index], end: (starts[index + 1] ?? steps.length) - 1 }))
}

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
  if (step.type === 'skills-profile') return [
    `${nl ? 'Vaardigheidsniveau' : 'Skill level'}: ${formData.domain_skill_level ?? '—'}/5`,
    `${nl ? 'Relevante ervaring (jaren)' : 'Relevant experience (years)'}: ${formData.relevant_experience_years ?? '—'}`,
    `${nl ? 'Vergelijkbaar project afgerond' : 'Similar project completed'}: ${yesNo(formData.execution_history)}`,
  ].join('\n')
  if (step.type === 'skills-support') return [
    `${nl ? 'Betrokken mentor' : 'Active mentor'}: ${yesNo(formData.has_relevant_mentor)}`,
    `${nl ? 'Toegewijde technische medeoprichter' : 'Committed technical co-founder'}: ${yesNo(formData.has_technical_cofounder)}`,
    `${nl ? 'Handmatige of no-code eerste test' : 'Manual or no-code first test'}: ${yesNo(formData.using_nocode_tools)}`,
  ].join('\n')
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
