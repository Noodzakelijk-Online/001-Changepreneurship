/**
 * Pure state helpers for SmartQuestionNavigator.
 */

export function summarizeAnswerPreview(rawValue, locale = 'en') {
  const nl = String(locale || 'en').toLowerCase().startsWith('nl')
  if (rawValue === null || rawValue === undefined || rawValue === '') {
    return nl ? 'Nog geen antwoord ingevuld' : 'Not answered yet'
  }
  if (typeof rawValue === 'boolean') {
    return rawValue ? (nl ? 'Ja' : 'Yes') : (nl ? 'Nee' : 'No')
  }
  if (typeof rawValue === 'number') {
    return String(rawValue)
  }
  if (Array.isArray(rawValue)) {
    if (rawValue.length === 0) return nl ? 'Geen geselecteerd' : 'None selected'
    const labels = rawValue
      .map(item => (typeof item === 'string' ? item : item?.label || item?.title || ''))
      .filter(Boolean)
    const joined = labels.join(', ') || `${rawValue.length} items`
    return joined.length > 72 ? `${joined.slice(0, 69)}...` : joined
  }
  if (typeof rawValue === 'object') {
    const keys = Object.keys(rawValue)
    if (keys.length === 0) return nl ? 'Nog geen antwoord ingevuld' : 'Not answered yet'
    return nl ? `${keys.length} onderdelen ingevuld` : `${keys.length} items completed`
  }
  const clean = String(rawValue).replace(/\s+/g, ' ').trim()
  return clean.length > 82 ? `${clean.slice(0, 79)}...` : clean
}

export function filterNavigatorItems(items = [], { filter = 'all', query = '' } = {}) {
  const q = String(query || '').trim().toLowerCase()
  return (items || []).filter(item => {
    if (filter === 'answered' && !item.answered) return false
    if (filter === 'open' && item.answered) return false
    if (!q) return true
    const haystack = `${item.title} ${item.preview || ''}`.toLowerCase()
    return haystack.includes(q)
  })
}

export function resolveReturnTarget({ currentIndex = 0, furthestIndex = 0, items = [] } = {}) {
  if (!Array.isArray(items) || items.length === 0) return null
  if (currentIndex >= furthestIndex) return null
  const target = items[furthestIndex]
  if (!target || target.locked) return null
  return { index: furthestIndex, title: target.title }
}
