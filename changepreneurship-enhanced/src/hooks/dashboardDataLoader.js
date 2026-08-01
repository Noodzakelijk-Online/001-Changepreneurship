const DASHBOARD_SOURCES = [
  {
    key: 'metrics',
    label: 'Dashboard overview',
    url: () => '/analytics/dashboard/overview',
    select: (payload) => payload?.data ?? null,
  },
  {
    key: 'profile',
    label: 'Entrepreneur profile',
    url: () => '/analytics/dashboard/entrepreneur-profile',
    select: (payload) => payload?.data ?? null,
  },
  {
    key: 'responses',
    label: 'Assessment responses',
    url: (userId) => `/assessment/responses/user/${encodeURIComponent(userId)}`,
    select: (payload) => payload ?? null,
  },
  {
    key: 'insights',
    label: 'Executive summary',
    url: () => '/dashboard/executive-summary',
    select: (payload) => payload?.data ?? null,
  },
  {
    key: 'progressHistory',
    label: 'Progress history',
    url: () => '/analytics/dashboard/progress-history',
    select: (payload) => payload?.data ?? null,
  },
]

export function dashboardApiUrl(apiBaseUrl, endpoint) {
  const base = (apiBaseUrl || '/api').replace(/\/+$/, '')
  const path = String(endpoint || '').replace(/^\/+/, '')
  return `${base}/${path}`
}

async function requestSource(fetchImpl, source, userId, headers, apiBaseUrl) {
  let response
  try {
    response = await fetchImpl(
      dashboardApiUrl(apiBaseUrl, source.url(userId)),
      { headers },
    )
  } catch {
    const error = new Error('Dashboard source network failure')
    error.kind = 'network'
    throw error
  }

  if (!response.ok) {
    const error = new Error('Dashboard source request failed')
    error.kind = 'http'
    error.status = response.status
    throw error
  }

  try {
    return await response.json()
  } catch {
    const error = new Error('Dashboard source returned an invalid response')
    error.kind = 'invalid_response'
    error.status = response.status
    throw error
  }
}

export async function loadDashboardData({
  apiBaseUrl = '/api',
  fetchImpl = globalThis.fetch,
  headers,
  userId,
}) {
  const results = await Promise.allSettled(
    DASHBOARD_SOURCES.map(
      (source) => requestSource(fetchImpl, source, userId, headers, apiBaseUrl),
    ),
  )
  const data = {}
  const sourceStatus = {}
  const failedSources = []

  results.forEach((result, index) => {
    const source = DASHBOARD_SOURCES[index]
    if (result.status === 'fulfilled') {
      data[source.key] = source.select(result.value)
      sourceStatus[source.key] = { state: 'success' }
      return
    }

    const failure = {
      key: source.key,
      label: source.label,
      kind: result.reason?.kind || 'network',
      status: Number.isInteger(result.reason?.status) ? result.reason.status : null,
    }
    data[source.key] = null
    sourceStatus[source.key] = { state: 'failed', ...failure }
    failedSources.push(failure)
  })

  return {
    data,
    sourceStatus,
    failedSources,
    hasUnauthorizedFailure: failedSources.some(failure => failure.status === 401),
  }
}

export function isCurrentDashboardRequest(request, generation, userId) {
  return request.generation === generation && request.userId === userId
}

export const dashboardSourceCount = DASHBOARD_SOURCES.length
