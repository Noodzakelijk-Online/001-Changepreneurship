export const ECONOMIC_SCENARIO_KEYS = ['unit_label', 'currency', 'price_per_unit', 'variable_cost_per_unit', 'monthly_fixed_cost', 'monthly_sales_units']
export const ECONOMIC_METRIC_KEYS = ['contribution_per_unit', 'monthly_revenue', 'monthly_variable_cost', 'monthly_operating_result', 'minimum_whole_units_to_cover_costs']
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)
const decimal = value => typeof value === 'string' && value.length <= 100 && /^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$/.test(value)
export function economicMetricView(value) {
  if (!object(value) || Object.keys(value).some(key => !ECONOMIC_METRIC_KEYS.includes(key))) return { valid: false, entries: [] }
  if (!Object.keys(value).length) return { valid: true, entries: [] }
  const valid = ECONOMIC_METRIC_KEYS.every(key => key === 'minimum_whole_units_to_cover_costs'
    ? value[key] === null || (typeof value[key] === 'string' && value[key].length <= 100 && /^(?:0|[1-9][0-9]*)$/.test(value[key]))
    : decimal(value[key]) && (!['monthly_revenue', 'monthly_variable_cost'].includes(key) || !value[key].startsWith('-')))
  return { valid, entries: valid ? ECONOMIC_METRIC_KEYS.map(key => [key, value[key]]) : [] }
}
export function isEconomicScenarioReview(value) {
  if (!object(value) || !['not_provided', 'needs_recalculation', 'needs_input', 'needs_review', 'ready_for_review'].includes(value.status)
    || !object(value.field_errors) || !Object.entries(value.field_errors).every(([key, text]) => ECONOMIC_SCENARIO_KEYS.includes(key) && typeof text === 'string')
    || !economicMetricView(value.calculated_metrics).valid || typeof value.decision !== 'string'
    || !Array.isArray(value.analysis_notes) || !value.analysis_notes.every(note => typeof note === 'string')
    || !(value.scenario_currency === null || (typeof value.scenario_currency === 'string' && /^[A-Z]{3}$/.test(value.scenario_currency)))
    || !(value.scenario_unit === null || (typeof value.scenario_unit === 'string' && value.scenario_unit.trim().length > 0 && value.scenario_unit.length <= 80))) return false
  const hasMetrics = economicMetricView(value.calculated_metrics).entries.length > 0
  if (['not_provided', 'needs_recalculation'].includes(value.status)) return !hasMetrics && !Object.keys(value.field_errors).length && value.scenario_currency === null && value.scenario_unit === null
  if (value.status === 'needs_input') return !hasMetrics && Object.keys(value.field_errors).length > 0 && value.scenario_currency === null && value.scenario_unit === null
  return hasMetrics && Object.keys(value.field_errors).length === 0 && value.scenario_currency !== null && value.scenario_unit !== null
}
export function economicScenarioView(result) {
  if (!object(result)) return { valid: false, entries: [] }
  const view = economicMetricView(result.calculated_metrics)
  const review = result.scenario_review
  if (!view.valid || (review !== undefined && !isEconomicScenarioReview(review))) return { valid: false, entries: [] }
  if (view.entries.length && (!(typeof result.scenario_currency === 'string' && /^[A-Z]{3}$/.test(result.scenario_currency)) || typeof result.scenario_unit !== 'string' || !result.scenario_unit.trim() || result.scenario_unit.length > 80)) return { valid: false, entries: [] }
  if (review !== undefined && view.entries.length && (!['needs_review', 'ready_for_review'].includes(review.status) || result.scenario_currency !== review.scenario_currency || result.scenario_unit !== review.scenario_unit || ECONOMIC_METRIC_KEYS.some(key => result.calculated_metrics[key] !== review.calculated_metrics[key]))) return { valid: false, entries: [] }
  return { ...view, suppressed: !view.entries.length && !!review && ['needs_review', 'ready_for_review'].includes(review.status) }
}
