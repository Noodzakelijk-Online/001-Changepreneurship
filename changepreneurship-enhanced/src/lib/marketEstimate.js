export const MARKET_UNITS = ['unknown', 'people', 'organisations', 'transactions', 'currency']
export const MARKET_CONTEXT = ['currency', 'geography', 'period', 'population', 'source', 'method', 'assumptions']
export const MARKET_AMOUNTS = ['tam', 'sam', 'som']
export const MARKET_RATIOS = ['sam_of_tam_percent', 'som_of_sam_percent', 'som_of_tam_percent']
export function visibleMarketContext(estimate) {
  return MARKET_CONTEXT.filter(key => key !== 'currency' || estimate.unit === 'currency' || estimate.currency !== '')
}
const KEYS = ['unit', ...MARKET_CONTEXT, ...MARKET_AMOUNTS]
const object = value => value !== null && typeof value === 'object' && !Array.isArray(value)

export function validMarketAmount(value) {
  if (value === '') return true
  if (typeof value !== 'string' || value.length > 40 || !/^(0|[1-9][0-9]*)(\.[0-9]{1,6})?$/.test(value)) return false
  const [whole, fraction = ''] = value.split('.')
  return BigInt(whole) * 1_000_000n + BigInt(fraction.padEnd(6, '0')) <= 1_000_000_000_000_000_000_000n
}
export function marketEstimateView(value) {
  const empty = Object.fromEntries(KEYS.map(key => [key, key === 'unit' ? 'unknown' : '']))
  if (value === undefined) return { estimate: empty, needsRepair: false, invalidFields: [] }
  const needsRepair = !object(value) || Object.keys(value).some(key => !KEYS.includes(key) || typeof value[key] !== 'string')
    || (Object.hasOwn(value, 'unit') && !MARKET_UNITS.includes(value.unit))
  if (needsRepair) return { estimate: empty, needsRepair: true, invalidFields: [] }
  const estimate = { ...empty, ...value }
  const invalidFields = [...MARKET_CONTEXT.filter(key => estimate[key].length > 2000), ...MARKET_AMOUNTS.filter(key => !validMarketAmount(estimate[key]))]
  if (estimate.currency && (estimate.unit !== 'currency' || !/^[A-Z]{3}$/.test(estimate.currency))) invalidFields.push('currency')
  return { estimate, needsRepair: false, invalidFields: [...new Set(invalidFields)] }
}
export function updateMarketEstimate(value, key, answer) {
  if (marketEstimateView(value).needsRepair || !KEYS.includes(key) || typeof answer !== 'string' || (key === 'unit' && !MARKET_UNITS.includes(answer))) return value
  return { ...(value || {}), [key]: answer }
}

export function isMarketEstimateReview(value) {
  const shape = object(value) && ['not_provided', 'needs_input', 'needs_review'].includes(value.status) && value.is_estimate === true
    && object(value.context) && MARKET_UNITS.includes(value.context.unit) && MARKET_CONTEXT.every(key => typeof value.context[key] === 'string')
    && object(value.values) && MARKET_AMOUNTS.every(key => validMarketAmount(value.values[key]))
    && object(value.ratios) && Object.keys(value.ratios).length === MARKET_RATIOS.length && MARKET_RATIOS.every(key => value.ratios[key] === null || (typeof value.ratios[key] === 'string' && /^(?:[0-9]|[1-9][0-9]|100)\.[0-9]{2}$/.test(value.ratios[key]) && (value.ratios[key].split('.')[0] !== '100' || value.ratios[key] === '100.00')))
    && Array.isArray(value.missing_fields) && value.missing_fields.every(key => KEYS.includes(key)) && Array.isArray(value.issues) && value.issues.every(issue => typeof issue === 'string')
  if (!shape) return false
  const hasRatios = MARKET_RATIOS.some(key => value.ratios[key] !== null)
  if (!hasRatios) return true
  if (value.status !== 'needs_review' || value.missing_fields.length || value.context.unit === 'unknown'
    || MARKET_CONTEXT.filter(key => key !== 'currency').some(key => !value.context[key].trim())
    || (value.context.unit === 'currency' ? !/^[A-Z]{3}$/.test(value.context.currency) : value.context.currency !== '')
    || MARKET_AMOUNTS.some(key => value.values[key] === '')) return false
  const scaled = Object.fromEntries(MARKET_AMOUNTS.map(key => { const [whole, fraction = ''] = value.values[key].split('.'); return [key, BigInt(whole) * 1_000_000n + BigInt(fraction.padEnd(6, '0'))] }))
  if (scaled.som > scaled.sam || scaled.sam > scaled.tam) return false
  return MARKET_RATIOS.every(key => value.ratios[key] === null || (key === 'som_of_sam_percent' ? scaled.sam !== 0n : scaled.tam !== 0n))
}
