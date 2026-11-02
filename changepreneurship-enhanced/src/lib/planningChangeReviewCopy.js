export const PLANNING_PRIORITY_CONTEXT_ISSUE = 'planning_change_priority_context_incomplete'

export function localizePlanningChangeNextAction(nextAction, issues, locale) {
  if (locale === 'nl' && Array.isArray(issues) && issues.includes(PLANNING_PRIORITY_CONTEXT_ISSUE)) {
    return 'Leg de reden voor deze prioriteit en de bijbehorende capaciteitsaannames vast; werk wordt niet gerangschikt of verdeeld.'
  }
  return nextAction
}
