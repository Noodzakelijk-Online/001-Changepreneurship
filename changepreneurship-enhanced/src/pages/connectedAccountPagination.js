export const CONNECTION_PAGE_SIZE = 20

function positiveInteger(value, fallback) {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : fallback
}

function nonNegativeInteger(value) {
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed >= 0 ? parsed : 0
}

export function connectedAccountsPath(basePath, requestedPage, { activeOnly = false } = {}) {
  const page = positiveInteger(requestedPage, 1)
  const params = new URLSearchParams({
    page: String(page),
    per_page: String(CONNECTION_PAGE_SIZE),
  })
  if (activeOnly) params.set('active_only', 'true')
  return `${basePath}?${params.toString()}`
}

export function connectionPagination(value, fallbackPage = 1) {
  return {
    page: positiveInteger(value?.page, positiveInteger(fallbackPage, 1)),
    perPage: positiveInteger(value?.per_page, CONNECTION_PAGE_SIZE),
    total: nonNegativeInteger(value?.total),
    totalPages: nonNegativeInteger(value?.total_pages),
    hasNext: value?.has_next === true,
    hasPrevious: value?.has_previous === true,
  }
}

export function pageAfterConnectionRemoval(page, visibleItemCount) {
  return visibleItemCount === 1 && page > 1 ? page - 1 : page
}
